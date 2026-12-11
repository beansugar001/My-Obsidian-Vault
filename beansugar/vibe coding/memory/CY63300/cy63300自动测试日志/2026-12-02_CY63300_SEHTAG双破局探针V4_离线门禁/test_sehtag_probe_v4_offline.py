"""Pure offline unit tests for CY63300 SEHTAG Dual-Breakthrough Probe V4 (ZERO hardware calls)."""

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

import run_board_v4 as v4  # noqa: E402


def _latest_v4_build() -> Path:
    builds = sorted((HERE / "builds").glob("v4_*"))
    if not builds:
        raise RuntimeError("No V4 build directory found; run `python -B run_board_v4.py build` first.")
    return builds[-1]


def _make_v4_mailbox(**overrides) -> list[int]:
    defaults = {
        "magic": v4.MAGIC_ID,
        "entry": 0x00080000,
        "stage_reached": 9,
        "mtvec_orig": 0x00000000,
        "b1_set_hbr_res": v4.SENTINEL_DEAD,
        "b1_trap_cnt": 0,
        "b1_mcause": 0,
        "b2_halloc_addr": v4.SENTINEL_DEAD,
        "b2_trap_cnt": 0,
        "b2_mcause": 0,
        "b3_hfree1_res": v4.SENTINEL_DEAD,
        "b3_trap_cnt": 0,
        "b3_mcause": 0,
        "b4_hfree2_res": v4.SENTINEL_DEAD,
        "b4_trap_cnt": 0,
        "b4_mcause": 0,
        "b5_uaf_mem_after": v4.SKIP_MARKER,
        "b5_uaf_trap_cnt": 0,
        "b5_uaf_mcause": 0,
        "a_plbr_set": v4.PLBR_SRAM_TARGET,
        "a_s3_after_ldptr": 0x00000000,
        "a1_trap_cnt": 0,
        "a1_mcause": 0,
        "a1_buf0": v4.A1_BUF0_WRITE,
        "a1_buf1": v4.A1_BUF1_WRITE,
        "a1_buf3": v4.A1_BUF3_WRITE,
        "a2_trap_cnt": 1,
        "a2_mcause": 5,
        "a2_oob0": v4.A2_OOB_POISON,
        "a2_oob1": v4.A2_OOB1_INIT,
        "plbr_restored": v4.PLBR_DEFAULT,
        "mtvec_restored": 0x00000000,
        "csr_803_final": 0,
        "total_mtvec_cnt": 0,
        "total_vec004_cnt": 1,
        "complete": 1,
    }
    defaults.update(overrides)
    return [defaults[k] for k in v4.MAILBOX_FIELDS]


class TestSehtagProbeV4Offline(unittest.TestCase):
    def setUp(self) -> None:
        self.build_dir = _latest_v4_build()
        self.manifest = __import__("json").loads((self.build_dir / "manifest.json").read_text(encoding="utf-8"))
        self.page = (self.build_dir / v4.CANDIDATE_NAME).read_bytes()
        self.disasm = (self.build_dir / f"{v4.STEM}.disasm.txt").read_text(encoding="utf-8")

    def test_01_static_audit_reports_honest_512b_overflow_and_passes_other_rules(self) -> None:
        sa = self.manifest["static_audit"]
        self.assertFalse(sa["passed"])
        self.assertFalse(sa["size_512b_passed"])
        self.assertGreater(sa["page_bytes"], 512)
        self.assertGreater(sa["overflow_bytes"], 0)
        self.assertTrue(sa["non_size_rules_passed"])
        self.assertEqual(sa["subword_count"], 0)
        self.assertEqual(sa["tp_count"], 0)
        self.assertEqual(sa["non_ret_jalr_count"], 0)
        self.assertEqual(sa["mcycle_count"], 0)
        self.assertTrue(sa["pic_three_bases_verified"])
        self.assertTrue(sa["tail_pattern_ok"])
        # Gate 2 runner MUST refuse an oversized/failed Gate 1 build
        with self.assertRaises(RuntimeError) as ctx:
            v4.verified_build(self.build_dir)
        self.assertIn("REFUSED", str(ctx.exception))

    def test_02_static_audit_catches_bad_custom_word_and_subword(self) -> None:
        n_words = len(self.page) // 4
        words = list(struct.unpack(f"<{n_words}I", self.page))
        nop_idx = next(i for i, w in enumerate(words) if w == 0x00000013)
        # Inject `sb zero, 0(s0)` (0x00040023)
        mut1 = list(words)
        mut1[nop_idx] = 0x00040023
        r1 = v4.verify_static_rules(struct.pack(f"<{n_words}I", *mut1), self.disasm)
        self.assertFalse(r1["non_size_rules_passed"])
        self.assertGreater(r1["subword_count"], 0)
        # Inject non-whitelisted custom opcode 0x2B
        mut2 = list(words)
        mut2[nop_idx] = 0x0000002B
        r2 = v4.verify_static_rules(struct.pack(f"<{n_words}I", *mut2), self.disasm)
        self.assertFalse(r2["non_size_rules_passed"])

    def test_03_three_mode_rtl_observations_and_layer_scoping(self) -> None:
        m1 = self.manifest["sim_modes"]["mode1_zero_read_plm_ldptr_mtvec"]
        m2 = self.manifest["sim_modes"]["mode2_zero_read_plm_ldptr_vec004_tb_model"]
        m3 = self.manifest["sim_modes"]["mode3_hat_0x0b_module_level_verify"]

        self.assertTrue(m1["rtl_sim_passed"])
        self.assertEqual(m1["trap_vector_observed"], "MTVEC")
        self.assertEqual(m1["timing_and_hw_measurements"]["bnbcache0_base"], "0x2000F200")
        self.assertEqual(m1["timing_and_hw_measurements"]["bnbcache0_bound"], "0x2000F20F")
        self.assertEqual(m1["timing_and_hw_measurements"]["b1_entry_hat_state"], 0)
        self.assertGreater(m1["timing_and_hw_measurements"]["ldptr_latency_cycles"], 0)
        self.assertEqual(m1["step_statuses"]["a1_inbounds_3x"], "A1_3X_INBOUNDS_ALLOWED_0_TRAPS")
        self.assertEqual(m1["step_statuses"]["a2_oob_dual_slot"], "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT")
        self.assertEqual(m1["step_statuses"]["b1_set_hbr"], "NO_WRITEBACK_OBSERVED")
        self.assertEqual(m1["step_statuses"]["b5_uaf"], "SKIPPED_BY_RANGE_GUARD")

        self.assertTrue(m2["rtl_sim_passed"])
        self.assertTrue(m2["tb_applied_vec004_model"])
        self.assertEqual(m2["trap_vector_observed"], "HARDCODED_VEC004")

        self.assertEqual(m3["evidence_layer"], "rtl_module_level_only_mcu_security_system")
        self.assertTrue(m3["assertions"]["set_hbr_res_eq_1"])
        self.assertTrue(m3["assertions"]["halloc_res_eq_0x20000000"])
        self.assertTrue(m3["assertions"]["hfree1_res_eq_1"])
        self.assertTrue(m3["assertions"]["hfree2_mem_security_error_o_eq_1_err_double_free"])
        self.assertTrue(m3["assertions"]["ptr_query_freed_o_eq_1"])
        # Honest observation of unmodified RTL bug (mcu_memory_security.v ERROR omits valid_o<=1)
        self.assertFalse(m3["assertions"]["hfree2_exception_o_eq_1"])

    def test_04_classifier_a2_dual_slot_taxonomy(self) -> None:
        # 1) Same-cycle both slots zero-commit
        w_same = _make_v4_mailbox(a2_oob0=v4.A2_OOB0_INIT, a2_oob1=v4.A2_OOB1_INIT)
        r_same = v4.diagnose_probe_v4(w_same)
        self.assertEqual(r_same["step_statuses"]["a2_oob_dual_slot"], "SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT")
        self.assertIn("SAME_CYCLE_BOTH_SLOTS_ZERO_COMMIT", r_same["overall_code"])

        # 2) 1-cycle delay: slot0 written, slot1 zero-commit
        w_1cyc = _make_v4_mailbox(a2_oob0=v4.A2_OOB_POISON, a2_oob1=v4.A2_OOB1_INIT)
        r_1cyc = v4.diagnose_probe_v4(w_1cyc)
        self.assertEqual(r_1cyc["step_statuses"]["a2_oob_dual_slot"], "DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT")
        self.assertIn("DETECTED_1CYC_DELAY_SLOT0_WRITTEN_SLOT1_ZERO_COMMIT", r_1cyc["overall_code"])

        # 3) Intercept failed (both slots overwritten or 0 traps)
        w_fail = _make_v4_mailbox(a2_trap_cnt=0, a2_mcause=0, a2_oob0=v4.A2_OOB_POISON, a2_oob1=v4.A2_OOB_POISON)
        r_fail = v4.diagnose_probe_v4(w_fail)
        self.assertEqual(r_fail["step_statuses"]["a2_oob_dual_slot"], "OOB_INTERCEPT_FAILED")

    def test_05_classifier_partial_run_preserves_subprobe_b_evidence(self) -> None:
        # Simulate Sub-probe B completing (stage=6) and Sub-probe A stalling before complete=1
        w_partial = _make_v4_mailbox(
            stage_reached=6,
            complete=0,
            b1_set_hbr_res=1,
            b2_halloc_addr=0x20000000,
            b3_hfree1_res=1,
            b4_trap_cnt=1,
            b4_mcause=5,
            b5_uaf_trap_cnt=1,
            b5_uaf_mcause=5,
            b5_uaf_mem_after=v4.B5_UAF_INIT,
        )
        r = v4.diagnose_probe_v4(w_partial)
        self.assertTrue(r["base_integrity_ok"])
        self.assertFalse(r["complete"])
        self.assertEqual(r["overall_code"], "INCOMPLETE_RUN")
        self.assertEqual(r["step_statuses"]["b1_set_hbr"], "WRITEBACK_ACTIVE")
        self.assertEqual(r["step_statuses"]["b2_halloc"], "WRITEBACK_ACTIVE")
        self.assertEqual(r["step_statuses"]["b4_hfree2"], "DOUBLE_FREE_TRAPPED_MCAUSE_5")
        self.assertEqual(r["step_statuses"]["b5_uaf"], "UAF_BLOCKED_ZERO_COMMIT")
        self.assertEqual(r["step_statuses"]["a1_inbounds_3x"], "NOT_REACHED")
        self.assertEqual(r["step_statuses"]["a2_oob_dual_slot"], "NOT_REACHED")

    def test_06_gate2_authorization_and_probe_mutex_guards(self) -> None:
        # Even if verified_build is mocked to succeed, omitting --authorize-gate2 MUST refuse
        with patch.object(v4, "verified_build", return_value=(b"\x00" * 512, {}, {})):
            with self.assertRaises(RuntimeError) as ctx:
                v4.main(["preflight", str(self.build_dir)])
            self.assertIn("REFUSED", str(ctx.exception))

        with patch.object(v4, "_list_running_process_names", return_value=["openocd.exe"]):
            with self.assertRaises(RuntimeError) as ctx2:
                v4.require_probe_idle()
            self.assertIn("openocd.exe", str(ctx2.exception))

    def test_07_load_board_scaffold_offline(self) -> None:
        cold, debug_process_running = v4._load_board_scaffold()
        self.assertEqual(cold.ROOT, v4.HERE / "board_runs")
        self.assertTrue(callable(debug_process_running))
        self.assertTrue(callable(cold.preflight))
        self.assertTrue(callable(cold.program))
        self.assertTrue(callable(cold.restore))


if __name__ == "__main__":
    unittest.main(verbosity=2)
