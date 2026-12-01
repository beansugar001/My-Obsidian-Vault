"""Pure offline unit tests for CY63300 SEHTAG Behavior Black-Box Probe V2 (Gate 1).
ZERO hardware calls, ZERO `.pyc` pollution, verifies V1 assets untouched.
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

import run_board_v2 as rb2


def _latest_v2_build_dir() -> Path:
    builds = sorted(p for p in (HERE / "builds").iterdir() if p.name.startswith("v2_"))
    assert builds, "No V2 builds found under builds/; run `python -B run_board_v2.py build` first"
    return builds[-1]


def _make_v2_mailbox(
    labels: dict[str, int],
    *,
    entry: int = 0x00080000,
    stage_reached: int = 5,
    plm_lw_base: int = 0,
    plm_lw_bound: int = 0,
    b1_mtvec_cnt: int = 0,
    b1_vec004_cnt: int = 0,
    b1_mcause: int = 0,
    b1_word_after: int = rb2.PROBE_B1_WRITE,
    b2_mtvec_cnt: int = 1,
    b2_vec004_cnt: int = 0,
    b2_mcause: int = 5,
    b2_word0_after: int = rb2.PROBE_B2_INIT0,
    b2_word1_after: int = rb2.PROBE_B2_INIT1,
    a_mtvec_cnt: int = 1,
    a_vec004_cnt: int = 0,
    a_mcause: int = 5,
    a_slot_after: int = rb2.PROBE_A_INIT,
    mtvec_orig: int = 0,
    mtvec_restored: int = 0,
    csr_803_final: int = 0,
    complete: int = 1,
) -> list[int]:
    return [
        rb2.MAGIC_ID,
        rb2.VERSION,
        entry,
        (entry + labels["sehtag_trap"]) & 0xFFFFFFFF,
        stage_reached,
        plm_lw_base,
        plm_lw_bound,
        b1_mtvec_cnt,
        b1_vec004_cnt,
        b1_mcause,
        b1_word_after,
        b2_mtvec_cnt,
        b2_vec004_cnt,
        b2_mcause,
        b2_word0_after,
        b2_word1_after,
        a_mtvec_cnt,
        a_vec004_cnt,
        a_mcause,
        a_slot_after,
        mtvec_orig,
        mtvec_restored,
        csr_803_final,
        complete,
    ]


class TestSehtagProbeV2Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build_dir = _latest_v2_build_dir()
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.labels = cls.manifest["static_audit"]["labels"]
        cls.raw_bin = (cls.build_dir / f"{rb2.STEM}.bin").read_bytes()
        cls.disasm = (cls.build_dir / f"{rb2.STEM}.disasm.log").read_text(encoding="utf-8")

    def test_01_v1_assets_intact_and_v2_static_positive(self) -> None:
        # Confirm V1 source and V1 candidate untouched
        v1_cand = HERE / "builds" / "20261201_155037_573041" / "candidate_sehtag_behavior_probe.bin"
        self.assertEqual(rb2.file_hash(v1_cand), "c356ad156b02d1592c80417c85ca7fe93b637b1013c9a06b2d6ff773c8bd253e")
        self.assertEqual(rb2.file_hash(HERE / "sehtag_behavior_probe.S"), "88dac6549e83c13b67dd80d6fcd15a2f51a19207064bd80a9e1e650c1322db14")

        audit = rb2.parse_disassembly(self.disasm, self.raw_bin)
        self.assertEqual(audit["code_bytes"], 512)
        self.assertEqual(audit["instruction_count"], 128)
        self.assertEqual(audit["forbidden_subword_count"], 0)
        self.assertEqual(audit["tp_usage_count"], 0)
        self.assertEqual(audit["forbidden_non_ra_jr"], 0)
        self.assertEqual(audit["mcycle_usage_count"], 0)
        self.assertTrue(audit["start_clears_complete_slot"])
        self.assertTrue(audit["catcher_004_verified"])
        self.assertTrue(audit["both_traps_disable_803_first"])
        self.assertEqual(audit["first_instruction_hex"], "97040000")
        self.assertEqual(len(audit["sehtag_whitelisted_custom_insts"]), 6)

    def test_02_v2_static_negative_guards(self) -> None:
        # Break 0x004 csrr 0x803 catcher
        bad_004 = self.disasm.replace("   4:\t803022f3          \tcsrrs\tt0,0x803,zero", "   4:\t00000013          \taddi\tzero,zero,0")
        with self.assertRaises(RuntimeError):
            rb2.parse_disassembly(bad_004, self.raw_bin)

        # Break trap_at_004 first instruction csrw 0x803, zero
        bad_t004 = self.disasm.replace(" 1d8:\t80301073          \tcsrrw\tzero,0x803,zero", " 1d8:\t00000013          \taddi\tzero,zero,0")
        with self.assertRaises(RuntimeError):
            rb2.parse_disassembly(bad_t004, self.raw_bin)

        # Break WRTAG rs1 != rd
        bad_wrtag = self.disasm.replace("001989db", "001009db")
        with self.assertRaises(RuntimeError):
            rb2.parse_disassembly(bad_wrtag, self.raw_bin)

        # Inject tp, subword, non-ret jr, mcycle
        with self.assertRaises(RuntimeError):
            rb2.parse_disassembly(self.disasm.replace("addi\ts4,zero,1", "addi\ttp,zero,1"), self.raw_bin)
        with self.assertRaises(RuntimeError):
            rb2.parse_disassembly(self.disasm.replace("sw\tt0,0(s0)", "sb\tt0,0(s0)"), self.raw_bin)
        with self.assertRaises(RuntimeError):
            rb2.parse_disassembly(self.disasm.replace("00008067          \tjalr\tzero,0(ra)", "00028067          \tjalr\tzero,0(t0)"), self.raw_bin)
        with self.assertRaises(RuntimeError):
            rb2.parse_disassembly(self.disasm.replace("803022f3", "b00022f3"), self.raw_bin)

    def test_03_tri_mode_rtl_verification(self) -> None:
        m1 = json.loads((self.build_dir / "sim_mode1_normal_plm_analysis.json").read_text(encoding="utf-8"))
        m2 = json.loads((self.build_dir / "sim_mode2_zero_lw_plm_model_analysis.json").read_text(encoding="utf-8"))
        m3 = json.loads((self.build_dir / "sim_mode3_hardcoded_vec004_model_analysis.json").read_text(encoding="utf-8"))

        self.assertEqual(self.manifest["simulation"], "PASS")
        self.assertTrue(self.manifest["tri_mode_ra_equals_park"])
        self.assertEqual(m1["diagnosis_code"], "B1_ALLOWED_B2_REJECTED_VIA_MTVEC")
        self.assertEqual(m2["diagnosis_code"], "B1_ALLOWED_B2_REJECTED_VIA_MTVEC")
        self.assertEqual(m3["diagnosis_code"], "B1_ALLOWED_B2_REJECTED_VIA_VEC004")

        self.assertEqual(m1["plm_lw_observation"], "PLM_LW_READABLE")
        self.assertEqual(m2["plm_lw_observation"], "PLM_LW_ZERO_MODEL")
        self.assertEqual(m3["plm_lw_observation"], "PLM_LW_READABLE")

        self.assertEqual(m3["mailbox_dec"]["b2_mtvec_cnt"], 0)
        self.assertEqual(m3["mailbox_dec"]["b2_vec004_cnt"], 1)
        self.assertEqual(m3["mailbox_dec"]["a_mtvec_cnt"], 0)
        self.assertEqual(m3["mailbox_dec"]["a_vec004_cnt"], 1)

        for m in (m1, m2, m3):
            self.assertEqual(m["stage_reached"], 5)
            self.assertTrue(m["completed_ok"])
            self.assertTrue(m["ra_equals_park"])
            self.assertEqual(m["b2_timing_mode"], "1CYC_REGISTERED_BNBCACHE")
            self.assertEqual(m["internal_hw_observations"]["peak_tag_s3"], 1)
            self.assertEqual(m["internal_hw_observations"]["final_tag_s3"].lower(), "0x0")

    def test_04_all_diagnostic_branches_and_3_bases(self) -> None:
        for base in (0x00000000, 0x00080000, 0x00100000):
            # 1. MTVEC same-cycle
            w = _make_v2_mailbox(self.labels, entry=base, b2_mtvec_cnt=1, b2_vec004_cnt=0,
                                 b2_word0_after=rb2.PROBE_B2_INIT0, b2_word1_after=rb2.PROBE_B2_INIT1)
            d = rb2.diagnose_probe_v2(w, self.labels)
            self.assertEqual(d["diagnosis_code"], "B1_ALLOWED_B2_REJECTED_VIA_MTVEC")
            self.assertEqual(d["b2_timing_mode"], "SAME_CYCLE_COMBINATIONAL")

            # 2. VEC004 1-cycle
            w = _make_v2_mailbox(self.labels, entry=base, b2_mtvec_cnt=0, b2_vec004_cnt=1,
                                 a_mtvec_cnt=0, a_vec004_cnt=1,
                                 b2_word0_after=rb2.PROBE_B2_WRITE, b2_word1_after=rb2.PROBE_B2_INIT1)
            d = rb2.diagnose_probe_v2(w, self.labels)
            self.assertEqual(d["diagnosis_code"], "B1_ALLOWED_B2_REJECTED_VIA_VEC004")
            self.assertEqual(d["b2_timing_mode"], "1CYC_REGISTERED_BNBCACHE")

        # 3. Hard-freeze at B2 (stage_reached=3, complete=0) with direct SRAM proving zero-commit!
        w_hf_b2 = _make_v2_mailbox(self.labels, stage_reached=3, complete=0)
        d_hf_b2 = rb2.diagnose_probe_v2(
            w_hf_b2,
            self.labels,
            direct_sram={
                "sram_probe_a": rb2.PROBE_A_INIT,
                "sram_b1": rb2.PROBE_B1_WRITE,
                "sram_b2_0": rb2.PROBE_B2_INIT0,
                "sram_b2_1": rb2.PROBE_B2_INIT1,
            },
        )
        self.assertTrue(d_hf_b2["base_integrity_ok"])
        self.assertFalse(d_hf_b2["completed_ok"])
        self.assertEqual(d_hf_b2["diagnosis_code"], "B1_ALLOWED_B2_HARD_FREEZE_ZERO_COMMIT")

        # 4. Hard-freeze at B1 (stage_reached=2, complete=0) with direct SRAM 0x2000F204 intact!
        w_hf_b1 = _make_v2_mailbox(self.labels, stage_reached=2, complete=0)
        d_hf_b1 = rb2.diagnose_probe_v2(
            w_hf_b1,
            self.labels,
            direct_sram={
                "sram_probe_a": rb2.PROBE_A_INIT,
                "sram_b1": rb2.PROBE_B1_INIT,
                "sram_b2_0": rb2.PROBE_B2_INIT0,
                "sram_b2_1": rb2.PROBE_B2_INIT1,
            },
        )
        self.assertEqual(d_hf_b1["diagnosis_code"], "B1_REJECTED_REG_MISMATCH_ZERO_COMMIT")

        # 5. Checker not triggered
        w_nt = _make_v2_mailbox(
            self.labels, b2_mtvec_cnt=0, b2_mcause=0, b2_word0_after=rb2.PROBE_B2_WRITE, b2_word1_after=rb2.PROBE_B2_WRITE,
            a_mtvec_cnt=0, a_mcause=0, a_slot_after=rb2.PROBE_A_POISON,
        )
        self.assertEqual(rb2.diagnose_probe_v2(w_nt, self.labels)["diagnosis_code"], "CHECKER_NOT_TRIGGERED")

    def test_05_direct_sram_capture_dir_and_gate2_refusal(self) -> None:
        page = (self.build_dir / rb2.CANDIDATE_NAME).read_bytes()
        words = _make_v2_mailbox(self.labels, entry=0x00000000, stage_reached=3, complete=0)
        mb_blob = struct.pack(f"<{rb2.MAILBOX_WORDS}I", *words)
        pa_blob = struct.pack("<I", rb2.PROBE_A_INIT)
        pb_blob = struct.pack("<6I", 0, rb2.PROBE_B1_WRITE, 0, 0, rb2.PROBE_B2_INIT0, rb2.PROBE_B2_INIT1)

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "mailbox_a.bin").write_bytes(mb_blob)
            (d / "mailbox_b.bin").write_bytes(mb_blob)
            (d / "probe_a_slot_a.bin").write_bytes(pa_blob)
            (d / "probe_a_slot_b.bin").write_bytes(pa_blob)
            (d / "probe_b_slots_a.bin").write_bytes(pb_blob)
            (d / "probe_b_slots_b.bin").write_bytes(pb_blob)
            (d / "startup_page.bin").write_bytes(page)

            res = rb2.analyze_capture_dir(d, page, self.labels)
            self.assertTrue(res["base_integrity_ok"])
            self.assertEqual(res["diagnosis_code"], "B1_ALLOWED_B2_HARD_FREEZE_ZERO_COMMIT")
            self.assertEqual(res["direct_sram_hex"]["sram_b1"], "0x55667788")
            self.assertEqual(res["direct_sram_hex"]["sram_b2_0"], "0xCAFEBABE")

            # Mismatched SRAM slot B must trigger TRANSPORT_OR_BOOT_INTEGRITY_FAIL
            (d / "probe_b_slots_b.bin").write_bytes(b"\x00" * len(pb_blob))
            bad = rb2.analyze_capture_dir(d, page, self.labels)
            self.assertFalse(bad["base_integrity_ok"])
            self.assertEqual(bad["diagnosis_code"], "TRANSPORT_OR_BOOT_INTEGRITY_FAIL")

        for act in ("preflight", "program", "cold", "restore"):
            argv = [act, str(self.build_dir)] if act == "preflight" else [act, str(self.build_dir), str(HERE / "board_runs" / "dummy")]
            with self.assertRaises(RuntimeError) as ctx:
                rb2.main(argv)
            self.assertIn("REFUSED", str(ctx.exception))

    def test_06_zero_pyc_pollution(self) -> None:
        self.assertEqual(list(HERE.rglob("*.pyc")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
