"""Pure offline unit tests for CY63300 SEHTAG Probe V4A-v2 (Dual-Descriptor LDPTR)
(ZERO hardware calls; includes real offline _load_board_scaffold() import verification).
"""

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

import run_board_v4a_v2 as v2  # noqa: E402


def _latest_build() -> Path:
    builds = sorted((HERE / "builds").glob("v4a_v2_*"))
    if not builds:
        raise RuntimeError("No v4a_v2 build directory found")
    return builds[-1]


def _make_mailbox(**overrides) -> list[int]:
    d = {
        "magic": v2.MAGIC,
        "entry": 0x00000000,
        "stage_reached": 4,
        "mtvec_orig": 0x00000000,
        "plbr_set": v2.PLBR_SRAM_TARGET,
        "p1_s3_after_ldptr": v2.OBJ_BASE,
        "p1_a1_trap_cnt": 0,
        "p1_a1_mcause": 0,
        "p1_a2_trap_cnt": 1,
        "p1_a2_mcause": 5,
        "p1_a1_buf0": v2.P1_A1_WRITES[0],
        "p1_a1_buf1": v2.P1_A1_WRITES[1],
        "p1_a1_buf2": v2.P1_BUF_INIT[2],
        "p1_a1_buf3": v2.P1_A1_WRITES[2],
        "p1_a2_oob0": v2.P1_OOB_POISON,
        "p1_a2_oob1": v2.P1_OOB_INIT[1],
        "p2_s3_after_ldptr": v2.OBJ_BASE,
        "p2_a1_trap_cnt": 0,
        "p2_a1_mcause": 0,
        "p2_a2_trap_cnt": 1,
        "p2_a2_mcause": 5,
        "p2_a1_buf0": v2.P2_A1_WRITES[0],
        "p2_a1_buf1": v2.P2_A1_WRITES[1],
        "p2_a1_buf2": v2.P2_BUF_INIT[2],
        "p2_a1_buf3": v2.P2_A1_WRITES[2],
        "p2_a2_oob0": v2.P2_OOB_POISON,
        "p2_a2_oob1": v2.P2_OOB_INIT[1],
        "plbr_restored": v2.PLBR_DEFAULT,
        "total_mtvec_cnt": 0,
        "total_vec004_cnt": 2,
        "complete": 1,
    }
    d.update(overrides)
    return [d[k] for k in v2.MAILBOX_FIELDS]


class TestSehtagProbeV4AV2Offline(unittest.TestCase):
    def setUp(self) -> None:
        self.build_dir = _latest_build()
        self.page, self.labels, self.manifest = v2.verified_build(self.build_dir)

    def test_01_exact_512b_rodata_slots_and_9_ironclad_rules(self) -> None:
        sa = self.manifest["static_audit"]
        self.assertTrue(sa["passed"], msg=f"Static audit failed: {sa['errors']}")
        self.assertEqual(len(self.page), 512)
        self.assertEqual(sa["total_words"], 128)
        self.assertEqual(sa["audited_code_words"], 126)
        self.assertTrue(sa["rodata_unreachable_verified"])
        self.assertEqual(sa["rodata_and_pad_words_hex"], ["0x2000F200", "0x00000000", "0x00000013", "0x00000013"])
        self.assertEqual(sa["tail_four_words_hex"], ["0x004000EF", "0x0000006F", "0x0000006F", "0x0000006F"])
        self.assertEqual(sa["first_five_words_hex"][0], "0x00000497")
        self.assertEqual(sa["first_five_words_hex"][1], "0x803022F3")
        self.assertEqual(sa["first_five_words_hex"][3], "0x2000F437")
        self.assertEqual(sa["first_five_words_hex"][4], "0x06042C23")
        self.assertEqual(sa["subword_count"], 0)
        self.assertEqual(sa["tp_count"], 0)
        self.assertEqual(sa["non_ret_jalr_count"], 0)
        self.assertEqual(sa["mcycle_count"], 0)
        self.assertTrue(sa["pic_three_bases_verified"])

    def test_02_static_audit_rejects_rodata_corruption_and_reachability_and_mutations(self) -> None:
        dis = (self.build_dir / f"{v2.STEM}.disasm.txt").read_text(encoding="utf-8")
        words = list(struct.unpack("<128I", self.page))

        # Corrupt 0x1E0 descriptor value -> must reject
        mut1 = list(words)
        mut1[120] = 0x2000F204
        res1 = v2.verify_static_rules(struct.pack("<128I", *mut1), dis)
        self.assertFalse(res1["passed"])

        # Replace 0x1DC `ret` with `nop` so control flow falls through into 0x1E0 -> must reject!
        mut2 = list(words)
        mut2[119] = v2.NOP_WORD
        res2 = v2.verify_static_rules(struct.pack("<128I", *mut2), dis)
        self.assertFalse(res2["passed"])
        self.assertFalse(res2["rodata_unreachable_verified"])

        # Inject forbidden subword `sh zero, 0(s0)` (0x00041023) at 0x1E8 -> must reject!
        mut3 = list(words)
        mut3[122] = 0x00041023
        res3 = v2.verify_static_rules(struct.pack("<128I", *mut3), dis)
        self.assertFalse(res3["passed"])
        self.assertGreater(res3["subword_count"], 0)

    def test_03_dual_mode_rtl_sims_verified(self) -> None:
        m1 = self.manifest["sim_modes"]["flash_alias_0x10000000_model_mtvec"]
        m2 = self.manifest["sim_modes"]["flash_alias_0x10000000_vec004_tb_model"]
        for m, exp_vec in ((m1, "MTVEC"), (m2, "HARDCODED_VEC004")):
            self.assertTrue(m["rtl_sim_passed"])
            self.assertTrue(m["full_completion_ok"])
            self.assertEqual(m["final_ra"], "0x000001F4")
            self.assertEqual(m["trap_vector_observed"], exp_vec)
            self.assertEqual(m["bnbcache0"], {"valid": 1, "base": "0x2000F200", "bound": "0x2000F20F"})
            self.assertEqual(m["final_csr_state"], {"plbr": "0x70000000", "mtvec": "0x00000000", "safety_check_en": 0})
            self.assertEqual(m["ldptr_bus_trace"]["p1_ptr_addr"], "0x3000F300")
            self.assertEqual(m["ldptr_bus_trace"]["p2_ptr_addr"], "0x100001E0")
            p2 = m["p2_flash_desc_0x000001e0"]
            self.assertTrue(p2["desc_value_exact"])
            self.assertTrue(p2["bnbcache_unlocked"])
            self.assertEqual(p2["a1_inbounds_3x"], "A1_3X_INBOUNDS_ALLOWED_0_TRAPS")
            self.assertEqual(p2["a2_oob_dual_slot"], "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT")
        self.assertTrue(m2["tb_applied_vec004_model"])

    def test_04_independent_p1_p2_classifier_branches(self) -> None:
        # Both P1 & P2 unlocked (direct addressing silicon)
        r_both = v2.diagnose_v4a_v2(_make_mailbox())
        self.assertTrue(r_both["overall_code"].startswith("BOTH_P1_P2_UNLOCKED_BNBCACHE__DIRECT_ADDR"))

        # Only P2 Flash 0x1E0 unlocked (P1 missed SRAM & got A1 false positive)
        r_p2 = v2.diagnose_v4a_v2(_make_mailbox(
            p1_s3_after_ldptr=0xFFFFFFFF, p1_a1_trap_cnt=1, p1_a1_mcause=5,
            p1_a1_buf1=v2.P1_BUF_INIT[1], p1_a1_buf3=v2.P1_BUF_INIT[3],
        ))
        self.assertTrue(r_p2["overall_code"].startswith("P2_FLASH_DESC_UNLOCKED_BNBCACHE__"))
        self.assertFalse(r_p2["p1_sram_desc_0x2000f300"]["bnbcache_unlocked"])
        self.assertTrue(r_p2["p2_flash_desc_0x000001e0"]["bnbcache_unlocked"])

        # Only P1 SRAM 0x2000F300 unlocked
        r_p1 = v2.diagnose_v4a_v2(_make_mailbox(
            p2_s3_after_ldptr=0x00000497, p2_a1_trap_cnt=1, p2_a1_mcause=5,
            p2_a1_buf1=v2.P2_BUF_INIT[1], p2_a1_buf3=v2.P2_BUF_INIT[3],
        ))
        self.assertTrue(r_p1["overall_code"].startswith("P1_SRAM_DESC_UNLOCKED_BNBCACHE__"))

        # Same-cycle zero-commit OOB branch
        r_same = v2.diagnose_v4a_v2(_make_mailbox(
            p1_a2_oob0=v2.P1_OOB_INIT[0], p1_a2_oob1=v2.P1_OOB_INIT[1],
            p2_a2_oob0=v2.P2_OOB_INIT[0], p2_a2_oob1=v2.P2_OOB_INIT[1],
        ))
        self.assertEqual(r_same["p2_flash_desc_0x000001e0"]["a2_oob_dual_slot"], "SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT")

        # Neither unlocked
        r_none = v2.diagnose_v4a_v2(_make_mailbox(
            p1_a1_trap_cnt=1, p1_a1_mcause=5, p2_a1_trap_cnt=1, p2_a1_mcause=5,
        ))
        self.assertEqual(r_none["overall_code"], "NEITHER_UNLOCKED")

        # Partial run stopped at stage 2
        r_part = v2.diagnose_v4a_v2(_make_mailbox(stage_reached=2, complete=0))
        self.assertEqual(r_part["overall_code"], "INCOMPLETE_RUN_STOPPED_AT_STAGE_2")

    def test_05_analyze_capture_dir_and_gate2_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            mb = struct.pack(f"<{v2.MAILBOX_WORDS}I", *_make_mailbox())
            obj = struct.pack(
                "<6I",
                v2.P2_A1_WRITES[0], v2.P2_A1_WRITES[1], v2.P2_BUF_INIT[2], v2.P2_A1_WRITES[2],
                v2.P2_OOB_POISON, v2.P2_OOB_INIT[1],
            )
            desc = struct.pack("<2I", v2.OBJ_BASE, 0)
            plm = struct.pack("<2I", v2.OBJ_BASE, v2.OBJ_BOUND)
            (d / "mailbox_a.bin").write_bytes(mb)
            (d / "mailbox_b.bin").write_bytes(mb)
            (d / "obj_sram_a.bin").write_bytes(obj)
            (d / "obj_sram_b.bin").write_bytes(obj)
            (d / "desc_sram_a.bin").write_bytes(desc)
            (d / "desc_sram_b.bin").write_bytes(desc)
            (d / "plm_sram_a.bin").write_bytes(plm)
            (d / "plm_sram_b.bin").write_bytes(plm)
            (d / "startup_page.bin").write_bytes(self.page)
            ok = v2.analyze_capture_dir(d, self.page)
            self.assertTrue(ok["full_completion_ok"])
            self.assertTrue(ok["completion_checks"]["direct_obj_sram_matches_p2_mailbox"])
            self.assertTrue(ok["completion_checks"]["direct_desc_sram_seeded_ok"])

        with self.assertRaises(RuntimeError) as ctx:
            v2.main(["preflight", str(self.build_dir)])
        self.assertIn("REFUSED", str(ctx.exception))

        with patch.object(v2, "_list_running_process_names", return_value=["openocd.exe"]):
            with self.assertRaises(RuntimeError) as ctx2:
                v2.require_probe_idle()
            self.assertIn("openocd.exe", str(ctx2.exception))

    def test_06_load_board_scaffold_offline(self) -> None:
        cold, debug_process_running = v2._load_board_scaffold()
        self.assertEqual(cold.ROOT, v2.HERE / "board_runs")
        self.assertTrue(callable(debug_process_running))
        self.assertTrue(callable(cold.preflight))
        self.assertTrue(callable(cold.program))
        self.assertTrue(callable(cold.restore))


if __name__ == "__main__":
    unittest.main(verbosity=2)
