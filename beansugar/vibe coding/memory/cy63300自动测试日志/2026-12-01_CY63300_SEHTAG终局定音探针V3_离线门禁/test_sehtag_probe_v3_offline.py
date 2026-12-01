"""Pure offline unit tests for CY63300 SEHTAG Final-Verdict Probe V3 (ZERO hardware calls)."""

import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_board_v3 as v3  # noqa: E402


def _latest_v3_build() -> Path:
    builds = sorted((HERE / "builds").glob("v3_*"))
    if not builds:
        raise RuntimeError("No V3 build directory found; run `python -B run_board_v3.py build` first.")
    return builds[-1]


def _make_v3_mailbox(**overrides) -> list[int]:
    defaults = {
        "magic": v3.MAGIC_ID,
        "entry": 0x00080000,
        "mtvec_orig": 0x00000000,
        "plbr_orig": 0x70000000,
        "a_trap_cnt": 1,
        "a_mcause": 5,
        "a_buf0_after": v3.A_BUF0_WRITE,
        "a_buf3_after": v3.A_BUF3_INIT,
        "b_plbr_set": v3.PLBR_SRAM_TARGET,
        "b_sram_plm0_after_wrplm": v3.B_SENTINEL0,
        "b_sram_plm1_after_wrplm": v3.B_SENTINEL1,
        "b_trap_cnt": 1,
        "b_mcause": 5,
        "b_buf0_after": v3.B_BUF0_WRITE,
        "b_buf3_after": v3.B_BUF3_INIT,
        "plbr_restored": 0x70000000,
        "c1_trap_cnt": 0,
        "c1_mcause": 0,
        "c2_trap_cnt": 1,
        "c2_mcause": 5,
        "total_mtvec_cnt": 0,
        "total_vec004_cnt": 3,
        "mtvec_restored": 0x00000000,
        "csr_803_final": 0,
        "complete": 1,
    }
    defaults.update(overrides)
    return [defaults[k] for k in v3.MAILBOX_FIELDS]


class TestSehtagProbeV3Offline(unittest.TestCase):
    def setUp(self) -> None:
        self.build_dir = _latest_v3_build()
        self.page, self.labels, self.manifest = v3.verified_build(self.build_dir)

    def test_01_static_audit_and_build_integrity(self) -> None:
        sa = self.manifest["static_audit"]
        self.assertTrue(sa["passed"])
        self.assertEqual(sa["page_bytes"], 512)
        self.assertEqual(sa["instruction_count"], 128)
        self.assertEqual(sa["subword_count"], 0)
        self.assertEqual(sa["tp_count"], 0)
        self.assertEqual(sa["non_ret_jalr_count"], 0)
        self.assertEqual(sa["mcycle_count"], 0)
        self.assertEqual(len(sa["sehtag_whitelisted_instructions"]), 8)
        self.assertTrue(sa["pic_three_bases_verified"])
        self.assertEqual(sa["tail_four_words_hex"], ["0x004000EF", "0x0000006F", "0x0000006F", "0x0000006F"])
        self.assertEqual(sa["first_five_words_hex"][0], "0x00000497")
        self.assertEqual(sa["first_five_words_hex"][1], "0x803022F3")
        self.assertEqual(sa["first_five_words_hex"][3], "0x2000F437")
        self.assertEqual(sa["first_five_words_hex"][4], "0x06042023")

    def test_02_static_audit_rejects_bad_wrspreg_and_subword(self) -> None:
        disasm = (self.build_dir / f"{v3.STEM}.disasm.txt").read_text(encoding="utf-8")
        words = list(struct.unpack("<128I", self.page))
        # Mutate first WRSPREG bit20=1 (BNBSP instead of PLBR)
        wrspreg_idx = next(i for i, w in enumerate(words) if (w & 0x7F) == 0x5F)
        mut = list(words)
        mut[wrspreg_idx] |= (1 << 20)
        res = v3.verify_static_rules(struct.pack("<128I", *mut), disasm)
        self.assertFalse(res["passed"])

        # Mutate a nop into `sb zero, 0(s0)` (0x00040023)
        nop_idx = next(i for i, w in enumerate(words) if w == 0x00000013)
        mut2 = list(words)
        mut2[nop_idx] = 0x00040023
        res2 = v3.verify_static_rules(struct.pack("<128I", *mut2), disasm)
        self.assertFalse(res2["passed"])
        self.assertGreater(res2["subword_count"], 0)

    def test_03_dual_mode_rtl_results_verified(self) -> None:
        m1 = self.manifest["sim_modes"]["mode1_normal_plm_mtvec"]
        m2 = self.manifest["sim_modes"]["mode2_dead_plm_zero_read_vec004"]
        self.assertEqual(m1["diagnosis_code"], "HR2_NOP_FIXED_PLM_ALIVE")
        self.assertEqual(m1["a_trap_cnt"], 0)
        self.assertEqual(m1["c1_trap_cnt"], 1)
        self.assertEqual(m1["c2_trap_cnt"], 1)
        self.assertEqual(m1["final_ra"], "0x000001F4")

        self.assertEqual(m2["diagnosis_code"], "HR1_PROVEN_BNBCACHE_LOADED_ZERO_ZERO")
        self.assertEqual(m2["trap_vector_observed"], "HARDCODED_VEC004")
        self.assertEqual(m2["a_trap_cnt"], 1)
        self.assertEqual(m2["b_trap_cnt"], 1)
        self.assertEqual(m2["c1_trap_cnt"], 0)
        self.assertEqual(m2["c2_trap_cnt"], 1)
        self.assertEqual(m2["final_ra"], "0x000001F4")

    def test_04_classifier_covers_all_three_verdicts(self) -> None:
        # 1) HR2_NOP_FIXED_PLM_ALIVE
        w_hr2 = _make_v3_mailbox(
            a_trap_cnt=0, a_mcause=0, a_buf3_after=v3.A_BUF3_WRITE,
            b_trap_cnt=0, b_mcause=0, b_buf3_after=v3.B_BUF3_WRITE,
            c1_trap_cnt=1, c1_mcause=5, total_vec004_cnt=2,
        )
        r1 = v3.diagnose_probe_v3(w_hr2, self.labels, obj_sram_words=[v3.B_BUF0_WRITE, 0, 0, v3.B_BUF3_WRITE, 0, 0], plm_sram_words=[v3.OBJ_BASE, v3.OBJ_BOUND])
        self.assertTrue(r1["integrity_ok"])
        self.assertEqual(r1["diagnosis_code"], "HR2_NOP_FIXED_PLM_ALIVE")

        # 2) HR1_PLBR_SRAM_REDIRECT_ALIVE
        w_plbr = _make_v3_mailbox(
            a_trap_cnt=1, a_mcause=5, a_buf3_after=v3.A_BUF3_INIT,
            b_sram_plm0_after_wrplm=v3.OBJ_BASE, b_sram_plm1_after_wrplm=v3.OBJ_BOUND,
            b_trap_cnt=0, b_mcause=0, b_buf3_after=v3.B_BUF3_WRITE,
        )
        r2 = v3.diagnose_probe_v3(w_plbr, self.labels, obj_sram_words=[v3.B_BUF0_WRITE, 0, 0, v3.B_BUF3_WRITE, 0, 0], plm_sram_words=[v3.OBJ_BASE, v3.OBJ_BOUND])
        self.assertTrue(r2["integrity_ok"])
        self.assertEqual(r2["diagnosis_code"], "HR1_PLBR_SRAM_REDIRECT_ALIVE")
        self.assertTrue(r2["wrplm_wrote_sram_plm"])

        # 3) HR1_PROVEN_BNBCACHE_LOADED_ZERO_ZERO
        w_zero = _make_v3_mailbox()
        r3 = v3.diagnose_probe_v3(w_zero, self.labels, obj_sram_words=[v3.B_BUF0_WRITE, 0, 0, v3.B_BUF3_INIT, 0, 0], plm_sram_words=[v3.OBJ_BASE, v3.OBJ_BOUND])
        self.assertTrue(r3["integrity_ok"])
        self.assertEqual(r3["diagnosis_code"], "HR1_PROVEN_BNBCACHE_LOADED_ZERO_ZERO")
        self.assertTrue(r3["subtest_c_proves_zero_zero"])

    def test_05_analyze_capture_dir_double_read_mismatch(self) -> None:
        words = _make_v3_mailbox()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            mb = struct.pack(f"<{v3.MAILBOX_WORDS}I", *words)
            obj = struct.pack("<6I", v3.B_BUF0_WRITE, 0, 0, v3.B_BUF3_INIT, 0, 0)
            plm = struct.pack("<2I", v3.OBJ_BASE, v3.OBJ_BOUND)
            (d / "mailbox_a.bin").write_bytes(mb)
            (d / "mailbox_b.bin").write_bytes(mb)
            (d / "obj_sram_a.bin").write_bytes(obj)
            (d / "obj_sram_b.bin").write_bytes(obj)
            (d / "plm_sram_a.bin").write_bytes(plm)
            (d / "plm_sram_b.bin").write_bytes(plm)
            (d / "startup_page.bin").write_bytes(self.page)
            ok = v3.analyze_capture_dir(d, self.page, self.labels)
            self.assertTrue(ok["integrity_ok"])
            self.assertEqual(ok["diagnosis_code"], "HR1_PROVEN_BNBCACHE_LOADED_ZERO_ZERO")

            # Corrupt second snapshot
            (d / "plm_sram_b.bin").write_bytes(struct.pack("<2I", 0, 0))
            bad = v3.analyze_capture_dir(d, self.page, self.labels)
            self.assertFalse(bad["integrity_ok"])
            self.assertFalse(bad["integrity_checks"]["sram_snapshots_match"])

    def test_06_gate2_authorization_and_probe_mutex_guards(self) -> None:
        with self.assertRaises(RuntimeError) as ctx:
            v3.main(["preflight", str(self.build_dir)])
        self.assertIn("REFUSED", str(ctx.exception))

        with patch.object(v3, "_list_running_process_names", return_value=["openocd.exe"]):
            with self.assertRaises(RuntimeError) as ctx2:
                v3.require_probe_idle()
            self.assertIn("openocd.exe", str(ctx2.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
