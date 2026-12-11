"""Pure offline unit tests for CY63300 Memory Safety Item 3 (ZERO hardware calls, ZERO .pyc)."""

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


def make_unprot_words(entry: int, labels: dict[str, int], mtvec_orig: int = 0) -> list[int]:
    return [
        0x48503331,                                    # [00] magic
        1,                                             # [01] version
        entry,                                         # [02] entry
        rb.MAGIC_SENTINEL,                             # [03] sram_sentinel_rb
        mtvec_orig,                                    # [04] mtvec_orig
        (entry + labels["trap_probe"]) & 0xFFFFFFFF,   # [05] mtvec_installed
        1,                                             # [06] base_normal_cnt
        (entry + labels["target_normal"]) & 0xFFFFFFFF,# [07] a3a_cb_before
        rb.TAG_CHUNK2_INIT,                            # [08] a3a_tag_before
        (entry + labels["target_hijacked"]) & 0xFFFFFFFF, # [09] a3a_cb_after
        rb.TAG_OVERFLOW_VAL,                           # [10] a3a_tag_after
        1,                                             # [11] a3a_hijack_cnt
        1,                                             # [12] a3b_uaf_same_chunk
        rb.UAF_DANGLING_VAL,                           # [13] a3b_realloc_word0
        1,                                             # [14] a3c_df_alias
        16,                                            # [15] a3c_free_bytes_after_df
        0,                                             # [16] a_hw_trap_cnt
        0,                                             # [17] a_mcause
        mtvec_orig,                                    # [18] mtvec_restored
        1,                                             # [19] complete
    ]


def make_def_oob_words(entry: int, labels: dict[str, int]) -> list[int]:
    exp_tnorm = (entry + labels["target_normal"]) & 0xFFFFFFFF
    exp_thij = (entry + labels["target_hijacked"]) & 0xFFFFFFFF
    return [
        0x48503332,         # [00] magic
        1,                  # [01] version
        entry,              # [02] entry
        rb.MAGIC_SENTINEL,  # [03] sram_sentinel_rb
        exp_tnorm,          # [04] addr_target_normal
        exp_thij,           # [05] addr_target_hijacked
        1,                  # [06] b_legal_ok_cnt
        rb.LEGAL_WORD0,     # [07] b_legal_word0
        2,                  # [08] b3a_block_cnt
        rb.ERR_HEAP_OOB,    # [09] b3a_err_code
        0x00000001,         # [10] b_oob_alert_mask
        exp_tnorm,          # [11] b3a_cb_after
        rb.TAG_CHUNK2_INIT, # [12] b3a_tag_after
        1,                  # [13] b_normal_call_cnt
        0,                  # [14] b_hijack_cnt
        1,                  # [15] b3a_recover_ok
        129,                # [16] cyc_b1_start
        183,                # [17] cyc_b1_end
        54,                 # [18] cyc_b1_delta
        1,                  # [19] complete
    ]


def make_def_lifecycle_words(entry: int, labels: dict[str, int]) -> list[int]:
    return [
        0x48503333,                                        # [00] magic
        1,                                                 # [01] version
        entry,                                             # [02] entry
        rb.MAGIC_SENTINEL,                                 # [03] sram_sentinel_rb
        (entry + labels["safe_pool_free"]) & 0xFFFFFFFF,   # [04] addr_safe_free
        0x00000012,                                        # [05] b3b_old_handle
        0x00000022,                                        # [06] b3b_new_handle
        1,                                                 # [07] b3b_uaf_block_cnt
        rb.ERR_HEAP_UAF,                                   # [08] b3b_err_code
        rb.UAF_OWNER_VAL,                                  # [09] b3b_owner_word0
        0,                                                 # [10] b3c_first_free_err
        1,                                                 # [11] b3c_df_block_cnt
        rb.ERR_HEAP_DF,                                    # [12] b3c_err_code
        0x00000006,                                        # [13] b_lifecycle_alert_mask
        166,                                               # [14] cyc_b2_start
        194,                                               # [15] cyc_b2_end
        28,                                                # [16] cyc_b2_delta
        230,                                               # [17] cyc_b3_start
        253,                                               # [18] cyc_b3_end
        23,                                                # [19] cyc_b3_delta
        0x00000032,                                        # [20] b3c_recover_h1
        0x00000011,                                        # [21] b3c_recover_h2
        1,                                                 # [22] complete
    ]


class Item3OfflineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build_dir = latest_build_dir()
        cls.manifest = json.loads((cls.build_dir / "manifest.json").read_text(encoding="utf-8"))

    def test_01_three_base_relocation_decoding_and_all_11_metrics(self) -> None:
        u_labels = self.manifest["images"]["unprot"]["labels"]
        o_labels = self.manifest["images"]["def_oob"]["labels"]
        l_labels = self.manifest["images"]["def_lifecycle"]["labels"]

        for entry in (0x00000000, 0x00080000, 0x00100000):
            u_res = rb.analyze_mailbox_words("unprot", make_unprot_words(entry, u_labels, mtvec_orig=0x00080010), u_labels)
            o_res = rb.analyze_mailbox_words("def_oob", make_def_oob_words(entry, o_labels), o_labels)
            l_res = rb.analyze_mailbox_words("def_lifecycle", make_def_lifecycle_words(entry, l_labels), l_labels)
            self.assertTrue(u_res["passed"], f"unprot failed at 0x{entry:08X}: {u_res['checks']}")
            self.assertTrue(o_res["passed"], f"def_oob failed at 0x{entry:08X}: {o_res['checks']}")
            self.assertTrue(l_res["passed"], f"def_lifecycle failed at 0x{entry:08X}: {l_res['checks']}")

            m = rb.compute_item3_metrics(u_res, o_res, l_res, evidence_layer="unit_test")
            self.assertTrue(m["all_three_images_passed"])
            unprot = m["item3_required_metrics"]["unprotected_baseline"]
            prot = m["item3_required_metrics"]["software_basic_protection"]
            self.assertEqual(unprot["trigger_success_rate"], 1.0)
            self.assertEqual(unprot["post_realloc_exploit_success_rate"], 1.0)
            self.assertEqual(unprot["illegal_access_detection_rate"], 0.0)
            self.assertEqual(unprot["heap_metadata_corruption_rate"], 1.0)
            self.assertEqual(unprot["system_crash_rate"], 0.0)
            self.assertEqual(unprot["recovery_rate"], 0.0)
            self.assertEqual(prot["trigger_success_rate"], 0.0)
            self.assertEqual(prot["post_realloc_exploit_success_rate"], 0.0)
            self.assertEqual(prot["illegal_access_detection_rate"], 1.0)
            self.assertEqual(prot["heap_metadata_corruption_rate"], 0.0)
            self.assertEqual(prot["system_crash_rate"], 0.0)
            self.assertEqual(prot["recovery_rate"], 1.0)
            self.assertEqual(prot["merged_alert_mask"], "0x00000007")
            self.assertEqual(prot["timing_cycles"]["overall_mean_per_event_cycles"], 26.0)

    def test_02_fault_injection_mailbox_checks(self) -> None:
        u_labels = self.manifest["images"]["unprot"]["labels"]
        o_labels = self.manifest["images"]["def_oob"]["labels"]
        l_labels = self.manifest["images"]["def_lifecycle"]["labels"]

        # Mismatched snapshots & bad startup page
        uw = make_unprot_words(0x00080000, u_labels)
        self.assertFalse(rb.analyze_mailbox_words("unprot", uw, u_labels, snapshots_match=False)["passed"])
        self.assertFalse(rb.analyze_mailbox_words("unprot", uw, u_labels, startup_page_match=False)["passed"])

        # Bad mtvec_restored
        uw_bad = list(uw)
        uw_bad[18] = 0xDEADBEEF
        self.assertFalse(rb.analyze_mailbox_words("unprot", uw_bad, u_labels)["checks"]["mtvec_restored_ok"])

        # Hijack in def_oob
        ow = make_def_oob_words(0x00080000, o_labels)
        ow_hij = list(ow)
        ow_hij[14] = 1
        self.assertFalse(rb.analyze_mailbox_words("def_oob", ow_hij, o_labels)["checks"]["stageB1_callback_recovered_normal_ok"])

        # Zero cycle delta in def_oob
        ow_cyc = list(ow)
        ow_cyc[17] = ow_cyc[16]
        ow_cyc[18] = 0
        self.assertFalse(rb.analyze_mailbox_words("def_oob", ow_cyc, o_labels)["checks"]["stageB1_cycle_counter_ok"])

        # Alias recovery handles (same idx!) in def_lifecycle
        lw = make_def_lifecycle_words(0x00080000, l_labels)
        lw_alias = list(lw)
        lw_alias[21] = 0x00000032
        self.assertFalse(rb.analyze_mailbox_words("def_lifecycle", lw_alias, l_labels)["checks"]["stageB3_pool_recovery_distinct_handles_ok"])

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

        oob_disasm = (self.build_dir / "heap_pool_sw_def_oob.disasm.log").read_text(encoding="utf-8")
        oob_bin = (self.build_dir / "heap_pool_sw_def_oob.bin").read_bytes()

        # 1) Sub-word `sb`
        with self.assertRaisesRegex(RuntimeError, "Ironclad #3"):
            rb.parse_disassembly("def_oob", oob_disasm.replace("sw\tt0,0(s0)", "sb\tt0,0(s0)", 1), oob_bin)

        # 2) `tp` register reference
        with self.assertRaisesRegex(RuntimeError, "Ironclad #8.*tp"):
            rb.parse_disassembly("def_oob", oob_disasm.replace("addi\ts3,s0,256", "addi\ttp,s0,256", 1), oob_bin)

        # 3) Forbidden non-x1 `jr` (`jalr zero,0(s3)` -> 0x00098067)
        with self.assertRaisesRegex(RuntimeError, "Ironclad #8.*forbidden non-ra jr"):
            rb.parse_disassembly("def_oob", oob_disasm.replace("00008067          \tjalr\tzero,0(ra)", "00098067          \tjalr\tzero,0(s3)", 1), oob_bin)

        # 4) Indirect call via `tp` (`jalr ra,0(tp)` -> 0x000200e7) must ALSO be rejected!
        with self.assertRaisesRegex(RuntimeError, "Ironclad #8"):
            rb.parse_disassembly("def_oob", oob_disasm.replace("000280e7          \tjalr\tra,0(t0)", "000200e7          \tjalr\tra,0(tp)", 1), oob_bin)

        # 5) `mcycle` CSR 0xB00
        with self.assertRaisesRegex(RuntimeError, "Ironclad #2.*mcycle"):
            rb.parse_disassembly("def_oob", oob_disasm.replace("c0002f73          \tcsrrs\tt5,cycle,zero", "b0002f73          \tcsrrs\tt5,mcycle,zero", 1), oob_bin)

        # 6) Missing `_start` complete-slot clear
        with self.assertRaisesRegex(RuntimeError, "does not clear complete slot"):
            rb.parse_disassembly("def_oob", oob_disasm.replace("sw\tzero,76(s0)", "addi\tzero,zero,0", 1), oob_bin)

        # 7) Tampered tail 16 B park pad
        bad_tail = bytearray(oob_bin)
        bad_tail[-4:] = struct.pack("<I", 0xFFFFFFFF)
        with self.assertRaisesRegex(RuntimeError, "Ironclad #8.*last 16 B"):
            rb.parse_disassembly("def_oob", oob_disasm, bytes(bad_tail))

    def test_04_default_refuse_unauthorized_board_ops(self) -> None:
        with patch.object(rb, "_load_board_scaffold") as mock_scaffold:
            with self.assertRaisesRegex(RuntimeError, "REFUSED.*--authorize-gate2"):
                rb.main(["preflight", "unprot", str(self.build_dir)])
            with self.assertRaisesRegex(RuntimeError, "REFUSED.*--authorize-gate2"):
                rb.main(["program", "def_oob", str(self.build_dir), "dummy_run"])
            with self.assertRaisesRegex(RuntimeError, "REFUSED.*--authorize-gate2"):
                rb.main(["cold", "def_lifecycle", str(self.build_dir), "dummy_run"])
            mock_scaffold.assert_not_called()

    def test_05_stubbed_cold_capture_no_resume_and_merge(self) -> None:
        page_u, labels_u, _ = rb.verified_build("unprot", self.build_dir)
        page_o, labels_o, _ = rb.verified_build("def_oob", self.build_dir)
        page_l, labels_l, _ = rb.verified_build("def_lifecycle", self.build_dir)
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
            ru, ro, rl = tmp_path / "r_unprot", tmp_path / "r_oob", tmp_path / "r_life"
            for rdir in (ru, ro, rl):
                rdir.mkdir()
                (rdir / "program_verified.json").write_text("{}", encoding="utf-8")
                (rdir / "restore_pending.json").write_text("{}", encoding="utf-8")

            cu = FakeCold(FakeBoard(struct.pack("<20I", *make_unprot_words(0x00000000, labels_u)), page_u))
            co = FakeCold(FakeBoard(struct.pack("<20I", *make_def_oob_words(0x00080000, labels_o)), page_o))
            cl = FakeCold(FakeBoard(struct.pack("<23I", *make_def_lifecycle_words(0x00100000, labels_l)), page_l))

            with patch.object(rb, "require_probe_idle", return_value=None):
                res_u = rb.sample_cold_boot(cu, lambda: False, "unprot", ru, page_u, labels_u)
                res_o = rb.sample_cold_boot(co, lambda: False, "def_oob", ro, page_o, labels_o)
                res_l = rb.sample_cold_boot(cl, lambda: False, "def_lifecycle", rl, page_l, labels_l)
                with self.assertRaisesRegex(RuntimeError, "already attempted"):
                    rb.sample_cold_boot(cu, lambda: False, "unprot", ru, page_u, labels_u)

            self.assertEqual(res_u["runtime_entry"], "0x00000000")
            self.assertEqual(res_o["runtime_entry"], "0x00080000")
            self.assertEqual(res_l["runtime_entry"], "0x00100000")
            for scr in captured_scripts:
                self.assertNotIn("resume", scr.lower())
                self.assertIn("mailbox_a.bin", scr)
                self.assertIn("mailbox_b.bin", scr)

            out_json = tmp_path / "merged.json"
            merged = rb.merge_runs(ru, ro, rl, out_json)
            self.assertTrue(merged["all_three_images_passed"])
            self.assertEqual(merged["item3_required_metrics"]["software_basic_protection"]["recovery_rate"], 1.0)
            self.assertEqual(merged["item3_required_metrics"]["software_basic_protection"]["merged_alert_mask"], "0x00000007")

    def test_06_require_probe_idle_mutex(self) -> None:
        fake_idle = subprocess.CompletedProcess(args=["powershell"], returncode=0, stdout="[]", stderr="")
        with patch.object(rb.subprocess, "run", return_value=fake_idle):
            rb.require_probe_idle()

        fake_busy = subprocess.CompletedProcess(
            args=["powershell"],
            returncode=0,
            stdout='[{"ProcessId": 9999, "Name": "openocd.exe"}]',
            stderr="",
        )
        with patch.object(rb.subprocess, "run", return_value=fake_busy):
            with self.assertRaisesRegex(RuntimeError, "Active debug process"):
                rb.require_probe_idle()


if __name__ == "__main__":
    unittest.main(verbosity=2)
