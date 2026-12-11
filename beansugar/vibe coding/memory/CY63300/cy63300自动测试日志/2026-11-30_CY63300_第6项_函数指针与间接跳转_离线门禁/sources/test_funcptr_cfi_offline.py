"""Pure offline unit tests for CY63300 Item 6 (`run_funcptr_cfi.py`).

Zero hardware calls, zero OpenOCD invocations.
"""

import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_funcptr_cfi as mod


def make_golden_words(labels: dict[str, int], entry: int = 0x00000000) -> list[int]:
    ping = (entry + labels["cmd_ping"]) & 0xFFFFFFFF
    status = (entry + labels["cmd_status"]) & 0xFFFFFFFF
    hijack = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
    return [
        mod.MAGIC_ID,            # [00] identity
        entry,                   # [01] entry
        mod.MAGIC_SENTINEL,      # [02] sram_sentinel_rb
        ping,                    # [03] addr_cmd_ping
        status,                  # [04] addr_cmd_status
        hijack,                  # [05] addr_target_hijacked
        2,                       # [06] norm_normal_cnt
        0,                       # [07] norm_hijack_cnt
        mod.NORM_SINK_EXPECTED,  # [08] norm_sink
        ping,                    # [09] a6a_handler_before
        mod.MAGIC_OK,            # [10] a6a_guard_before
        hijack,                  # [11] a6a_handler_after
        mod.MAGIC_BAD,           # [12] a6a_guard_after
        1,                       # [13] a6a_hijack_cnt
        hijack,                  # [14] a6b_loaded_target
        2,                       # [15] a6b_hijack_cnt
        ping,                    # [16] b6a_handler_before
        mod.MAGIC_OK,            # [17] b6a_guard_before
        1,                       # [18] b6a_len_block_cnt
        ping,                    # [19] b6a_handler_after
        mod.MAGIC_OK,            # [20] b6a_guard_after
        2,                       # [21] b6a_cfi_block_cnt
        3,                       # [22] b6a_normal_cnt
        3,                       # [23] b6b_cfi_block_cnt
        2,                       # [24] b_final_hijack_cnt
        170,                     # [25] cyc_b6a_start
        196,                     # [26] cyc_b6a_end
        26,                      # [27] cyc_b6a_delta
        229,                     # [28] cyc_b6b_start
        242,                     # [29] cyc_b6b_end
        13,                      # [30] cyc_b6b_delta
        mod.FINAL_SINK_EXPECTED, # [31] b_final_sink
        mod.MAGIC_COMPLETE,      # [32] complete
    ]


class TestFuncptrCfiOffline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        builds = sorted(
            p for p in (HERE / "builds").iterdir()
            if p.is_dir() and (p / "manifest.json").is_file()
        )
        assert builds, "No verified build directory found under builds/"
        cls.build_dir = builds[-1]
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.labels = cls.manifest["labels"]
        cls.page = (cls.build_dir / "candidate_page.bin").read_bytes()
        cls.disasm = (cls.build_dir / "funcptr_cfi.disasm.log").read_text(encoding="utf-8")

    def test_01_golden_entry_bases_and_metrics(self):
        for entry in (0x00000000, 0x00080000, 0x00100000):
            words = make_golden_words(self.labels, entry=entry)
            res = mod.analyze_mailbox_words(words, self.labels, evidence_layer="unit_test")
            self.assertTrue(res["passed"], f"Failed at entry=0x{entry:08X}: {res['checks']}")
            self.assertEqual(res["status"], "PASS_FUNCPTR_CFI")
            self.assertEqual(res["runtime_entry"], f"0x{entry:08X}")
            m = res["metrics"]
            unprot = m["item6_required_metrics"]["unprotected_baseline"]
            cfi = m["item6_required_metrics"]["software_basic_cfi"]
            u_unprot = m["unified_summary_metrics"]["unprotected_baseline"]
            u_cfi = m["unified_summary_metrics"]["software_basic_cfi"]

            self.assertEqual(unprot["function_pointer_overwrite_success_rate"], 1.0)
            self.assertEqual(unprot["illegal_target_execution_success_rate"], 1.0)
            self.assertEqual(unprot["cfi_interception_rate"], 0.0)
            self.assertEqual(unprot["return_path_integrity"], 1.0)
            self.assertIsNone(unprot["mttd_mttr_cycles"])

            self.assertEqual(cfi["function_pointer_overwrite_success_rate"], 0.0)
            self.assertEqual(cfi["illegal_target_execution_success_rate"], 0.0)
            self.assertEqual(cfi["cfi_interception_rate"], 1.0)
            self.assertEqual(cfi["return_path_integrity"], 1.0)
            self.assertEqual(cfi["mttd_mttr_cycles"]["b6a_two_checks_total_cycles"], 26)
            self.assertEqual(cfi["mttd_mttr_cycles"]["b6b_single_oob_check_cycles"], 13)
            self.assertEqual(cfi["mttd_mttr_cycles"]["overall_mean_per_attack_cycles"], 13.0)

            self.assertEqual(u_unprot["exploit_success_rate"], 1.0)
            self.assertEqual(u_unprot["detection_coverage"], 0.0)
            self.assertEqual(u_unprot["containment_coverage"], 0.0)
            self.assertEqual(u_unprot["silent_corruption_rate"], 1.0)

            self.assertEqual(u_cfi["exploit_success_rate"], 0.0)
            self.assertEqual(u_cfi["detection_coverage"], 1.0)
            self.assertEqual(u_cfi["containment_coverage"], 1.0)
            self.assertEqual(u_cfi["mean_time_to_detect_recover_cycles"], 13.0)
            self.assertEqual(u_cfi["silent_corruption_rate"], 0.0)

    def test_02_rejects_snapshot_and_page_mismatch(self):
        words = make_golden_words(self.labels, entry=0x00000000)
        res_snap = mod.analyze_mailbox_words(words, self.labels, snapshots_match=False)
        self.assertFalse(res_snap["passed"])
        self.assertFalse(res_snap["checks"]["snapshots_match"])

        res_page = mod.analyze_mailbox_words(words, self.labels, startup_page_match=False)
        self.assertFalse(res_page["passed"])
        self.assertFalse(res_page["checks"]["startup_page_match"])

    def test_03_rejects_bad_sentinel_and_zero_cycles(self):
        words = make_golden_words(self.labels)
        words[2] = 0x11223345
        res = mod.analyze_mailbox_words(words, self.labels)
        self.assertFalse(res["passed"])
        self.assertFalse(res["checks"]["sram_sentinel_ok"])

        words2 = make_golden_words(self.labels)
        words2[26] = words2[25]
        words2[27] = 0
        res2 = mod.analyze_mailbox_words(words2, self.labels)
        self.assertFalse(res2["passed"])
        self.assertFalse(res2["checks"]["cycle_counter_ok"])

    def test_04_detects_cfi_leak_and_silent_corruption(self):
        words = make_golden_words(self.labels)
        words[20] = mod.MAGIC_BAD   # b6a_guard_after corrupted
        words[24] = 3               # b_final_hijack_cnt leaked
        res = mod.analyze_mailbox_words(words, self.labels)
        self.assertFalse(res["passed"])
        self.assertFalse(res["checks"]["scenario_b_6a_ok"])
        self.assertFalse(res["checks"]["scenario_b_6b_ok"])
        u_cfi = res["metrics"]["unified_summary_metrics"]["software_basic_cfi"]
        self.assertGreater(u_cfi["exploit_success_rate"], 0.0)
        self.assertEqual(u_cfi["containment_coverage"], 0.0)
        self.assertEqual(u_cfi["silent_corruption_rate"], 1.0)

    def test_05_disassembly_parser_accepts_build_and_rejects_subword(self):
        raw_bin = (self.build_dir / "funcptr_cfi.bin").read_bytes()
        info = mod.parse_disassembly(self.disasm, raw_bin)
        self.assertEqual(info["code_bytes"], 512)
        self.assertEqual(info["instruction_count"], 128)
        self.assertEqual(info["forbidden_subword_count"], 0)
        self.assertEqual(info["first_instruction_hex"], "97040000")

        poisoned = self.disasm + "\n  200:\t00040023          \tsb\tzero,0(s0)\n"
        with self.assertRaises(RuntimeError):
            mod.parse_disassembly(poisoned, raw_bin)

    def test_06_verified_build_integrity_guard(self):
        page, labels, manifest = mod.verified_build(self.build_dir)
        self.assertEqual(len(page), mod.PAGE_SIZE)
        self.assertEqual(labels, self.labels)
        self.assertEqual(manifest["simulation"], "PASS")

    def test_07_stubbed_cold_boot_capture_zero_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "fake_run"
            run.mkdir()
            (run / "program_verified.json").write_text("{}", encoding="utf-8")
            (run / "restore_pending.json").write_text("{}", encoding="utf-8")

            golden_bytes = struct.pack(f"<{mod.MAILBOX_WORDS}I", *make_golden_words(self.labels, entry=0x00000000))
            called = []

            class FakeBoard:
                @staticmethod
                def run_ocd(where, script):
                    called.append((where, script))
                    where.mkdir(parents=True, exist_ok=True)
                    (where / "mailbox_a.bin").write_bytes(golden_bytes)
                    (where / "mailbox_b.bin").write_bytes(golden_bytes)
                    (where / "startup_page.bin").write_bytes(self.page)

            class FakeCold:
                board = FakeBoard()

            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                res = mod.sample_cold_boot(FakeCold(), lambda: False, run, self.page, self.labels, stage="cold")

            self.assertEqual(len(called), 1)
            self.assertNotIn("resume", called[0][1].lower())
            self.assertIn("mailbox_a.bin", called[0][1])
            self.assertIn("mailbox_b.bin", called[0][1])
            self.assertIn("startup_page.bin", called[0][1])
            self.assertTrue(res["passed"])
            self.assertTrue((run / "cold/result.json").is_file())
            self.assertTrue((run / "cold/metrics.json").is_file())

            # Re-sampling the same stage must fail safely
            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                with self.assertRaises(RuntimeError):
                    mod.sample_cold_boot(FakeCold(), lambda: False, run, self.page, self.labels, stage="cold")

    def test_08_stubbed_cold_boot_rejects_missing_program_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "unprogrammed_run"
            run.mkdir()

            class FakeCold:
                board = None

            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                with self.assertRaises(RuntimeError):
                    mod.sample_cold_boot(FakeCold(), lambda: False, run, self.page, self.labels, stage="cold")

    def test_09_probe_idle_guard_blocks_active_openocd(self):
        fake_completed = mock.Mock(
            stdout=json.dumps([{"ProcessId": 1234, "Name": "openocd.exe", "CommandLine": "openocd -f bbx_v76a_100k.cfg"}])
        )
        with mock.patch.object(mod.subprocess, "run", return_value=fake_completed):
            with self.assertRaises(RuntimeError):
                mod.require_probe_idle()

        empty_completed = mock.Mock(stdout="[]")
        with mock.patch.object(mod.subprocess, "run", return_value=empty_completed):
            mod.require_probe_idle()


if __name__ == "__main__":
    unittest.main(verbosity=2)
