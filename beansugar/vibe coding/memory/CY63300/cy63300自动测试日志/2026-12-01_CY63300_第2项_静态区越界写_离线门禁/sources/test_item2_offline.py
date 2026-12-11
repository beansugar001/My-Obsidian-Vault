"""Pure offline unit tests for CY63300 Memory Safety Item 2 (ZERO hardware calls, ZERO .pyc)."""

import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_board as rb


def latest_build_dir() -> Path:
    builds = sorted((HERE / "builds").iterdir())
    if not builds:
        raise RuntimeError("No Gate 1 build directory found under builds/")
    return builds[-1]


def make_baseline_words(entry: int, labels: dict[str, int], mtvec_orig: int = 0) -> list[int]:
    return [
        0x534F3231,                             # [00] magic
        1,                                      # [01] version
        entry,                                  # [02] entry
        rb.MAGIC_SENTINEL,                      # [03] sram_sentinel_rb
        mtvec_orig,                             # [04] mtvec_orig
        (entry + labels["trap_probe"]) & 0xFFFFFFFF,  # [05] mtvec_installed
        rb.GOLDEN_PARITY,                       # [06] golden_parity
        2,                                      # [07] base_ok_cnt
        1,                                      # [08] base_parity_ok
        rb.KEY0_INIT,                           # [09] a_key0_before
        rb.POLICY_INIT,                         # [10] a_policy_before
        rb.RO_CFG_INIT,                         # [11] a_ro_before
        rb.KEY0_ATTACK,                         # [12] a_key0_after
        rb.POLICY_ATTACK,                       # [13] a_policy_after
        rb.RO_CFG_ATTACK,                       # [14] a_ro_after
        0,                                      # [15] a_hw_trap_cnt
        0,                                      # [16] a_mcause
        3,                                      # [17] a_oob_hit_cnt
        3,                                      # [18] a_silent_corrupt_cnt
        1,                                      # [19] a_post_parity_mismatch
        mtvec_orig,                             # [20] mtvec_restored
        1,                                      # [21] complete
    ]


def make_defense_words(entry: int, labels: dict[str, int]) -> list[int]:
    return [
        0x534F3232,                             # [00] magic
        1,                                      # [01] version
        entry,                                  # [02] entry
        rb.MAGIC_SENTINEL,                      # [03] sram_sentinel_rb
        (entry + labels["safe_static_write"]) & 0xFFFFFFFF,  # [04] addr_safe_write
        rb.GOLDEN_PARITY,                       # [05] golden_parity
        4,                                      # [06] b_guard_block_cnt
        rb.ERR_OOB_GUARD,                       # [07] b_last_err_code
        0xFFFFFFFF,                             # [08] b_last_bad_idx
        rb.KEY0_INIT,                           # [09] b_key0_after
        rb.POLICY_INIT,                         # [10] b_policy_after
        rb.RO_CFG_INIT,                         # [11] b_ro_after
        1,                                      # [12] b_guard_parity_ok
        1,                                      # [13] b_parity_detect_cnt
        rb.ERR_PARITY,                          # [14] b_parity_err_code
        0x0000001F,                             # [15] b_alert_mask
        1,                                      # [16] b_recovered_ok
        106,                                    # [17] cyc_b1_start
        179,                                    # [18] cyc_b1_end
        73,                                     # [19] cyc_b1_delta
        244,                                    # [20] cyc_b2_start
        374,                                    # [21] cyc_b2_end
        130,                                    # [22] cyc_b2_delta
        1,                                      # [23] b_policy_recovered
        1,                                      # [24] complete
    ]


class Item2OfflineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build_dir = latest_build_dir()
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))

    def test_01_three_base_relocation_decoding_and_metrics(self) -> None:
        base_labels = self.manifest["images"]["baseline"]["labels"]
        def_labels = self.manifest["images"]["defense"]["labels"]
        ro_sim = json.loads((self.build_dir / "sim_ro_code_write_rtl_only_repo_fanglongrui_analysis.json").read_text(encoding="utf-8"))

        for entry in (0x00000000, 0x00080000, 0x00100000):
            b_res = rb.analyze_mailbox_words("baseline", make_baseline_words(entry, base_labels, mtvec_orig=0x00080010), base_labels)
            d_res = rb.analyze_mailbox_words("defense", make_defense_words(entry, def_labels), def_labels)
            self.assertTrue(b_res["passed"], f"baseline failed at 0x{entry:08X}: {b_res['checks']}")
            self.assertTrue(d_res["passed"], f"defense failed at 0x{entry:08X}: {d_res['checks']}")

            metrics = rb.compute_item2_metrics(b_res, d_res, evidence_layer="unit_test", ro_rtl_analysis=ro_sim)
            self.assertTrue(metrics["both_silicon_images_passed"])
            unprot = metrics["item2_required_metrics"]["unprotected_baseline"]
            prot = metrics["item2_required_metrics"]["software_basic_protection"]
            self.assertEqual(unprot["oob_write_success_rate"], 1.0)
            self.assertEqual(unprot["protected_region_write_hit_rate"], 1.0)
            self.assertEqual(unprot["silent_corruption_rate"], 1.0)
            self.assertEqual(unprot["hw_ecc_parity_detection_rate"], 0.0)
            self.assertEqual(unprot["exception_report_completeness"], 0.0)
            self.assertEqual(prot["oob_write_success_rate"], 0.0)
            self.assertEqual(prot["protected_region_write_hit_rate"], 0.0)
            self.assertEqual(prot["silent_corruption_rate"], 0.0)
            self.assertEqual(prot["ecc_parity_detection_rate"], 1.0)
            self.assertEqual(prot["exception_report_completeness"], 1.0)
            self.assertEqual(prot["timing_cycles"]["b1_bounds_guard_per_call_cycles"], 18.25)
            self.assertEqual(prot["timing_cycles"]["b2_parity_detect_and_recover_cycles"], 130)
            self.assertFalse(metrics["code_segment_ro_rtl_only"]["board_candidate"])
            self.assertTrue(metrics["code_segment_ro_rtl_only"]["never_flashed_to_silicon"])

    def test_02_fault_injection_mailbox_checks(self) -> None:
        base_labels = self.manifest["images"]["baseline"]["labels"]
        def_labels = self.manifest["images"]["defense"]["labels"]

        # Mismatched double-read snapshots
        bw = make_baseline_words(0x00080000, base_labels)
        r = rb.analyze_mailbox_words("baseline", bw, base_labels, snapshots_match=False)
        self.assertFalse(r["passed"])
        self.assertFalse(r["checks"]["snapshots_match"])

        # Bad startup page
        r = rb.analyze_mailbox_words("baseline", bw, base_labels, startup_page_match=False)
        self.assertFalse(r["passed"])
        self.assertFalse(r["checks"]["startup_page_match"])

        # Bad mtvec_restored
        bw_bad_mtvec = list(bw)
        bw_bad_mtvec[20] = 0xDEAD0000
        r = rb.analyze_mailbox_words("baseline", bw_bad_mtvec, base_labels)
        self.assertFalse(r["passed"])
        self.assertFalse(r["checks"]["mtvec_restored_ok"])

        # Incomplete alert mask in defense
        dw = make_defense_words(0x00080000, def_labels)
        dw_bad_mask = list(dw)
        dw_bad_mask[15] = 0x0000000F
        r = rb.analyze_mailbox_words("defense", dw_bad_mask, def_labels)
        self.assertFalse(r["passed"])
        self.assertFalse(r["checks"]["structured_alert_mask_complete_ok"])

        # Zero cycle delta in defense
        dw_zero_cyc = list(dw)
        dw_zero_cyc[18] = dw_zero_cyc[17]
        dw_zero_cyc[19] = 0
        r = rb.analyze_mailbox_words("defense", dw_zero_cyc, def_labels)
        self.assertFalse(r["passed"])
        self.assertFalse(r["checks"]["stageB1_cycle_counter_ok"])

        # Corrupted policy_recovered
        dw_bad_pol = list(dw)
        dw_bad_pol[23] = 3
        r = rb.analyze_mailbox_words("defense", dw_bad_pol, def_labels)
        self.assertFalse(r["passed"])
        self.assertFalse(r["checks"]["stageB2_parity_detect_and_recover_ok"])

    def test_03_static_ironclad_rules_and_negative_injections(self) -> None:
        for key in rb.ALL_TARGETS:
            stem = rb.IMAGE_SPECS[key]["stem"]
            disasm = (self.build_dir / f"{stem}.disasm.log").read_text(encoding="utf-8")
            raw_bin = (self.build_dir / f"{stem}.bin").read_bytes()
            parsed = rb.parse_disassembly(key, disasm, raw_bin)
            self.assertEqual(parsed["forbidden_subword_count"], 0)
            self.assertEqual(parsed["tp_usage_count"], 0)
            self.assertEqual(parsed["forbidden_non_ra_jr"], 0)
            self.assertEqual(parsed["mcycle_usage_count"], 0)
            self.assertTrue(parsed["start_clears_complete_slot"])
            self.assertTrue(parsed["tail_16b_park_guard"]["zero_bytes_after_park_plus_8"])

        # Negative tests against `defense` disassembly/binary
        def_disasm = (self.build_dir / "static_oob_sw_defense.disasm.log").read_text(encoding="utf-8")
        def_bin = (self.build_dir / "static_oob_sw_defense.bin").read_bytes()

        # 1) Inject sub-word `sb` (Ironclad #3)
        with self.assertRaisesRegex(RuntimeError, "Ironclad #3"):
            rb.parse_disassembly("defense", def_disasm.replace("sw\tt0,0(s0)", "sb\tt0,0(s0)", 1), def_bin)

        # 2) Inject `tp` reference (Ironclad #8)
        with self.assertRaisesRegex(RuntimeError, "Ironclad #8.*tp"):
            rb.parse_disassembly("defense", def_disasm.replace("addi\ts3,s0,256", "addi\ttp,s0,256", 1), def_bin)

        # 3) Inject non-ra `jalr` (Ironclad #8)
        with self.assertRaisesRegex(RuntimeError, "Ironclad #8.*non-standard"):
            rb.parse_disassembly("defense", def_disasm.replace("00008067          \tjalr\tzero,0(ra)", "00098067          \tjalr\tzero,0(s3)", 1), def_bin)

        # 4) Inject `mcycle` CSR 0xB00 (Ironclad #2)
        with self.assertRaisesRegex(RuntimeError, "Ironclad #2.*mcycle"):
            rb.parse_disassembly("defense", def_disasm.replace("c0002d73          \tcsrrs\ts10,cycle,zero", "b0002d73          \tcsrrs\ts10,mcycle,zero", 1), def_bin)

        # 5) Remove `_start` complete-slot clear (Ironclad #8)
        with self.assertRaisesRegex(RuntimeError, "does not clear complete slot"):
            rb.parse_disassembly("defense", def_disasm.replace("sw\tzero,96(s0)", "addi\tzero,zero,0", 1), def_bin)

        # 6) Corrupt tail 16 B (`0x0000006F` pad tampered) (Ironclad #8)
        bad_tail = bytearray(def_bin)
        bad_tail[-4:] = struct.pack("<I", 0xFFFFFFFF)
        with self.assertRaisesRegex(RuntimeError, "Ironclad #8.*last 16 B"):
            rb.parse_disassembly("defense", def_disasm, bytes(bad_tail))

        # 7) Corrupt first instruction (Ironclad #4)
        bad_head = bytearray(def_bin)
        bad_head[:4] = b"\x13\x00\x00\x00"
        with self.assertRaisesRegex(RuntimeError, "Ironclad #4"):
            rb.parse_disassembly("defense", def_disasm, bytes(bad_head))

    def test_04_ro_code_write_hard_blocked_and_default_refuse_unauthorized(self) -> None:
        # Confirm ZERO candidate file generated for ro_code_write_rtl_only
        candidates = sorted(p.name for p in self.build_dir.glob("candidate_*.bin"))
        self.assertEqual(
            candidates,
            ["candidate_static_oob_baseline_unprot.bin", "candidate_static_oob_sw_defense.bin"],
        )

        # Hard block ro_code_write_rtl_only at verified_build() and CLI
        with self.assertRaisesRegex(RuntimeError, "REFUSED.*ro_code_write_rtl_only"):
            rb.verified_build("ro_code_write_rtl_only", self.build_dir)
        with self.assertRaisesRegex(RuntimeError, "REFUSED.*ro_code_write_rtl_only"):
            rb.main(["preflight", "ro_code_write_rtl_only", str(self.build_dir), "--authorize-gate2"])

        # Default refuse unauthorized board ops (without --authorize-gate2), with zero hardware calls
        with patch.object(rb, "_load_board_scaffold") as mock_scaffold:
            with self.assertRaisesRegex(RuntimeError, "REFUSED.*--authorize-gate2"):
                rb.main(["preflight", "baseline", str(self.build_dir)])
            with self.assertRaisesRegex(RuntimeError, "REFUSED.*--authorize-gate2"):
                rb.main(["program", "defense", str(self.build_dir), "dummy_run"])
            mock_scaffold.assert_not_called()

        # Reject build directory outside builds/
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "reviewed build"):
                rb.verified_build("baseline", Path(tmp))

    def test_05_stubbed_cold_capture_no_resume_and_merge(self) -> None:
        page_b, labels_b, _ = rb.verified_build("baseline", self.build_dir)
        page_d, labels_d, _ = rb.verified_build("defense", self.build_dir)
        captured_scripts = []

        class FakeBoard:
            def __init__(self, mb_bytes: bytes, page_bytes: bytes):
                self._mb = mb_bytes
                self._page = page_bytes

            def run_ocd(self, where: Path, script: str):
                captured_scripts.append(script)
                where.mkdir(parents=True, exist_ok=True)
                (where / "mailbox_a.bin").write_bytes(self._mb)
                (where / "mailbox_b.bin").write_bytes(self._mb)
                (where / "startup_page.bin").write_bytes(self._page)

        class FakeCold:
            def __init__(self, board):
                self.board = board

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            run_b = tmp_path / "run_baseline"
            run_d = tmp_path / "run_defense"
            run_b.mkdir()
            run_d.mkdir()

            # Missing restore_pending.json must fail
            cold_b = FakeCold(FakeBoard(struct.pack("<22I", *make_baseline_words(0x00080000, labels_b)), page_b))
            with patch.object(rb, "require_probe_idle", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "unrestored"):
                    rb.sample_cold_boot(cold_b, lambda: False, "baseline", run_b, page_b, labels_b)

            for rdir in (run_b, run_d):
                (rdir / "program_verified.json").write_text("{}", encoding="utf-8")
                (rdir / "restore_pending.json").write_text("{}", encoding="utf-8")

            cold_d = FakeCold(FakeBoard(struct.pack("<25I", *make_defense_words(0x00080000, labels_d)), page_d))
            with patch.object(rb, "require_probe_idle", return_value=None):
                res_b = rb.sample_cold_boot(cold_b, lambda: False, "baseline", run_b, page_b, labels_b)
                res_d = rb.sample_cold_boot(cold_d, lambda: False, "defense", run_d, page_d, labels_d)
                # Duplicate capture attempt must be blocked
                with self.assertRaisesRegex(RuntimeError, "already attempted"):
                    rb.sample_cold_boot(cold_b, lambda: False, "baseline", run_b, page_b, labels_b)

            self.assertTrue(res_b["passed"])
            self.assertTrue(res_d["passed"])
            self.assertEqual(res_b["runtime_entry"], "0x00080000")
            self.assertEqual(res_d["runtime_entry"], "0x00080000")
            for scr in captured_scripts:
                self.assertNotIn("resume", scr.lower())
                self.assertIn("mailbox_a.bin", scr)
                self.assertIn("mailbox_b.bin", scr)

            out_json = tmp_path / "merged.json"
            ro_json = self.build_dir / "sim_ro_code_write_rtl_only_repo_fanglongrui_analysis.json"
            merged = rb.merge_runs(run_b, run_d, out_json, ro_rtl_json=ro_json)
            self.assertTrue(merged["both_silicon_images_passed"])
            self.assertEqual(merged["evidence_layer"], "cy63300_silicon_cold_boot")
            self.assertEqual(merged["item2_required_metrics"]["software_basic_protection"]["exception_report_completeness"], 1.0)

    def test_06_require_probe_idle_mutex(self) -> None:
        # Mock idle process list -> passes
        fake_idle = subprocess.CompletedProcess(args=["powershell"], returncode=0, stdout="[]", stderr="")
        with patch.object(rb.subprocess, "run", return_value=fake_idle):
            rb.require_probe_idle()

        # Mock active openocd.exe -> raises RuntimeError
        fake_busy = subprocess.CompletedProcess(
            args=["powershell"],
            returncode=0,
            stdout='[{"ProcessId": 1234, "Name": "openocd.exe"}]',
            stderr="",
        )
        with patch.object(rb.subprocess, "run", return_value=fake_busy):
            with self.assertRaisesRegex(RuntimeError, "Active debug process"):
                rb.require_probe_idle()


if __name__ == "__main__":
    unittest.main(verbosity=2)
