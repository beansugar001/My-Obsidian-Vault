"""Pure offline unit tests for CY63300 Item 7 (`run_item7_boot_tamper.py`).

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
import run_item7_boot_tamper as mod


def make_golden_img1(labels: dict[str, int], entry: int = 0x00000000) -> list[int]:
    boot = (entry + labels["boot_entry_normal"]) & 0xFFFFFFFF
    vec = (entry + labels["exception_vector_normal"]) & 0xFFFFFFFF
    hijack = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
    norm_ck = (mod.BOOT_MAGIC ^ mod.BOOT_SIZE ^ boot ^ mod.BOOT_FLAGS) & 0xFFFFFFFF
    forged_ck = (mod.BOOT_MAGIC ^ mod.BOOT_SIZE ^ hijack ^ mod.BOOT_FLAGS) & 0xFFFFFFFF
    return [
        mod.IMG1_MAGIC_ID,   # [00] identity
        entry,               # [01] entry
        mod.MAGIC_SENTINEL,  # [02] sram_sentinel_rb
        boot,                # [03] addr_boot_entry_normal
        vec,                 # [04] addr_exc_vector_normal
        hijack,              # [05] addr_target_hijacked
        norm_ck,             # [06] norm_checksum
        2,                   # [07] norm_normal_cnt
        0,                   # [08] norm_hijack_cnt
        mod.IMG1_NORM_SINK,  # [09] norm_sink
        boot,                # [10] a7a_entry_before
        norm_ck,             # [11] a7a_checksum_before
        hijack,              # [12] a7a_entry_after
        0,                   # [13] a7a_checksum_after
        1,                   # [14] a7a_hijack_cnt
        vec,                 # [15] a7b_vec0_before
        hijack,              # [16] a7b_vec0_after
        2,                   # [17] a7b_hijack_cnt
        1,                   # [18] b7a_bad_cksum_block_cnt
        forged_ck,           # [19] b7a_forged_cksum
        2,                   # [20] b7a_total_block_cnt
        3,                   # [21] b7a_legal_normal_cnt
        3,                   # [22] b7b_total_block_cnt
        2,                   # [23] b_final_hijack_cnt
        mod.IMG1_FINAL_SINK, # [24] b_final_sink
        122,                 # [25] cyc_b7a_start
        168,                 # [26] cyc_b7a_end
        46,                  # [27] cyc_b7a_delta
        219,                 # [28] cyc_b7b_start
        231,                 # [29] cyc_b7b_end
        12,                  # [30] cyc_b7b_delta
        mod.IMG1_MAGIC_DONE, # [31] complete
    ]


def make_golden_img2(labels: dict[str, int], entry: int = 0x00000000, mtvec_orig: int = 0x00000000) -> list[int]:
    norm_t = (entry + labels["normal_trap_handler"]) & 0xFFFFFFFF
    tamp_t = (entry + labels["tamper_trap_handler"]) & 0xFFFFFFFF
    ec_a = (entry + labels["ecall_site_a"]) & 0xFFFFFFFF
    ec_b = (entry + labels["ecall_site_b"]) & 0xFFFFFFFF
    return [
        mod.IMG2_MAGIC_ID,   # [00] identity
        entry,               # [01] entry
        mod.MAGIC_SENTINEL,  # [02] sram_sentinel_rb
        norm_t,              # [03] addr_normal_trap
        tamp_t,              # [04] addr_tamper_trap
        ec_a,                # [05] addr_ecall_a
        ec_b,                # [06] addr_ecall_b
        mtvec_orig,          # [07] mtvec_orig
        tamp_t,              # [08] a7c_mtvec_after_write
        mod.MCAUSE_ECALL_M,  # [09] a7c_mcause
        ec_a,                # [10] a7c_mepc
        1,                   # [11] a7c_mtvec_hijack_cnt
        mtvec_orig,          # [12] a7c_mtvec_restored
        norm_t,              # [13] b7c_mtvec_before
        norm_t,              # [14] b7c_mtvec_after_attack
        1,                   # [15] b7c_block_cnt
        mod.MCAUSE_ECALL_M,  # [16] b7c_mcause
        ec_b,                # [17] b7c_mepc
        1,                   # [18] b7c_normal_ecall_cnt
        1,                   # [19] b7c_hijack_cnt_final
        mtvec_orig,          # [20] b7c_mtvec_restored
        83,                  # [21] cyc_b7c_start
        94,                  # [22] cyc_b7c_end
        11,                  # [23] cyc_b7c_delta
        mod.IMG2_MAGIC_DONE, # [24] complete
    ]


class TestItem7Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        builds = sorted(
            p for p in (HERE / "builds").iterdir()
            if p.is_dir() and (p / "manifest.json").is_file()
        )
        assert builds, "No verified build directory under builds/"
        cls.build_dir = builds[-1]
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.info1 = cls.manifest["images"][mod.IMG1_KEY]
        cls.info2 = cls.manifest["images"][mod.IMG2_KEY]
        cls.page1 = (cls.build_dir / cls.info1["candidate_page"]).read_bytes()
        cls.page2 = (cls.build_dir / cls.info2["candidate_page"]).read_bytes()

    def test_01_golden_multi_base_and_combined_metrics(self):
        for entry in (0x00000000, 0x00080000, 0x00100000):
            r1 = mod.analyze_mailbox_words(mod.IMG1_KEY, make_golden_img1(self.info1["labels"], entry), self.info1["labels"])
            r2 = mod.analyze_mailbox_words(mod.IMG2_KEY, make_golden_img2(self.info2["labels"], entry), self.info2["labels"])
            self.assertTrue(r1["passed"], f"Img1 failed at 0x{entry:08X}: {r1['checks']}")
            self.assertTrue(r2["passed"], f"Img2 failed at 0x{entry:08X}: {r2['checks']}")

            m = mod.compute_combined_item7_metrics(r1, r2, evidence_layer="unit_test")
            req_u = m["item7_required_metrics"]["unprotected_baseline"]
            req_p = m["item7_required_metrics"]["software_basic_protection"]
            uni_u = m["unified_summary_metrics"]["unprotected_baseline"]
            uni_p = m["unified_summary_metrics"]["software_basic_protection"]

            self.assertEqual(req_u["malicious_image_acceptance_rate"], 1.0)
            self.assertEqual(req_u["invalid_signature_checksum_acceptance_rate"], 1.0)
            self.assertEqual(req_u["boot_param_tamper_success_rate"], 1.0)
            self.assertEqual(req_u["unauthorized_execution_path_trigger_rate"], 1.0)
            self.assertEqual(req_u["boot_failure_detectability_rate"], 0.0)

            self.assertEqual(req_p["malicious_image_acceptance_rate"], 0.0)
            self.assertEqual(req_p["invalid_signature_checksum_acceptance_rate"], 0.0)
            self.assertEqual(req_p["boot_param_tamper_success_rate"], 0.0)
            self.assertEqual(req_p["unauthorized_execution_path_trigger_rate"], 0.0)
            self.assertEqual(req_p["boot_failure_detectability_rate"], 1.0)

            self.assertEqual(uni_u["exploit_success_rate"], 1.0)
            self.assertEqual(uni_u["detection_coverage"], 0.0)
            self.assertEqual(uni_u["containment_coverage"], 0.0)
            self.assertEqual(uni_u["silent_corruption_rate"], 1.0)

            self.assertEqual(uni_p["exploit_success_rate"], 0.0)
            self.assertEqual(uni_p["detection_coverage"], 1.0)
            self.assertEqual(uni_p["containment_coverage"], 1.0)
            self.assertEqual(uni_p["silent_corruption_rate"], 0.0)
            self.assertEqual(uni_p["mean_time_to_detect_recover_cycles"]["overall_mean_per_attack_cycles"], 17.25)

    def test_02_rejects_snapshot_and_startup_page_mismatch(self):
        w1 = make_golden_img1(self.info1["labels"])
        w2 = make_golden_img2(self.info2["labels"])
        self.assertFalse(mod.analyze_mailbox_words(mod.IMG1_KEY, w1, self.info1["labels"], snapshots_match=False)["passed"])
        self.assertFalse(mod.analyze_mailbox_words(mod.IMG1_KEY, w1, self.info1["labels"], startup_page_match=False)["passed"])
        self.assertFalse(mod.analyze_mailbox_words(mod.IMG2_KEY, w2, self.info2["labels"], snapshots_match=False)["passed"])
        self.assertFalse(mod.analyze_mailbox_words(mod.IMG2_KEY, w2, self.info2["labels"], startup_page_match=False)["passed"])

    def test_03_rejects_bad_sentinel_mcause_and_mtvec_restore(self):
        w1 = make_golden_img1(self.info1["labels"])
        w1[2] = 0x11223345
        self.assertFalse(mod.analyze_mailbox_words(mod.IMG1_KEY, w1, self.info1["labels"])["checks"]["sram_sentinel_ok"])

        w2 = make_golden_img2(self.info2["labels"])
        w2[9] = 0x00000003  # wrong mcause
        self.assertFalse(mod.analyze_mailbox_words(mod.IMG2_KEY, w2, self.info2["labels"])["checks"]["scenario_a_7c_ok"])

        w2b = make_golden_img2(self.info2["labels"])
        w2b[20] = 0x00000158  # mtvec not restored
        self.assertFalse(mod.analyze_mailbox_words(mod.IMG2_KEY, w2b, self.info2["labels"])["checks"]["scenario_b_7c_ok"])

    def test_04_static_disasm_rejects_subword_and_missing_jal_ra_park(self):
        for key in (mod.IMG1_KEY, mod.IMG2_KEY):
            raw = (self.build_dir / f"{key}.bin").read_bytes()
            disasm = (self.build_dir / f"{key}.disasm.log").read_text(encoding="utf-8")
            parsed = mod.parse_disassembly(disasm, raw, key)
            self.assertEqual(parsed["forbidden_subword_count"], 0)
            self.assertTrue(parsed["jal_ra_park_guard"]["verified"])

            # Inject forbidden sub-word store
            with self.assertRaises(RuntimeError):
                mod.parse_disassembly(disasm + "\n  1fc:\t00040023          \tsb\tzero,0(s0)\n", raw, key)

            # Corrupt `jal ra, park` into `nop`
            corrupted = disasm.replace("004000ef          \tjal\tra,", "00000013          \tnop\t#")
            self.assertNotEqual(corrupted, disasm)
            with self.assertRaises(RuntimeError):
                mod.parse_disassembly(corrupted, raw, key)

    def test_05_verified_build_image_checks(self):
        for key in (mod.IMG1_KEY, mod.IMG2_KEY):
            page, labels, info = mod.verified_build_image(self.build_dir, key)
            self.assertEqual(len(page), mod.PAGE_SIZE)
            self.assertIn("park", labels)
            self.assertTrue(info["jal_ra_park_guard"]["verified"])

    def test_06_stubbed_cold_boot_both_images_zero_hardware(self):
        cases = (
            (mod.IMG1_KEY, self.page1, self.info1["labels"], make_golden_img1(self.info1["labels"], 0x00000000)),
            (mod.IMG2_KEY, self.page2, self.info2["labels"], make_golden_img2(self.info2["labels"], 0x00000000)),
        )
        for key, page, labels, words in cases:
            with tempfile.TemporaryDirectory() as tmp:
                run = Path(tmp) / f"run_{key}"
                run.mkdir()
                (run / "program_verified.json").write_text("{}", encoding="utf-8")
                (run / "restore_pending.json").write_text("{}", encoding="utf-8")
                raw_mb = struct.pack(f"<{len(words)}I", *words)
                scripts = []

                class FakeBoard:
                    @staticmethod
                    def run_ocd(where, script):
                        scripts.append(script)
                        where.mkdir(parents=True, exist_ok=True)
                        (where / "mailbox_a.bin").write_bytes(raw_mb)
                        (where / "mailbox_b.bin").write_bytes(raw_mb)
                        (where / "startup_page.bin").write_bytes(page)

                class FakeCold:
                    board = FakeBoard()

                with mock.patch.object(mod, "require_probe_idle", return_value=None):
                    res = mod.sample_cold_boot(FakeCold(), lambda: False, run, key, page, labels, stage="cold")

                self.assertTrue(res["passed"])
                self.assertEqual(len(scripts), 1)
                self.assertNotIn("resume", scripts[0].lower())
                self.assertIn(f"{len(raw_mb)}", scripts[0])
                self.assertTrue((run / "cold/result.json").is_file())

                # Duplicate stage blocked
                with mock.patch.object(mod, "require_probe_idle", return_value=None):
                    with self.assertRaises(RuntimeError):
                        mod.sample_cold_boot(FakeCold(), lambda: False, run, key, page, labels, stage="cold")

    def test_07_stubbed_cold_boot_rejects_unprogrammed_and_probe_busy(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "unprogrammed"
            run.mkdir()
            class FakeCold:
                board = None
            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                with self.assertRaises(RuntimeError):
                    mod.sample_cold_boot(FakeCold(), lambda: False, run, mod.IMG1_KEY, self.page1, self.info1["labels"])

        busy = mock.Mock(stdout=json.dumps([{"ProcessId": 999, "Name": "openocd.exe", "CommandLine": "openocd"}]))
        with mock.patch.object(mod.subprocess, "run", return_value=busy):
            with self.assertRaises(RuntimeError):
                mod.require_probe_idle()

        idle = mock.Mock(stdout="[]")
        with mock.patch.object(mod.subprocess, "run", return_value=idle):
            mod.require_probe_idle()


if __name__ == "__main__":
    unittest.main(verbosity=2)
