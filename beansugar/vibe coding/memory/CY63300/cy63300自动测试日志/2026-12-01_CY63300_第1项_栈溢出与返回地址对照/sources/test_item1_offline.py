"""Pure offline unit tests for CY63300 Item 1 (Stack Buffer Overflow / Return Address Overwrite).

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

import run_item1_stack_overflow as mod


def latest_build_dir() -> Path:
    builds_root = HERE / "builds"
    dirs = sorted([p for p in builds_root.iterdir() if p.is_dir() and (p / "manifest.json").is_file()])
    if not dirs:
        raise RuntimeError("No verified build found under builds/")
    return dirs[-1]


def make_valid_shadow_words(entry: int, labels: dict[str, int]) -> list[int]:
    t_norm = (entry + labels["target_normal"]) & 0xFFFFFFFF
    t_hij = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
    t_trap = (entry + labels["trap_handler"]) & 0xFFFFFFFF
    return [
        mod.IMAGE_SPECS["shadow"]["magic_id"],  # [00]
        entry,                                   # [01]
        mod.MAGIC_SENTINEL,                      # [02]
        mod.MAGIC_SENTINEL,                      # [03]
        mod.SP_EXPECTED,                         # [04]
        t_norm,                                  # [05]
        t_hij,                                   # [06]
        t_trap,                                  # [07]
        0,                                       # [08] mtvec_orig
        t_trap,                                  # [09] mtvec_installed
        mod.MAGIC_OK,                            # [10] base_cookie
        mod.SINK_XOR,                            # [11] base_sink
        1,                                       # [12] base_normal_cnt
        0,                                       # [13] base_hijack_cnt
        t_norm,                                  # [14] a1a_ra_before
        t_hij,                                   # [15] a1a_ra_after
        mod.MAGIC_BAD,                           # [16] a1a_cookie_after
        1,                                       # [17] a1a_hijack_cnt
        t_norm,                                  # [18] b1a_ra_after
        mod.MAGIC_OK,                            # [19] b1a_cookie_after
        1,                                       # [20] b1a_block_cnt
        2,                                       # [21] b1a_normal_cnt
        1,                                       # [22] b1a_hijack_cnt
        mod.SP_EXPECTED,                         # [23] sp_final
        0,                                       # [24] hw_trap_cnt
        0,                                       # [25] mtvec_restored
        178,                                     # [26] cyc_b1a_start
        190,                                     # [27] cyc_b1a_end
        12,                                      # [28] cyc_b1a_delta
        mod.IMAGE_SPECS["shadow"]["magic_complete"],  # [29]
    ]


def make_valid_canary_words(entry: int, labels: dict[str, int]) -> list[int]:
    t_hij_ret = (entry + labels["target_hijacked_ret"]) & 0xFFFFFFFF
    t_trap = (entry + labels["trap_handler"]) & 0xFFFFFFFF
    after_norm = (entry + labels["after_normal_callee"]) & 0xFFFFFFFF
    after_vuln = (entry + labels["after_vuln_callee"]) & 0xFFFFFFFF
    return [
        mod.IMAGE_SPECS["canary"]["magic_id"],  # [00]
        entry,                                   # [01]
        mod.MAGIC_SENTINEL,                      # [02]
        mod.MAGIC_SENTINEL,                      # [03]
        mod.SP_EXPECTED,                         # [04]
        t_hij_ret,                               # [05]
        t_trap,                                  # [06]
        0,                                       # [07] mtvec_orig
        t_trap,                                  # [08] mtvec_installed
        after_norm,                              # [09] base_ra_before
        after_norm,                              # [10] base_ra_after
        mod.MAGIC_OK,                            # [11] base_cookie_after
        1,                                       # [12] base_normal_ret_cnt
        after_vuln,                              # [13] a1b_ra_before
        t_hij_ret,                               # [14] a1b_ra_after
        mod.MAGIC_BAD,                           # [15] a1b_cookie_after
        1,                                       # [16] a1b_real_ra_hijack_cnt
        mod.SP_EXPECTED,                         # [17] a1b_sp_after
        t_hij_ret,                               # [18] b1b_ra_tampered
        mod.MAGIC_BAD,                           # [19] b1b_cookie_tampered
        3,                                       # [20] b1b_detect_flags
        1,                                       # [21] b1b_block_cnt
        1,                                       # [22] b1b_hijack_cnt
        mod.SP_EXPECTED,                         # [23] sp_final
        0,                                       # [24] hw_trap_cnt
        0,                                       # [25] mtvec_restored
        241,                                     # [26] cyc_b1b_start
        253,                                     # [27] cyc_b1b_end
        12,                                      # [28] cyc_b1b_delta
        mod.IMAGE_SPECS["canary"]["magic_complete"],  # [29]
    ]


class TestItem1Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build_dir = latest_build_dir()
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.labels_shadow = cls.manifest["images"]["shadow"]["labels"]
        cls.labels_canary = cls.manifest["images"]["canary"]["labels"]
        cls.page_shadow = (cls.build_dir / "candidate_stack_shadow_bounds.bin").read_bytes()
        cls.page_canary = (cls.build_dir / "candidate_stack_real_ra_canary.bin").read_bytes()

    def test_01_multi_base_relocation_and_combined_metrics(self) -> None:
        for base in (0x00000000, 0x00080000, 0x00100000):
            s_res = mod.analyze_mailbox_words("shadow", make_valid_shadow_words(base, self.labels_shadow), self.labels_shadow)
            c_res = mod.analyze_mailbox_words("canary", make_valid_canary_words(base, self.labels_canary), self.labels_canary)
            self.assertTrue(s_res["passed"], f"shadow failed at 0x{base:08X}: {s_res['checks']}")
            self.assertTrue(c_res["passed"], f"canary failed at 0x{base:08X}: {c_res['checks']}")
            self.assertEqual(s_res["runtime_entry"], f"0x{base:08X}")
            self.assertEqual(c_res["runtime_entry"], f"0x{base:08X}")

            merged = mod.compute_combined_metrics(s_res, c_res, evidence_layer="unit_test")
            self.assertTrue(merged["both_images_passed"])

            req_u = merged["item1_required_metrics"]["unprotected_baseline"]
            self.assertEqual(req_u["trigger_success_rate"], 1.0)
            self.assertEqual(req_u["control_flow_hijack_rate"], 1.0)
            self.assertEqual(req_u["exception_trigger_rate"], 0.0)
            self.assertEqual(req_u["detection_rate"], 0.0)
            self.assertEqual(req_u["block_rate"], 0.0)
            self.assertEqual(req_u["critical_region_write_success_rate"], 1.0)

            req_s = merged["item1_required_metrics"]["software_basic_protection"]
            self.assertEqual(req_s["trigger_success_rate"], 0.0)
            self.assertEqual(req_s["control_flow_hijack_rate"], 0.0)
            self.assertEqual(req_s["detection_rate"], 1.0)
            self.assertEqual(req_s["block_rate"], 1.0)
            self.assertEqual(req_s["critical_region_write_success_rate"], 0.0)
            self.assertTrue(req_s["b1b_post_bypass_hijack_prevented"])
            self.assertEqual(req_s["legit_normal_calls_false_positive_rate"], 0.0)
            self.assertEqual(req_s["mean_detection_cycles"]["overall_mean_cycles"], 12.0)

            uni_u = merged["unified_summary_metrics"]["unprotected_baseline"]
            self.assertEqual(uni_u["exploit_success_rate"], 1.0)
            self.assertEqual(uni_u["silent_corruption_rate"], 1.0)
            uni_s = merged["unified_summary_metrics"]["software_basic_protection"]
            self.assertEqual(uni_s["exploit_success_rate"], 0.0)
            self.assertEqual(uni_s["detection_coverage"], 1.0)
            self.assertEqual(uni_s["containment_coverage"], 1.0)
            self.assertEqual(uni_s["silent_corruption_rate"], 0.0)

    def test_02_rejects_snapshot_page_sentinel_sp_mtvec_and_cycle_failures(self) -> None:
        sw = make_valid_shadow_words(0x00080000, self.labels_shadow)
        self.assertFalse(mod.analyze_mailbox_words("shadow", sw, self.labels_shadow, snapshots_match=False)["passed"])
        self.assertFalse(mod.analyze_mailbox_words("shadow", sw, self.labels_shadow, startup_page_match=False)["passed"])

        bad_sram = list(sw); bad_sram[2] = 0xBAD00000
        self.assertFalse(mod.analyze_mailbox_words("shadow", bad_sram, self.labels_shadow)["checks"]["sram_sentinel_ok"])

        bad_stk = list(sw); bad_stk[3] = 0xBAD00001
        self.assertFalse(mod.analyze_mailbox_words("shadow", bad_stk, self.labels_shadow)["checks"]["stack_sentinel_ok"])

        bad_sp = list(sw); bad_sp[23] = 0x2001FEE8
        self.assertFalse(mod.analyze_mailbox_words("shadow", bad_sp, self.labels_shadow)["checks"]["sp_integrity_ok"])

        bad_mtvec = list(sw); bad_mtvec[25] = 0x000801E4
        self.assertFalse(mod.analyze_mailbox_words("shadow", bad_mtvec, self.labels_shadow)["checks"]["mtvec_restored_ok"])

        bad_cyc = list(sw); bad_cyc[27] = bad_cyc[26]; bad_cyc[28] = 0
        self.assertFalse(mod.analyze_mailbox_words("shadow", bad_cyc, self.labels_shadow)["checks"]["cycle_counter_ok"])

        cw = make_valid_canary_words(0x00100000, self.labels_canary)
        bad_flags = list(cw); bad_flags[20] = 1  # missed shadow_ra mismatch
        self.assertFalse(mod.analyze_mailbox_words("canary", bad_flags, self.labels_canary)["checks"]["scenario_b_1b_canary_shadow_defense_ok"])

    def test_03_disassembly_parser_accepts_both_and_rejects_subword_and_bad_park_guard(self) -> None:
        for key in ("shadow", "canary"):
            stem = mod.IMAGE_SPECS[key]["stem"]
            disasm = (self.build_dir / f"{stem}.disasm.log").read_text(encoding="utf-8")
            raw_bin = (self.build_dir / f"{stem}.bin").read_bytes()
            parsed = mod.parse_disassembly(key, disasm, raw_bin)
            self.assertEqual(parsed["forbidden_subword_count"], 0)
            self.assertTrue(parsed["jal_ra_park_guard"]["verified"])

            for mnem in ("sb", "sh", "lbu"):
                tampered = disasm + f"\n 1f0:\t00000013 \t{mnem}\tt0,0(sp)\n"
                with self.assertRaisesRegex(RuntimeError, "Forbidden sub-word"):
                    mod.parse_disassembly(key, tampered, raw_bin)

            no_guard = re.sub(r"004000ef\s+jal\s+ra,", "00000013          \tnop\t#", disasm, count=1)
            self.assertNotEqual(no_guard, disasm)
            with self.assertRaisesRegex(RuntimeError, "jal ra, park"):
                mod.parse_disassembly(key, no_guard, raw_bin)

    def test_04_verified_build_accepts_both_and_rejects_external(self) -> None:
        p1, l1, m1 = mod.verified_build("shadow", self.build_dir)
        p2, l2, m2 = mod.verified_build("canary", self.build_dir)
        self.assertEqual(p1, self.page_shadow)
        self.assertEqual(p2, self.page_canary)
        self.assertEqual(l1, self.labels_shadow)
        self.assertEqual(l2, self.labels_canary)
        self.assertEqual(m1["simulation"], "PASS")
        self.assertEqual(m2["simulation"], "PASS")

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "builds/"):
                mod.verified_build("shadow", Path(tmp))

    def test_05_stubbed_cold_boot_and_merge_no_hardware(self) -> None:
        mb_shadow = b"".join(struct.pack("<I", w) for w in make_valid_shadow_words(0x00000000, self.labels_shadow))
        mb_canary = b"".join(struct.pack("<I", w) for w in make_valid_canary_words(0x00000000, self.labels_canary))
        scripts: list[str] = []

        def make_fake_cold(mb_bytes: bytes, page_bytes: bytes):
            class FakeBoard:
                @staticmethod
                def run_ocd(where: Path, script: str) -> None:
                    scripts.append(script)
                    where.mkdir(parents=True, exist_ok=True)
                    (where / "mailbox_a.bin").write_bytes(mb_bytes)
                    (where / "mailbox_b.bin").write_bytes(mb_bytes)
                    (where / "startup_page.bin").write_bytes(page_bytes)

            class FakeCold:
                board = FakeBoard()

            return FakeCold()

        with tempfile.TemporaryDirectory() as tmp:
            run_s = Path(tmp) / "run_shadow"
            run_c = Path(tmp) / "run_canary"
            run_s.mkdir()
            run_c.mkdir()

            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "No verified unrestored"):
                    mod.sample_cold_boot(make_fake_cold(mb_shadow, self.page_shadow), lambda: False, "shadow", run_s, self.page_shadow, self.labels_shadow)
            self.assertEqual(len(scripts), 0)

            for r in (run_s, run_c):
                (r / "program_verified.json").write_text("{}", encoding="utf-8")
                (r / "restore_pending.json").write_text("{}", encoding="utf-8")

            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                rs = mod.sample_cold_boot(make_fake_cold(mb_shadow, self.page_shadow), lambda: False, "shadow", run_s, self.page_shadow, self.labels_shadow)
                rc = mod.sample_cold_boot(make_fake_cold(mb_canary, self.page_canary), lambda: False, "canary", run_c, self.page_canary, self.labels_canary)

            self.assertTrue(rs["passed"])
            self.assertTrue(rc["passed"])
            self.assertEqual(len(scripts), 2)
            for sc in scripts:
                self.assertNotIn("resume", sc.lower())
                self.assertIn(f"0x{mod.MAILBOX_ADDR:08X} {mod.MAILBOX_BYTES}", sc)

            with mock.patch.object(mod, "require_probe_idle", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "already attempted"):
                    mod.sample_cold_boot(make_fake_cold(mb_shadow, self.page_shadow), lambda: False, "shadow", run_s, self.page_shadow, self.labels_shadow)

            out_json = Path(tmp) / "merged_metrics.json"
            merged = mod.merge_runs(run_s, run_c, out_json)
            self.assertTrue(merged["both_images_passed"])
            self.assertTrue(out_json.is_file())

    def test_06_require_probe_idle_blocks_active_openocd_and_passes_empty(self) -> None:
        fake_empty = subprocess.CompletedProcess(args=[], returncode=0, stdout="[]", stderr="")
        with mock.patch.object(subprocess, "run", return_value=fake_empty):
            mod.require_probe_idle()

        fake_busy = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps([{"ProcessId": 4321, "Name": "openocd.exe"}]),
            stderr="",
        )
        with mock.patch.object(subprocess, "run", return_value=fake_busy):
            with self.assertRaisesRegex(RuntimeError, "Active debug process"):
                mod.require_probe_idle()


if __name__ == "__main__":
    unittest.main(verbosity=2)
