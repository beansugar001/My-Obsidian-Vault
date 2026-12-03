"""Pure offline unit tests for CY63300 SEHTAG Split Probes V4A (LDPTR) & V4B (HAT 0x0B)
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

import run_board_v4_split as sp  # noqa: E402


def _latest_build(prefix: str) -> Path:
    builds = sorted((HERE / "builds").glob(f"{prefix}_*"))
    if not builds:
        raise RuntimeError(f"No {prefix} build directory found")
    return builds[-1]


def _make_v4a_mailbox(**overrides) -> list[int]:
    d = {
        "magic": sp.TARGETS["v4a"]["magic"],
        "entry": 0x00080000,
        "stage_reached": 7,
        "mtvec_orig": 0x00000000,
        "a_plbr_set": sp.PLBR_SRAM_TARGET,
        "a_s3_after_ldptr": 0x00000000,
        "a1_trap_cnt": 0,
        "a1_mcause": 0,
        "a1_buf0": sp.A1_BUF0_WRITE,
        "a1_buf1": sp.A1_BUF1_WRITE,
        "a1_buf3": sp.A1_BUF3_WRITE,
        "a2_trap_cnt": 1,
        "a2_mcause": 5,
        "a2_oob0": sp.A2_OOB_POISON,
        "a2_oob1": sp.A2_OOB1_INIT,
        "plbr_restored": sp.PLBR_DEFAULT,
        "mtvec_restored": 0x00000000,
        "csr_803_final": 0,
        "total_mtvec_cnt": 0,
        "total_vec004_cnt": 1,
        "complete": 1,
    }
    d.update(overrides)
    return [d[k] for k in sp.TARGETS["v4a"]["mailbox_fields"]]


def _make_v4b_mailbox(**overrides) -> list[int]:
    d = {
        "magic": sp.TARGETS["v4b"]["magic"],
        "entry": 0x00080000,
        "stage_reached": 7,
        "mtvec_orig": 0x00000000,
        "b1_set_hbr_res": sp.SENTINEL_DEAD,
        "b1_trap_cnt": 0,
        "b1_mcause": 0,
        "b2_halloc_addr": sp.SENTINEL_DEAD,
        "b2_trap_cnt": 0,
        "b2_mcause": 0,
        "b3_hfree1_res": sp.SENTINEL_DEAD,
        "b3_trap_cnt": 0,
        "b3_mcause": 0,
        "b4_uaf_mem_after": sp.SKIP_MARKER,
        "b4_uaf_trap_cnt": 0,
        "b4_uaf_mcause": 0,
        "b5_hfree2_res": sp.SENTINEL_DEAD,
        "b5_trap_cnt": 0,
        "b5_mcause": 0,
        "mtvec_restored": 0x00000000,
        "csr_803_final": 0,
        "total_mtvec_cnt": 0,
        "total_vec004_cnt": 0,
        "complete": 1,
    }
    d.update(overrides)
    return [d[k] for k in sp.TARGETS["v4b"]["mailbox_fields"]]


class TestSehtagProbeV4SplitOffline(unittest.TestCase):
    def setUp(self) -> None:
        self.v4a_dir = _latest_build("v4a")
        self.v4b_dir = _latest_build("v4b")
        self.v4a_page, self.v4a_labels, self.v4a_manifest = sp.verified_build("v4a", self.v4a_dir)
        self.v4b_page, self.v4b_labels, self.v4b_manifest = sp.verified_build("v4b", self.v4b_dir)

    def test_01_both_pages_exact_512b_and_9_ironclad_rules(self) -> None:
        for tgt, page, man in (("v4a", self.v4a_page, self.v4a_manifest), ("v4b", self.v4b_page, self.v4b_manifest)):
            sa = man["static_audit"]
            self.assertTrue(sa["passed"], msg=f"{tgt} static audit failed: {sa['errors']}")
            self.assertEqual(len(page), 512)
            self.assertEqual(sa["instruction_count"], 128)
            self.assertEqual(sa["subword_count"], 0)
            self.assertEqual(sa["tp_count"], 0)
            self.assertEqual(sa["non_ret_jalr_count"], 0)
            self.assertEqual(sa["mcycle_count"], 0)
            self.assertTrue(sa["pic_three_bases_verified"])
            self.assertEqual(sa["tail_four_words_hex"], ["0x004000EF", "0x0000006F", "0x0000006F", "0x0000006F"])
            self.assertEqual(sa["first_five_words_hex"][0], "0x00000497")
            self.assertEqual(sa["first_five_words_hex"][1], "0x803022F3")
            self.assertEqual(sa["first_five_words_hex"][3], "0x2000F437")

    def test_02_static_audit_rejects_mutations_and_cross_whitelist(self) -> None:
        dis_a = (self.v4a_dir / f"{sp.TARGETS['v4a']['stem']}.disasm.txt").read_text(encoding="utf-8")
        words_a = list(struct.unpack("<128I", self.v4a_page))
        nop_idx = next(i for i, w in enumerate(words_a) if w == 0x00000013)
        # Inject V4B's 0x0B word into V4A -> must be rejected by V4A's whitelist!
        mut = list(words_a)
        mut[nop_idx] = 0x0000550B
        res = sp.verify_static_rules("v4a", struct.pack("<128I", *mut), dis_a)
        self.assertFalse(res["passed"])
        # Inject subword `sh zero, 0(s0)` (0x00041023)
        mut2 = list(words_a)
        mut2[nop_idx] = 0x00041023
        res2 = sp.verify_static_rules("v4a", struct.pack("<128I", *mut2), dis_a)
        self.assertFalse(res2["passed"])
        self.assertGreater(res2["subword_count"], 0)

    def test_03_v4a_and_v4b_layered_rtl_results_verified(self) -> None:
        m1 = self.v4a_manifest["sim_modes"]["v4a_zero_read_plm_mtvec"]
        m2 = self.v4a_manifest["sim_modes"]["v4a_zero_read_plm_vec004_tb_model"]
        self.assertTrue(m1["rtl_sim_passed"])
        self.assertEqual(m1["final_ra"], "0x000001F4")
        self.assertEqual(m1["bnbcache0"], {"valid": 1, "base": "0x2000F200", "bound": "0x2000F20F"})
        self.assertEqual(m1["step_statuses"]["a1_inbounds_3x"], "A1_3X_INBOUNDS_ALLOWED_0_TRAPS")
        self.assertEqual(m1["step_statuses"]["a2_oob_dual_slot"], "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT")
        self.assertTrue(m2["rtl_sim_passed"])
        self.assertTrue(m2["tb_applied_vec004_model"])
        self.assertEqual(m2["trap_vector_observed"], "HARDCODED_VEC004")

        b1 = self.v4b_manifest["sim_modes"]["v4b_core_hat_off_baseline"]
        b2 = self.v4b_manifest["sim_modes"]["v4b_hat_0x0b_module_level_verify"]
        self.assertTrue(b1["rtl_sim_passed"])
        self.assertEqual(b1["final_ra"], "0x000001F4")
        self.assertEqual(b1["b1_entry_hat_state"], 0)
        self.assertGreaterEqual(b1["b1_entry_cycle"], 256)
        self.assertEqual(b1["step_statuses"]["b4_uaf_pre_df"], "SKIPPED_BY_RANGE_GUARD")

        self.assertTrue(b2["rtl_sim_passed"])
        self.assertEqual(b2["evidence_layer"], "rtl_module_level_only_mcu_security_system")
        self.assertTrue(b2["known_unmodified_rtl_valid_o_bug"])
        self.assertTrue(all(b2["assertions"].values()))

    def test_04_v4a_classifier_a2_dual_slot_and_partial_run(self) -> None:
        r_same = sp.diagnose_v4a(_make_v4a_mailbox(a2_oob0=sp.A2_OOB0_INIT, a2_oob1=sp.A2_OOB1_INIT))
        self.assertEqual(r_same["step_statuses"]["a2_oob_dual_slot"], "SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT")
        r_1cyc = sp.diagnose_v4a(_make_v4a_mailbox(a2_oob0=sp.A2_OOB_POISON, a2_oob1=sp.A2_OOB1_INIT))
        self.assertEqual(r_1cyc["step_statuses"]["a2_oob_dual_slot"], "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT")
        r_fail = sp.diagnose_v4a(_make_v4a_mailbox(a2_trap_cnt=0, a2_oob0=sp.A2_OOB_POISON, a2_oob1=sp.A2_OOB_POISON))
        self.assertEqual(r_fail["step_statuses"]["a2_oob_dual_slot"], "OOB_INTERCEPT_FAILED")
        r_part = sp.diagnose_v4a(_make_v4a_mailbox(stage_reached=3, complete=0))
        self.assertEqual(r_part["overall_code"], "INCOMPLETE_RUN_STOPPED_AT_STAGE_3")

    def test_05_v4b_classifier_rescues_b1_b4_when_b5_double_free_stalls(self) -> None:
        # Simulate real silicon where B1..B4 succeed, stage=6 committed, and B5 Double-Free hangs due to valid_o bug!
        w_rescue = _make_v4b_mailbox(
            stage_reached=6, complete=0,
            b1_set_hbr_res=1,
            b2_halloc_addr=0x20000000,
            b3_hfree1_res=1,
            b4_uaf_mem_after=sp.B4_UAF_INIT,
            b4_uaf_trap_cnt=1,
            b4_uaf_mcause=5,
        )
        r = sp.diagnose_v4b(w_rescue)
        self.assertTrue(r["base_integrity_ok"])
        self.assertFalse(r["complete"])
        self.assertIn("RESCUED_B1_B4_STALLED_AT_B5_DOUBLE_FREE", r["overall_code"])
        self.assertEqual(r["step_statuses"]["b2_halloc"], "WRITEBACK_ACTIVE")
        self.assertEqual(r["step_statuses"]["b4_uaf_pre_df"], "UAF_BLOCKED_ZERO_COMMIT")
        self.assertEqual(r["step_statuses"]["b5_hfree2_df_last"], "STALLED_IN_B5_DOUBLE_FREE_CONSISTENT_WITH_VALID_O_BUG")

    def test_06_analyze_capture_dir_and_gate2_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            mb = struct.pack("<21I", *_make_v4a_mailbox())
            obj = struct.pack("<6I", sp.A1_BUF0_WRITE, sp.A1_BUF1_WRITE, 0x11110008, sp.A1_BUF3_WRITE, sp.A2_OOB_POISON, sp.A2_OOB1_INIT)
            plm = struct.pack("<2I", sp.OBJ_BASE, sp.OBJ_BOUND)
            (d / "mailbox_a.bin").write_bytes(mb)
            (d / "mailbox_b.bin").write_bytes(mb)
            (d / "obj_sram_a.bin").write_bytes(obj)
            (d / "obj_sram_b.bin").write_bytes(obj)
            (d / "plm_sram_a.bin").write_bytes(plm)
            (d / "plm_sram_b.bin").write_bytes(plm)
            (d / "startup_page.bin").write_bytes(self.v4a_page)
            ok = sp.analyze_capture_dir("v4a", d, self.v4a_page)
            self.assertTrue(ok["full_completion_ok"])

        with self.assertRaises(RuntimeError) as ctx:
            sp.main(["--target", "v4a", "preflight", str(self.v4a_dir)])
        self.assertIn("REFUSED", str(ctx.exception))

        with patch.object(sp, "_list_running_process_names", return_value=["openocd.exe"]):
            with self.assertRaises(RuntimeError) as ctx2:
                sp.require_probe_idle()
            self.assertIn("openocd.exe", str(ctx2.exception))

    def test_07_load_board_scaffold_offline(self) -> None:
        cold, debug_process_running = sp._load_board_scaffold()
        self.assertEqual(cold.ROOT, sp.HERE / "board_runs")
        self.assertTrue(callable(debug_process_running))
        self.assertTrue(callable(cold.preflight))
        self.assertTrue(callable(cold.program))
        self.assertTrue(callable(cold.restore))


if __name__ == "__main__":
    unittest.main(verbosity=2)
