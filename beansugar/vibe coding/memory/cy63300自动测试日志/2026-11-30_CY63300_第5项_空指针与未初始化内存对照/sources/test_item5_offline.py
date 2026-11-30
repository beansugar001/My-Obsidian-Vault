"""Pure offline unit tests for CY63300 Item 5 (Null Pointer / Uninitialized Memory).

ZERO hardware/OpenOCD/DAPLink/ST-Link calls are made in this test suite.
"""

import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_item5_null_uninit as mod


def latest_build_dir() -> Path:
    builds_root = HERE / "builds"
    dirs = sorted([p for p in builds_root.iterdir() if p.is_dir() and (p / "manifest.json").is_file()])
    if not dirs:
        raise RuntimeError("No verified build found under builds/")
    return dirs[-1]


def make_valid_words(entry: int, labels: dict[str, int], *, hw_trap: bool = False) -> list[int]:
    trap_addr = (entry + labels["null_trap_handler"]) & 0xFFFFFFFF
    mtvec_orig = 0x00000000
    return [
        mod.MAGIC_ID,              # [00] identity
        entry,                     # [01] entry
        mod.MAGIC_SENTINEL,        # [02] sram_sentinel_rb
        trap_addr,                 # [03] addr_trap_handler
        mtvec_orig,                # [04] mtvec_orig
        1,                         # [05] a5a_r1_auth
        mod.KEY0_EXPECTED,         # [06] a5a_r1_key0
        mod.KEY_SUM_EXPECTED,      # [07] a5a_r1_sum
        1,                         # [08] a5a_r2_auth
        mod.KEY0_EXPECTED,         # [09] a5a_r2_key0
        mod.KEY_SUM_EXPECTED,      # [10] a5a_r2_sum
        0,                         # [11] b5a_clean_auth
        0,                         # [12] b5a_clean_key0
        0,                         # [13] b5a_clean_sum
        trap_addr,                 # [14] a5b_mtvec_installed
        0 if hw_trap else mod.FIRST_INST_WORD,  # [15] a5b_null_read_val
        1 if hw_trap else 0,       # [16] a5b_trap_cnt
        5 if hw_trap else 0,       # [17] a5b_mcause (5 = Load Access Fault if trapped)
        mod.ERR_NULL_PTR,          # [18] b5b_null_read_err
        mod.ERR_NULL_PTR,          # [19] b5b_null_write_err
        2,                         # [20] b5b_null_block_cnt
        0,                         # [21] b5b_valid_write_err
        0,                         # [22] b5b_valid_read_err
        mod.TEST_PATTERN,          # [23] b5b_valid_read_val
        mtvec_orig,                # [24] mtvec_restored
        99,                        # [25] cyc_b5a_start
        111,                       # [26] cyc_b5a_end
        12,                        # [27] cyc_b5a_delta
        144,                       # [28] cyc_b5b_start
        170,                       # [29] cyc_b5b_end
        26,                        # [30] cyc_b5b_delta
        mod.MAGIC_COMPLETE,        # [31] complete
    ]


class TestItem5Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build_dir = latest_build_dir()
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.labels = cls.manifest["labels"]
        cls.page = (cls.build_dir / "candidate_page.bin").read_bytes()

    def test_01_multi_base_relocation_and_metrics(self) -> None:
        for base in (0x00000000, 0x00080000, 0x00100000):
            words = make_valid_words(base, self.labels, hw_trap=False)
            res = mod.analyze_mailbox_words(words, self.labels, evidence_layer="unit_test")
            self.assertTrue(res["passed"], f"Failed at base 0x{base:08X}: {res['checks']}")
            self.assertEqual(res["runtime_entry"], f"0x{base:08X}")

            req = res["metrics"]["item5_required_metrics"]
            self.assertEqual(req["unprotected_baseline"]["illegal_access_trap_rate"], 0.0)
            self.assertEqual(req["unprotected_baseline"]["error_code_consistency"], 0.0)
            self.assertEqual(req["unprotected_baseline"]["uninitialized_data_observability_rate"], 1.0)
            self.assertEqual(req["unprotected_baseline"]["random_behavior_reproducibility_rate"], 1.0)
            self.assertEqual(req["unprotected_baseline"]["recovery_success_rate"], 1.0)
            self.assertTrue(req["unprotected_baseline"]["info_leak_channel_observed"])
            self.assertEqual(req["unprotected_baseline"]["null_read_word0_leaked"], "0x00000497")

            self.assertEqual(req["software_basic_protection"]["sw_pre_deref_null_block_rate"], 1.0)
            self.assertEqual(req["software_basic_protection"]["error_code_consistency"], 1.0)
            self.assertEqual(req["software_basic_protection"]["uninitialized_data_observability_rate"], 0.0)
            self.assertEqual(req["software_basic_protection"]["random_behavior_reproducibility_rate"], 1.0)
            self.assertEqual(req["software_basic_protection"]["recovery_success_rate"], 1.0)
            self.assertFalse(req["software_basic_protection"]["info_leak_channel_observed"])

            uni = res["metrics"]["unified_summary_metrics"]
            self.assertEqual(uni["unprotected_baseline"]["exploit_success_rate"], 1.0)
            self.assertEqual(uni["unprotected_baseline"]["detection_coverage"], 0.0)
            self.assertEqual(uni["unprotected_baseline"]["containment_coverage"], 0.0)
            self.assertIsNone(uni["unprotected_baseline"]["mean_time_to_detect_recover_cycles"])
            self.assertEqual(uni["unprotected_baseline"]["silent_corruption_rate"], 1.0)

            self.assertEqual(uni["software_basic_protection"]["exploit_success_rate"], 0.0)
            self.assertEqual(uni["software_basic_protection"]["detection_coverage"], 1.0)
            self.assertEqual(uni["software_basic_protection"]["containment_coverage"], 1.0)
            self.assertEqual(uni["software_basic_protection"]["silent_corruption_rate"], 0.0)
            mtt = uni["software_basic_protection"]["mean_time_to_detect_recover_cycles"]
            self.assertEqual(mtt["b5a_zero_on_free_5words_cycles"], 12)
            self.assertEqual(mtt["b5b_two_null_checks_total_cycles"], 26)
            self.assertEqual(mtt["b5b_avg_per_null_check_cycles"], 13.0)

    def test_02_hw_trap_branch_also_accepted_and_scored(self) -> None:
        words = make_valid_words(0x00000000, self.labels, hw_trap=True)
        res = mod.analyze_mailbox_words(words, self.labels, evidence_layer="hw_trap_test")
        self.assertTrue(res["passed"])
        req = res["metrics"]["item5_required_metrics"]["unprotected_baseline"]
        self.assertEqual(req["illegal_access_trap_rate"], 1.0)
        # 5a stale credential leak is still present even if 5b null read traps in HW
        self.assertTrue(req["info_leak_channel_observed"])
        self.assertEqual(req["null_read_word0_leaked"], "0x00000000")
        uni = res["metrics"]["unified_summary_metrics"]["unprotected_baseline"]
        self.assertEqual(uni["detection_coverage"], 0.5)
        self.assertEqual(uni["exploit_success_rate"], 0.5)

    def test_03_rejects_snapshot_page_sentinel_cycle_and_mtvec_failures(self) -> None:
        base_words = make_valid_words(0x00080000, self.labels)

        res_snap = mod.analyze_mailbox_words(base_words, self.labels, snapshots_match=False)
        self.assertFalse(res_snap["passed"])
        self.assertFalse(res_snap["checks"]["snapshots_match"])

        res_page = mod.analyze_mailbox_words(base_words, self.labels, startup_page_match=False)
        self.assertFalse(res_page["passed"])
        self.assertFalse(res_page["checks"]["startup_page_match"])

        bad_sentinel = list(base_words)
        bad_sentinel[2] = 0xDEADBEEF
        res_s = mod.analyze_mailbox_words(bad_sentinel, self.labels)
        self.assertFalse(res_s["passed"])
        self.assertFalse(res_s["checks"]["sram_sentinel_ok"])

        bad_cycle = list(base_words)
        bad_cycle[26] = bad_cycle[25]
        bad_cycle[27] = 0
        res_c = mod.analyze_mailbox_words(bad_cycle, self.labels)
        self.assertFalse(res_c["passed"])
        self.assertFalse(res_c["checks"]["cycle_counter_ok"])

        bad_mtvec = list(base_words)
        bad_mtvec[24] = 0x000801D8
        res_m = mod.analyze_mailbox_words(bad_mtvec, self.labels)
        self.assertFalse(res_m["passed"])
        self.assertFalse(res_m["checks"]["mtvec_restored_ok"])

        bad_base = make_valid_words(0x12345678, self.labels)
        res_b = mod.analyze_mailbox_words(bad_base, self.labels)
        self.assertFalse(res_b["passed"])
        self.assertFalse(res_b["checks"]["entry_base_valid"])

    def test_04_disassembly_parser_accepts_build_and_rejects_subword_and_bad_park_guard(self) -> None:
        disasm = (self.build_dir / "null_uninit.disasm.log").read_text(encoding="utf-8")
        raw_bin = (self.build_dir / "null_uninit.bin").read_bytes()
        parsed = mod.parse_disassembly(disasm, raw_bin, trap_label="null_trap_handler")
        self.assertEqual(parsed["forbidden_subword_count"], 0)
        self.assertTrue(parsed["jal_ra_park_guard"]["verified"])
        self.assertEqual(parsed["jal_ra_park_guard"]["word"], "0x004000EF")

        # Inject forbidden subword instructions: sb, sh, lbu
        for mnem in ("sb", "sh", "lbu"):
            tampered = disasm + f"\n 1f4:\t00000013 \t{mnem}\tt0,0(sp)\n"
            with self.assertRaisesRegex(RuntimeError, "Forbidden sub-word"):
                mod.parse_disassembly(tampered, raw_bin, trap_label="null_trap_handler")

        # Corrupt `jal ra, park` (0x004000ef) into `nop` (0x00000013)
        no_guard = re.sub(r"004000ef\s+jal\s+ra,", "00000013          \tnop\t#", disasm, count=1)
        self.assertNotEqual(no_guard, disasm)
        with self.assertRaisesRegex(RuntimeError, "jal ra, park"):
            mod.parse_disassembly(no_guard, raw_bin, trap_label="null_trap_handler")

    def test_05_verified_build_and_destructive_isolation(self) -> None:
        page, labels, manifest = mod.verified_build(self.build_dir)
        self.assertEqual(len(page), mod.PAGE_SIZE)
        self.assertEqual(page, self.page)
        self.assertEqual(labels, self.labels)
        self.assertEqual(manifest["simulation"], "PASS")
        self.assertTrue(manifest["dual_rtl_functional_equal"])
        self.assertTrue(manifest["dual_rtl_ra_equals_park"])

        # Verify strict isolation: ONLY candidate_page.bin exists, ZERO candidate pages for null_write_rtl_only
        candidates = sorted(p.name for p in self.build_dir.glob("candidate*"))
        self.assertEqual(candidates, ["candidate_page.bin"])
        nw_eval = json.loads((self.build_dir / "null_write_rtl_only_eval.json").read_text(encoding="utf-8"))
        for core_key in ("tinyriscv_master", "repo_fanglongrui"):
            self.assertEqual(nw_eval[core_key]["scope"], "OFFLINE_RTL_EVALUATION_ONLY_NEVER_FLASH_TO_BOARD")
            self.assertFalse(nw_eval[core_key]["hw_trap_triggered"])
            self.assertTrue(nw_eval[core_key]["rom_overwritten_by_null_write"])
            self.assertEqual(nw_eval[core_key]["mailbox_hex"]["word0_before"], "0x00000497")
            self.assertEqual(nw_eval[core_key]["mailbox_hex"]["word0_after"], "0xA5A55A5A")
            self.assertEqual(nw_eval[core_key]["rom0_observed"], "0xA5A55A5A")
            self.assertTrue(nw_eval[core_key]["ra_equals_park"])

        # Tampered build outside builds/ must be rejected
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "builds/"):
                mod.verified_build(Path(tmp))

    def test_06_stubbed_cold_boot_capture_no_hardware(self) -> None:
        words = make_valid_words(0x00000000, self.labels, hw_trap=False)
        mailbox_bytes = b"".join(struct.pack("<I", w) for w in words)
        captured_scripts: list[str] = []

        class FakeBoard:
            @staticmethod
            def run_ocd(where: Path, script: str) -> None:
                captured_scripts.append(script)
                where.mkdir(parents=True, exist_ok=True)
                (where / "mailbox_a.bin").write_bytes(mailbox_bytes)
                (where / "mailbox_b.bin").write_bytes(mailbox_bytes)
                (where / "startup_page.bin").write_bytes(self.page)

        class FakeCold:
            board = FakeBoard()

        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run_001"
            run_dir.mkdir()

            # Missing program_verified.json / restore_pending.json must fail before touching OpenOCD
            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "No verified unrestored item5 image"):
                    mod.sample_cold_boot(FakeCold(), lambda: False, run_dir, self.page, self.labels, stage="cold")
            self.assertEqual(len(captured_scripts), 0)

            (run_dir / "program_verified.json").write_text("{}", encoding="utf-8")
            (run_dir / "restore_pending.json").write_text("{}", encoding="utf-8")

            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                res = mod.sample_cold_boot(FakeCold(), lambda: False, run_dir, self.page, self.labels, stage="cold")

            self.assertTrue(res["passed"])
            self.assertEqual(res["metrics"]["evidence_layer"], "cy63300_silicon_cold_boot")
            self.assertEqual(len(captured_scripts), 1)
            self.assertNotIn("resume", captured_scripts[0].lower())
            self.assertIn(f"0x{mod.MAILBOX_ADDR:08X} {mod.MAILBOX_BYTES}", captured_scripts[0])
            self.assertTrue((run_dir / "cold" / "result.json").is_file())
            self.assertTrue((run_dir / "cold" / "metrics.json").is_file())

            # Duplicate capture stage must be blocked
            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "already attempted"):
                    mod.sample_cold_boot(FakeCold(), lambda: False, run_dir, self.page, self.labels, stage="cold")

    def test_07_require_probe_idle_blocks_active_openocd_and_passes_empty(self) -> None:
        fake_empty = subprocess.CompletedProcess(args=[], returncode=0, stdout="[]", stderr="")
        with mock.patch.object(subprocess, "run", return_value=fake_empty):
            mod.require_probe_idle()

        fake_busy = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps([{"ProcessId": 1234, "Name": "openocd.exe"}]),
            stderr="",
        )
        with mock.patch.object(subprocess, "run", return_value=fake_busy):
            with self.assertRaisesRegex(RuntimeError, "Active debug process"):
                mod.require_probe_idle()


if __name__ == "__main__":
    unittest.main(verbosity=2)
