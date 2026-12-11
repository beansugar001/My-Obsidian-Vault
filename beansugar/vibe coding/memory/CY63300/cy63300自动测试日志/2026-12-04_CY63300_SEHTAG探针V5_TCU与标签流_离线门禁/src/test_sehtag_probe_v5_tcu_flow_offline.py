"""Pure offline unit tests for CY63300 SEHTAG Probe V5 (Pure-Hardware {P, T, SL} + TCU Pillars)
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

import run_board_v5_tcu_flow as v5  # noqa: E402


def _latest_build() -> Path:
    builds = sorted((HERE / "builds").glob("v5_*"))
    if not builds:
        raise RuntimeError("No v5 build directory found")
    return builds[-1]


def _make_mailbox(**overrides) -> list[int]:
    d = {
        "magic": v5.MAGIC,
        "entry": 0x00080000,
        "stage_reached": 9,
        "mtvec_orig": 0x00000000,
        "t1_trap_cnt": 1,
        "t1_mcause": 5,
        "t1_rd_after": v5.T1_RD_SENTINEL,
        "t2a_trap_cnt": 1,
        "t2a_mcause": 5,
        "t2a_rd_after": v5.T2A_RD_SENTINEL,
        "t2b_trap_cnt": 0,
        "t2b_mcause": 0,
        "t2b_rd_after": v5.T2B_EXPECTED_DIFF,
        "t2c_trap_cnt": 1,
        "t2c_mcause": 5,
        "t2c_rd_after": v5.T2C_RD_SENTINEL,
        "t3a_trap_cnt": 1,
        "t3a_mcause": 5,
        "t3a_mem_after": v5.T3A_MEM_SEED,
        "t3b_trap_cnt": 0,
        "t3b_mcause": 0,
        "t3b_mem_after": v5.T3B_MEM_WRITE,
        "t4a_trap_cnt": 1,
        "t4a_mcause": 5,
        "t4a_mem_after": v5.T4A_MEM_SEED,
        "t4b_trap_cnt": 0,
        "t4b_mcause": 0,
        "t4b_mem_after": v5.T4B_MEM_WRITE,
        "total_mtvec_cnt": 0,
        "total_vec004_cnt": 5,
        "complete": 1,
    }
    d.update(overrides)
    return [d[k] for k in v5.MAILBOX_FIELDS]


class TestSehtagProbeV5Offline(unittest.TestCase):
    def setUp(self) -> None:
        self.build_dir = _latest_build()
        self.page, self.labels, self.manifest = v5.verified_build(self.build_dir)

    def test_01_exact_512b_and_9_ironclad_rules(self) -> None:
        sa = self.manifest["static_audit"]
        self.assertTrue(sa["passed"], msg=f"Static audit failed: {sa['errors']}")
        self.assertEqual(len(self.page), 512)
        self.assertEqual(sa["instruction_count"], 128)
        self.assertEqual(sa["subword_count"], 0)
        self.assertEqual(sa["tp_count"], 0)
        self.assertEqual(sa["non_ret_jalr_count"], 0)
        self.assertEqual(sa["mcycle_count"], 0)
        self.assertTrue(sa["pic_three_bases_verified"])
        self.assertEqual(sa["first_five_words_hex"][0], "0x00000497")
        self.assertEqual(sa["first_five_words_hex"][1], "0x803022F3")
        self.assertEqual(sa["first_five_words_hex"][3], "0x2000F437")
        self.assertEqual(sa["first_five_words_hex"][4], "0x06042C23")
        self.assertEqual(sa["tail_four_words_hex"], ["0x004000EF", "0x0000006F", "0x0000006F", "0x0000006F"])
        self.assertEqual(len(sa["rv32m_instructions"]), 1)
        self.assertEqual(sa["rv32m_instructions"][0]["word"], "0x02E987B3")

    def test_02_static_audit_rejects_mutations(self) -> None:
        dis = (self.build_dir / f"{v5.STEM}.disasm.txt").read_text(encoding="utf-8")
        words = list(struct.unpack("<128I", self.page))
        nop_idx = next(i for i, w in enumerate(words) if w == 0x00000013)

        # Reject non-whitelisted custom word (e.g. HAT 0x0000550B)
        m1 = list(words)
        m1[nop_idx] = 0x0000550B
        self.assertFalse(v5.verify_static_rules(struct.pack("<128I", *m1), dis)["passed"])

        # Reject subword load `lbu a5, 0(a4)` (0x00074783)
        m2 = list(words)
        m2[nop_idx] = 0x00074783
        r2 = v5.verify_static_rules(struct.pack("<128I", *m2), dis)
        self.assertFalse(r2["passed"])
        self.assertGreater(r2["subword_count"], 0)

        # Reject non-ret jalr `jalr zero, 0(s11)` (0x000D8067)
        m3 = list(words)
        m3[nop_idx] = 0x000D8067
        r3 = v5.verify_static_rules(struct.pack("<128I", *m3), dis)
        self.assertFalse(r3["passed"])
        self.assertGreater(r3["non_ret_jalr_count"], 0)

    def test_03_dual_mode_rtl_sims_all_8_controls_pass(self) -> None:
        m1 = self.manifest["sim_modes"]["zero_read_plm_mtvec"]
        m2 = self.manifest["sim_modes"]["zero_read_plm_vec004_tb_model"]
        for m, exp_vec in ((m1, "MTVEC"), (m2, "HARDCODED_VEC004")):
            self.assertTrue(m["rtl_sim_passed"])
            self.assertTrue(m["full_completion_ok"])
            self.assertEqual(m["overall_code"], "V5_ALL_4_PILLARS_HW_ALIVE")
            self.assertEqual(m["trap_vector_observed"], exp_vec)
            self.assertEqual(m["final_ra"], "0x000001F4")
            self.assertEqual(m["final_csr_state"], {"mtvec": "0x00000000", "safety_check_en": 0})
            self.assertEqual(set(m["pillars"].values()), {"PASS"})
            self.assertTrue(all(st["passed"] for st in m["subtests"].values()))
        self.assertTrue(m2["tb_applied_vec004_model"])

    def test_04_independent_pillar_classifier_and_positive_control_guards(self) -> None:
        # All 4 pillars PASS
        r_all = v5.diagnose_v5(_make_mailbox())
        self.assertEqual(r_all["overall_code"], "V5_ALL_4_PILLARS_HW_ALIVE")

        # T2b positive control false positive -> T2 MUST FAIL while T1, T3, T4 stay PASS!
        r_fp = v5.diagnose_v5(_make_mailbox(t2b_trap_cnt=1, t2b_mcause=5, t2b_rd_after=v5.T2B_RD_SENTINEL))
        self.assertEqual(r_fp["pillars"]["T2_tcu_ptr_arith"], "FAIL")
        self.assertEqual(r_fp["pillars"]["T1_provenance_lw"], "PASS")
        self.assertEqual(r_fp["pillars"]["T3_setrust_flow"], "PASS")
        self.assertEqual(r_fp["pillars"]["T4_setsl_flow"], "PASS")
        self.assertEqual(r_fp["overall_code"], "V5_PARTIAL_HW_ALIVE__ALIVE_T1_T3_T4__DEAD_T2")

        # T3a fails (no trap, value overwritten) + T4a fails (trapped after write) -> T1 & T2 alive, T3 & T4 dead
        r_part = v5.diagnose_v5(_make_mailbox(
            t3a_trap_cnt=0, t3a_mcause=0, t3a_mem_after=0xBAD01111,
            t4a_trap_cnt=1, t4a_mcause=5, t4a_mem_after=0xBAD02222,
        ))
        self.assertEqual(r_part["pillars"]["T3_setrust_flow"], "FAIL")
        self.assertEqual(r_part["pillars"]["T4_setsl_flow"], "FAIL")
        self.assertEqual(r_part["overall_code"], "V5_PARTIAL_HW_ALIVE__ALIVE_T1_T2__DEAD_T3_T4")

        # All 4 failed
        r_none = v5.diagnose_v5(_make_mailbox(
            t1_trap_cnt=0, t2a_trap_cnt=0, t3a_trap_cnt=0, t4a_trap_cnt=0,
        ))
        self.assertEqual(r_none["overall_code"], "V5_ALL_4_PILLARS_FAILED")

        # Partial incomplete run
        r_inc = v5.diagnose_v5(_make_mailbox(stage_reached=5, complete=0))
        self.assertEqual(r_inc["overall_code"], "INCOMPLETE_RUN_STOPPED_AT_STAGE_5")
        self.assertEqual(r_inc["pillars"]["T1_provenance_lw"], "PASS")
        self.assertEqual(r_inc["pillars"]["T2_tcu_ptr_arith"], "PASS")
        self.assertEqual(r_inc["pillars"]["T3_setrust_flow"], "NOT_REACHED")

    def test_05_analyze_capture_dir_and_gate2_guards(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            mb = struct.pack(f"<{v5.MAILBOX_WORDS}I", *_make_mailbox())
            obj = struct.pack(
                "<6I",
                v5.T1_MEM_SEED, v5.T3A_MEM_SEED, v5.T3B_MEM_WRITE,
                v5.T4A_MEM_SEED, v5.T4B_MEM_WRITE, 0x00000497,
            )
            (d / "mailbox_a.bin").write_bytes(mb)
            (d / "mailbox_b.bin").write_bytes(mb)
            (d / "obj_sram_a.bin").write_bytes(obj)
            (d / "obj_sram_b.bin").write_bytes(obj)
            (d / "startup_page.bin").write_bytes(self.page)
            ok = v5.analyze_capture_dir(d, self.page)
            self.assertTrue(ok["full_completion_ok"])
            self.assertEqual(ok["overall_code"], "V5_ALL_4_PILLARS_HW_ALIVE")
            self.assertTrue(ok["completion_checks"]["direct_obj_sram_matches_mailbox"])

        with self.assertRaises(RuntimeError) as ctx:
            v5.main(["preflight", str(self.build_dir)])
        self.assertIn("REFUSED", str(ctx.exception))

        with patch.object(v5, "_list_running_process_names", return_value=["openocd.exe"]):
            with self.assertRaises(RuntimeError) as ctx2:
                v5.require_probe_idle()
            self.assertIn("openocd.exe", str(ctx2.exception))

    def test_06_load_board_scaffold_offline(self) -> None:
        cold, debug_process_running = v5._load_board_scaffold()
        self.assertEqual(cold.ROOT, v5.HERE / "board_runs")
        self.assertTrue(callable(debug_process_running))
        self.assertTrue(callable(cold.preflight))
        self.assertTrue(callable(cold.program))
        self.assertTrue(callable(cold.restore))


if __name__ == "__main__":
    unittest.main(verbosity=2)
