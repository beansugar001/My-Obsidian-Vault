"""Pure offline unit tests for CY63300 SEHTAG Behavior Black-Box Probe (Gate 1).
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
    a_803_on: int = 1,
    a_trap_cnt: int = 1,
    a_mcause: int = 5,
    a_mepc: int = 0,
    a_slot_after: int = rb.SRAM_SENTINEL,
    plm_lw_base: int = 0,
    plm_lw_bound: int = 0,
    b1_trap_cnt: int = 0,
    b1_mcause: int = 0,
    b1_word_after: int = rb.PROBE_B1_WRITE,
    b2_trap_cnt: int = 1,
    b2_mcause: int = 5,
    b2_mepc: int = 0,
    b2_word0_after: int = rb.PROBE_B2_INIT0,
    b2_word1_after: int = rb.PROBE_B2_INIT1,
    complete: int = 1,
) -> list[int]:
    return [
        rb.MAGIC_ID,
        rb.VERSION,
        entry,
        rb.SRAM_SENTINEL,
        0x70000000,
        0x00001000,
        0,
        0,
        (entry + labels["sehtag_trap"]) & 0xFFFFFFFF,
        a_803_on,
        a_trap_cnt,
        a_mcause,
        a_mepc,
        a_slot_after,
        plm_lw_base,
        plm_lw_bound,
        b1_trap_cnt,
        b1_mcause,
        b1_word_after,
        b2_trap_cnt,
        b2_mcause,
        b2_mepc,
        b2_word0_after,
        b2_word1_after,
        0,
        complete,
    ]


class TestSehtagProbeOffline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build_dir = _latest_build_dir()
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.labels = cls.manifest["static_audit"]["labels"]
        cls.raw_bin = (cls.build_dir / f"{rb.STEM}.bin").read_bytes()
        cls.disasm = (cls.build_dir / f"{rb.STEM}.disasm.log").read_text(encoding="utf-8")

    def test_01_static_disassembly_and_whitelist_positive(self) -> None:
        audit = rb.parse_disassembly(self.disasm, self.raw_bin)
        self.assertEqual(audit["code_bytes"], 512)
        self.assertEqual(audit["instruction_count"], 128)
        self.assertEqual(audit["forbidden_subword_count"], 0)
        self.assertEqual(audit["tp_usage_count"], 0)
        self.assertEqual(audit["forbidden_non_ra_jr"], 0)
        self.assertEqual(audit["mcycle_usage_count"], 0)
        self.assertTrue(audit["start_clears_complete_slot"])
        self.assertTrue(audit["trap_first_inst_disables_803"])
        self.assertEqual(audit["first_instruction_hex"], "97040000")
        self.assertEqual(len(audit["sehtag_whitelisted_custom_insts"]), 6)
        wrtags = [x for x in audit["sehtag_whitelisted_custom_insts"] if x["name"] == "WRTAG"]
        self.assertEqual(len(wrtags), 2)
        self.assertTrue(all(x["rs1_equals_rd"] and x["rd"] == 19 for x in wrtags))

    def test_02_static_disassembly_negative_guards(self) -> None:
        # 1. Reject WRTAG with rs1 != rd (e.g. rs1=0, rd=s3 -> 0x001009DB)
        bad_wrtag = self.disasm.replace("001989db", "001009db")
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(bad_wrtag, self.raw_bin)

        # 2. Reject unwhitelisted custom opcode
        bad_custom = self.disasm.replace("0130007b", "0130002b")
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(bad_custom, self.raw_bin)

        # 3. Reject tp (x4) usage
        bad_tp = self.disasm.replace("addi\ts4,zero,1", "addi\ttp,zero,1")
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(bad_tp, self.raw_bin)

        # 4. Reject sub-word store
        bad_sb = self.disasm.replace("sw\tt0,0(s0)", "sb\tt0,0(s0)")
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(bad_sb, self.raw_bin)

        # 5. Reject non-standard ret jalr
        bad_jr = self.disasm.replace("00008067          \tjalr\tzero,0(ra)", "00028067          \tjalr\tzero,0(t0)")
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(bad_jr, self.raw_bin)

        # 6. Reject mcycle (0xB00)
        bad_mcyc = self.disasm.replace("800022f3          \tcsrrs\tt0,0x800,zero", "b00022f3          \tcsrrs\tt0,mcycle,zero")
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(bad_mcyc, self.raw_bin)

        # 7. Reject tampered tail park guard
        bad_bin = self.raw_bin[:-4] + b"\x13\x00\x00\x00"
        with self.assertRaises(RuntimeError):
            rb.parse_disassembly(self.disasm, bad_bin)

    def test_03_dual_mode_rtl_artifacts_and_hw_state(self) -> None:
        m1 = json.loads((self.build_dir / "sim_mode1_normal_plm_analysis.json").read_text(encoding="utf-8"))
        m2 = json.loads((self.build_dir / "sim_mode2_zero_lw_plm_model_analysis.json").read_text(encoding="utf-8"))

        self.assertEqual(self.manifest["simulation"], "PASS")
        self.assertTrue(self.manifest["dual_mode_ra_equals_park"])
        self.assertTrue(self.manifest["mode1_vs_mode2_non_lw_fields_identical"])

        self.assertEqual(m1["diagnosis_code"], "SEHTAG_FULL_CHAIN_ACTIVE_1CYC_DELAYED")
        self.assertEqual(m2["diagnosis_code"], "SEHTAG_FULL_CHAIN_ACTIVE_1CYC_DELAYED")
        self.assertEqual(m1["behavior_flags"]["plm_lw_observation"], "PLM_LW_READABLE")
        self.assertEqual(m2["behavior_flags"]["plm_lw_observation"], "PLM_LW_ZERO_MODEL")

        for m in (m1, m2):
            hw = m["internal_hw_observations"]
            self.assertEqual(hw["peak_tag_s3"], 1)
            self.assertEqual(hw["peak_bnb_idx_valid_s3"], 1)
            self.assertEqual(hw["peak_bnb_base0"].lower(), "0x2000f200")
            self.assertEqual(hw["peak_bnb_bound0"].lower(), "0x2000f20f")
            self.assertEqual(hw["peak_bnb_state0"], "11")
            self.assertEqual(hw["peak_plm0"].lower(), "0x2000f200")
            self.assertEqual(hw["peak_plm1"].lower(), "0x2000f20f")
            self.assertEqual(hw["final_tag_s3"].lower(), "0x0")
            self.assertTrue(m["ra_equals_park"])
            self.assertGreaterEqual(m["park_hits_per_100_cycles"], 30)

    def test_04_diagnostic_classifier_all_branches_and_3_bases(self) -> None:
        for base in (0x00000000, 0x00080000, 0x00100000):
            # Branch 1: Same-cycle combinational OOB rejection (taped-out fix)
            w1 = _make_mailbox(self.labels, entry=base, plm_lw_base=0, plm_lw_bound=0,
                               b2_word0_after=rb.PROBE_B2_INIT0, b2_word1_after=rb.PROBE_B2_INIT1)
            d1 = rb.diagnose_probe_mailbox(w1, self.labels)
            self.assertTrue(d1["transport_ok"])
            self.assertEqual(d1["diagnosis_code"], "SEHTAG_FULL_CHAIN_ACTIVE_SAME_CYCLE")
            self.assertEqual(d1["behavior_flags"]["plm_lw_observation"], "PLM_LW_ZERO_MODEL")

            # Branch 2: 1-cycle registered bnbcache rejection (public RTL behavior)
            w2 = _make_mailbox(self.labels, entry=base, plm_lw_base=rb.OBJ_BASE, plm_lw_bound=rb.OBJ_BOUND,
                               b2_word0_after=rb.PROBE_B2_WRITE, b2_word1_after=rb.PROBE_B2_INIT1)
            d2 = rb.diagnose_probe_mailbox(w2, self.labels)
            self.assertTrue(d2["transport_ok"])
            self.assertEqual(d2["diagnosis_code"], "SEHTAG_FULL_CHAIN_ACTIVE_1CYC_DELAYED")
            self.assertEqual(d2["behavior_flags"]["plm_lw_observation"], "PLM_LW_READABLE")

        # Branch 3: Checker alive (Probe A rejected), but Probe B1 also rejected
        w3 = _make_mailbox(self.labels, b1_trap_cnt=1, b1_mcause=5, b1_word_after=rb.PROBE_B1_INIT)
        d3 = rb.diagnose_probe_mailbox(w3, self.labels)
        self.assertTrue(d3["transport_ok"])
        self.assertEqual(d3["diagnosis_code"], "SEHTAG_CHECKER_ONLY_REG_MISMATCH")

        # Branch 4: Checker not triggered at all (Probe A wrote 0xDEADBEEF)
        w4 = _make_mailbox(self.labels, a_803_on=0, a_trap_cnt=0, a_mcause=0, a_slot_after=rb.PROBE_A_POISON,
                           b2_trap_cnt=0, b2_mcause=0, b2_word0_after=rb.PROBE_B2_WRITE, b2_word1_after=rb.PROBE_B2_WRITE)
        d4 = rb.diagnose_probe_mailbox(w4, self.labels)
        self.assertTrue(d4["transport_ok"])
        self.assertEqual(d4["diagnosis_code"], "SEHTAG_CHECKER_NOT_TRIGGERED")

        # Branch 5: Tag active, B1 allowed, but B2 OOB not rejected
        w5 = _make_mailbox(self.labels, b2_trap_cnt=0, b2_mcause=0,
                           b2_word0_after=rb.PROBE_B2_WRITE, b2_word1_after=rb.PROBE_B2_WRITE)
        d5 = rb.diagnose_probe_mailbox(w5, self.labels)
        self.assertTrue(d5["transport_ok"])
        self.assertEqual(d5["diagnosis_code"], "SEHTAG_TAG_ACTIVE_BOUND_NOT_REJECTED")

    def test_05_capture_dir_double_read_and_gate2_refusal(self) -> None:
        page = (self.build_dir / rb.CANDIDATE_NAME).read_bytes()
        words = _make_mailbox(self.labels, entry=0x00080000)
        blob = struct.pack(f"<{rb.MAILBOX_WORDS}I", *words)

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "mailbox_a.bin").write_bytes(blob)
            (d / "mailbox_b.bin").write_bytes(blob)
            (d / "startup_page.bin").write_bytes(page)
            ok = rb.analyze_capture_dir(d, page, self.labels)
            self.assertTrue(ok["transport_ok"])
            self.assertEqual(ok["diagnosis_code"], "SEHTAG_FULL_CHAIN_ACTIVE_SAME_CYCLE")

            # Mismatched snapshot B must fail transport integrity
            (d / "mailbox_b.bin").write_bytes(b"\x00" * len(blob))
            bad = rb.analyze_capture_dir(d, page, self.labels)
            self.assertFalse(bad["transport_ok"])
            self.assertEqual(bad["diagnosis_code"], "TRANSPORT_OR_BOOT_INTEGRITY_FAIL")

        # Gate 2 refusal without --authorize-gate2 (zero hardware contact)
        for act in ("preflight", "program", "cold", "restore"):
            argv = [act, str(self.build_dir)] if act == "preflight" else [act, str(self.build_dir), str(HERE / "board_runs" / "dummy")]
            with self.assertRaises(RuntimeError) as ctx:
                rb.main(argv)
            self.assertIn("REFUSED", str(ctx.exception))

    def test_06_zero_pyc_pollution(self) -> None:
        pycs = list(HERE.rglob("*.pyc"))
        self.assertEqual(pycs, [], f"Found stray .pyc files: {pycs}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
