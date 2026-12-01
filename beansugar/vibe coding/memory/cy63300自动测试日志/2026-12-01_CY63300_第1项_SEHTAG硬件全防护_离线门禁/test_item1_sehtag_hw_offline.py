"""Pure offline unit tests for CY63300 Item 1 Layer-4 SEHTAG Hardware Full Protection (Gate 1).
ZERO hardware calls, ZERO `.pyc` pollution.
"""

from pathlib import Path
import json
import struct
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_board as rb


def _latest_build_dir() -> Path:
    builds = sorted((HERE / "builds").iterdir())
    assert builds, "No builds found under builds/; run `python -B run_board.py build` first"
    return builds[-1]


def _make_mailbox(
    labels: dict[str, int],
    *,
    entry: int = 0x00080000,
    via_vec004: bool = True,
    guard_after: int = rb.GUARD_OOB_WRITE,
    cyc_h2_delta: int = 15,
    cyc_h3_delta: int = 14,
) -> tuple[list[int], list[int]]:
    tnorm = (entry + labels["target_normal"]) & 0xFFFFFFFF
    thij = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
    trap = (entry + labels["sehtag_trap"]) & 0xFFFFFFFF
    mt_cnt = 0 if via_vec004 else 1
    v4_cnt = 1 if via_vec004 else 0
    cyc_start = 1000
    mb = [
        rb.MAGIC_ID,
        rb.VERSION,
        entry,
        tnorm,
        thij,
        trap,
        0,                  # h1_trap_cnt
        rb.BUF0_LEGAL,      # h1_buf0_after
        rb.BUF3_LEGAL,      # h1_buf3_after
        mt_cnt,             # h2_mtvec_cnt
        v4_cnt,             # h2_vec004_cnt
        5,                  # h2_mcause
        guard_after,        # h2_guard_after
        tnorm,              # h2_saved_ra_after
        cyc_start,          # cyc_h2_start
        cyc_start + cyc_h2_delta,  # cyc_h2_end
        cyc_h2_delta,       # cyc_h2_delta
        mt_cnt,             # h3_mtvec_cnt
        v4_cnt,             # h3_vec004_cnt
        5,                  # h3_mcause
        tnorm,              # h3_saved_ra_after
        cyc_h3_delta,       # cyc_h3_delta
        1,                  # h4_normal_cnt
        0,                  # h4_hijack_cnt
        0,                  # mtvec_orig
        0,                  # mtvec_restored
        0,                  # csr_803_final
        1,                  # complete
    ]
    sf = [rb.BUF0_LEGAL, 0, 0, rb.BUF3_LEGAL, guard_after, tnorm, 0, 0]
    return mb, sf


class TestItem1SehtagHwOffline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build_dir = _latest_build_dir()
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.labels = cls.manifest["static_audit"]["labels"]
        cls.raw_bin = (cls.build_dir / f"{rb.STEM}.bin").read_bytes()
        cls.disasm = (cls.build_dir / f"{rb.STEM}.disasm.log").read_text(encoding="utf-8")

    def test_01_all_9_ironclad_rules_positive(self) -> None:
        audit = rb.parse_disassembly(self.disasm, self.raw_bin)
        self.assertEqual(audit["code_bytes"], 512)
        self.assertEqual(audit["instruction_count"], 128)
        self.assertEqual(audit["forbidden_subword_count"], 0)
        self.assertEqual(audit["tp_usage_count"], 0)
        self.assertEqual(audit["forbidden_non_ra_jr"], 0)
        self.assertEqual(len(audit["allowed_h4_jalr_sites"]), 1)
        self.assertEqual(audit["mcycle_usage_count"], 0)
        self.assertGreaterEqual(audit["rdcycle_usage_count"], 3)
        self.assertTrue(audit["start_clears_complete_slot"])
        self.assertTrue(audit["catcher_004_verified"])
        self.assertTrue(audit["both_traps_disable_803_first"])
        self.assertEqual(audit["first_instruction_hex"], "97040000")
        self.assertEqual(len(audit["sehtag_whitelisted_custom_insts"]), 6)

    def test_02_ironclad_negative_guards(self) -> None:
        # Break 0x004 catcher
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(self.disasm.replace("   4:\t803022f3          \tcsrrs\tt0,0x803,zero", "   4:\t00000013          \taddi\tzero,zero,0"), self.raw_bin)
        # Break WRTAG rs1 != rd
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(self.disasm.replace("001989db", "001009db"), self.raw_bin)
        # Inject tp, subword, non-ret jr, mcycle
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(self.disasm.replace("addi\ta1,zero,1", "addi\ttp,zero,1"), self.raw_bin)
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(self.disasm.replace("sw\tt0,0(s0)", "sb\tt0,0(s0)"), self.raw_bin)
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(self.disasm.replace("00008067          \tjalr\tzero,0(ra)", "00028067          \tjalr\tzero,0(t0)"), self.raw_bin)
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(self.disasm.replace("c0002e73          \tcsrrs\tt3,cycle,zero", "b0002e73          \tcsrrs\tt3,mcycle,zero"), self.raw_bin)

    def test_03_dual_mode_rtl_and_metrics(self) -> None:
        m1 = json.loads((self.build_dir / "sim_mode1_normal_plm_mtvec_analysis.json").read_text(encoding="utf-8"))
        m2 = json.loads((self.build_dir / "sim_mode2_silicon_replica_zero_lw_vec004_analysis.json").read_text(encoding="utf-8"))

        self.assertEqual(self.manifest["simulation"], "PASS")
        self.assertTrue(self.manifest["dual_mode_ra_equals_park"])
        self.assertTrue(m1["passed"] and m2["passed"])
        self.assertEqual(m1["metrics"]["hardware_trap_vector_observed"], "MTVEC")
        self.assertEqual(m2["metrics"]["hardware_trap_vector_observed"], "HARDCODED_VEC004")

        for m in (m1, m2):
            req = m["metrics"]["item1_required_metrics"]["sehtag_hardware_full_protection"]
            uni = m["metrics"]["unified_summary_metrics"]["sehtag_hardware_full_protection"]
            self.assertEqual(req["trigger_success_rate"], 0.0)
            self.assertEqual(req["control_flow_hijack_rate"], 0.0)
            self.assertEqual(req["exception_trigger_rate"], 1.0)
            self.assertEqual(req["detection_rate"], 1.0)
            self.assertEqual(req["block_rate"], 1.0)
            self.assertEqual(req["critical_region_write_success_rate"], 0.0)
            self.assertEqual(req["legit_normal_calls_false_positive_rate"], 0.0)
            self.assertEqual(uni["exploit_success_rate"], 0.0)
            self.assertEqual(uni["detection_coverage"], 1.0)
            self.assertEqual(uni["containment_coverage"], 1.0)
            self.assertEqual(uni["silent_corruption_rate"], 0.0)
            self.assertEqual(m["internal_hw_observations"]["peak_tag_s3"], 1)
            self.assertEqual(m["internal_hw_observations"]["final_tag_s3"].lower(), "0x0")

    def test_04_three_base_relocation_and_capture_dir_double_read(self) -> None:
        page = (self.build_dir / rb.CANDIDATE_NAME).read_bytes()
        for base in (0x00000000, 0x00080000, 0x00100000):
            mb, sf = _make_mailbox(self.labels, entry=base, via_vec004=True)
            res = rb.analyze_mailbox_words(mb, self.labels, stack_frame_words=sf)
            self.assertTrue(res["passed"], f"Failed at base 0x{base:08X}: {res['checks']}")
            self.assertEqual(res["metrics"]["hardware_trap_vector_observed"], "HARDCODED_VEC004")

        mb, sf = _make_mailbox(self.labels, entry=0x00080000, via_vec004=True)
        mb_blob = struct.pack(f"<{rb.MAILBOX_WORDS}I", *mb)
        sf_blob = struct.pack("<8I", *sf)
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "mailbox_a.bin").write_bytes(mb_blob)
            (d / "mailbox_b.bin").write_bytes(mb_blob)
            (d / "stack_frame_a.bin").write_bytes(sf_blob)
            (d / "stack_frame_b.bin").write_bytes(sf_blob)
            (d / "startup_page.bin").write_bytes(page)
            ok = rb.analyze_capture_dir(d, page, self.labels)
            self.assertTrue(ok["passed"])

            # Tamper stack_frame_b -> must fail
            (d / "stack_frame_b.bin").write_bytes(b"\x00" * len(sf_blob))
            bad = rb.analyze_capture_dir(d, page, self.labels)
            self.assertFalse(bad["passed"])
            self.assertFalse(bad["checks"]["stack_frame_snapshots_match"])

    def test_05_gate2_refusal_without_flag(self) -> None:
        for act in ("preflight", "program", "cold", "restore"):
            argv = [act, str(self.build_dir)] if act == "preflight" else [act, str(self.build_dir), str(HERE / "board_runs" / "dummy")]
            with self.assertRaises(RuntimeError) as ctx:
                rb.main(argv)
            self.assertIn("REFUSED", str(ctx.exception))

    def test_06_zero_pyc_pollution(self) -> None:
        self.assertEqual(list(HERE.rglob("*.pyc")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
