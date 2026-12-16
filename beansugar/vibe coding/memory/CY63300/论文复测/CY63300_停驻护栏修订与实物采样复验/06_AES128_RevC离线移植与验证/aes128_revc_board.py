"""AES-128 RevC 3-page (1536 B) board runner with Zero-resumereq Raw-DMI SBA v2 & continuous STM32 monitoring.

Reuses the verified 3-page Flash erase/program/restore mechanism from AES14/device.py
and the single-session full-trace Zero-resumereq Raw-DMI SBA v2 sampler verified in CRC32 Round 2.
"""

import hashlib
import json
import pathlib
import struct
import sys

sys.dont_write_bytecode = True

DEC14_SCRIPTS = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214\scripts")
DEC15_SCRIPTS = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_20261215\scripts")
sys.path.insert(0, str(DEC14_SCRIPTS))
sys.path.insert(0, str(DEC15_SCRIPTS))

import crc32_r2_runner as c2
import raw_sba_sampler_v2 as sba

AES_ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_20261215\aes128")
AES_IMG = AES_ROOT / "aes128_revC_r140_s16384" / "aes128_revC_r140_s16384.bin"
AES_AUDIT = AES_ROOT / "aes128_revC_r140_s16384" / "static_audit.json"
AES_EXP_B140 = pathlib.Path(r"C:\Users\24796\Documents\组\AES14\b140.bin")
BOARD_RUNS = AES_ROOT / "board_runs_aes128"
SCAFFOLD_LIB = pathlib.Path(r"C:\Users\24796\Documents\组\CY63300_内存安全首轮\sehtag_behavior_probe_20261201")

EXPECTED_V2C_SHA = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"
EXPECTED_B140_SHA = "4f9c58ff16c27b52d833c7f3e1784678ed03e45bd59ff9a492cb5815e4e1b02d"
EXPECTED_MAGIC = 0x41455332


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def decode_aes_mailbox(mba: bytes, mbb: bytes, img_rb: bytes, cipher_rb: bytes, expected_img: bytes, expected_cipher: bytes):
    if len(mba) != 80 or len(mbb) != 80:
        raise ValueError(f"Bad AES mailbox size: {len(mba)}, {len(mbb)}")
    dual_match = (mba == mbb)
    img_match = (img_rb == expected_img)
    cipher_match = (cipher_rb == expected_cipher)

    w = struct.unpack("<20I", mba)
    (
        magic, entry, n_bytes, k_target, k_done, c_w0,
        c_start, c_end, c_delta, boot_seq, res_seq, stage,
        park_addr, start_ra, pre_park_cyc, mirror_magic,
        fb0, fb1, fb2, fb3,
    ) = w

    exp_fb = struct.unpack("<4I", expected_cipher[:16])
    first_block_ok = ((fb0, fb1, fb2, fb3) == exp_fb and c_w0 == exp_fb[0])
    delta_ok = (((c_end - c_start) & 0xFFFFFFFF) == c_delta) and (c_delta > 0)
    entry_valid = entry in (0x00000000, 0x00080000, 0x00100000)
    seq_match = (boot_seq == res_seq)
    seq_diff = (boot_seq - res_seq) & 0xFFFFFFFF
    magic_ok = (magic == EXPECTED_MAGIC and mirror_magic == EXPECTED_MAGIC)
    algo_ok = (n_bytes == 16384 and k_target == 140 and k_done == 140 and first_block_ok and cipher_match)
    park_addr_ok = (park_addr == ((entry + 0x5F4) & 0xFFFFFFFF))
    stage_ok = (stage == 4)

    all_pass = all([
        dual_match, img_match, cipher_match, entry_valid, magic_ok,
        seq_match, algo_ok, delta_ok, park_addr_ok, stage_ok,
    ])

    diagnosis = "PASS_CLEAN_SINGLE_BOOT"
    if not dual_match:
        diagnosis = "FAIL_DUAL_READ_MISMATCH"
    elif not img_match:
        diagnosis = "FAIL_STARTUP_IMAGE_MISMATCH"
    elif not cipher_match:
        diagnosis = "FAIL_FULL_CIPHERTEXT_MISMATCH"
    elif magic == 0 and mirror_magic == 0 and seq_diff == 1:
        diagnosis = "ANOMALY_RESTART_AFTER_COMPLETE"
    elif not magic_ok:
        diagnosis = f"ANOMALY_MAGIC_0x{magic:08X}_STAGE_{stage}"
    elif not seq_match:
        diagnosis = f"ANOMALY_SEQ_DIFF_{seq_diff}"

    total_bytes = n_bytes * k_done if k_done else 0
    cpb = (c_delta / total_bytes) if (total_bytes and c_delta) else None
    return {
        "all_pass": all_pass,
        "diagnosis": diagnosis,
        "dual_read_match": dual_match,
        "startup_image_match": img_match,
        "full_cipher_match": cipher_match,
        "full_cipher_sha256": sha256_bytes(cipher_rb),
        "expected_cipher_sha256": sha256_bytes(expected_cipher),
        "first_block_hex": struct.pack("<4I", fb0, fb1, fb2, fb3).hex(),
        "expected_first_block_hex": expected_cipher[:16].hex(),
        "first_block_ok": first_block_ok,
        "magic": f"0x{magic:08X}",
        "mirror_magic": f"0x{mirror_magic:08X}",
        "entry": f"0x{entry:08X}",
        "entry_valid": entry_valid,
        "bytes_per_block": n_bytes,
        "rounds_target": k_target,
        "rounds_done": k_done,
        "cyc_start": c_start,
        "cyc_end": c_end,
        "cyc_delta": c_delta,
        "delta_ok": delta_ok,
        "cycles_per_byte": round(cpb, 6) if cpb else None,
        "MB_s_at_16MHz_converted": round(16.0 / cpb, 6) if cpb else None,
        "boot_seq": f"0x{boot_seq:08X}",
        "result_seq": f"0x{res_seq:08X}",
        "seq_match": seq_match,
        "seq_diff": seq_diff,
        "stage": stage,
        "park_addr": f"0x{park_addr:08X}",
        "park_addr_ok": park_addr_ok,
        "start_ra_snapshot": f"0x{start_ra:08X}",
        "pre_park_cyc": pre_park_cyc,
        "raw_words_hex": [f"0x{x:08X}" for x in w],
    }


def load_scaffold():
    sys.path.insert(0, str(SCAFFOLD_LIB))
    import run_board_v5_tcu_flow as ref
    cold, debug = ref._load_board_scaffold()
    import board
    cold.ROOT = BOARD_RUNS
    BOARD_RUNS.mkdir(parents=True, exist_ok=True)
    assert cold.board.PAGE == 512
    assert cold.board.EXPECTED.lower() == EXPECTED_V2C_SHA
    assert sha256_bytes(board.TCL.read_bytes()) == "55b0279b35911da1082885e615f007898ec764ee5d2503f1d5930c93d3bea560"
    multi = (
        board.TCL.read_text(encoding="utf-8")
        .replace(" && $trigger != 0x600 && $trigger != 0x800", "")
        .replace("0x00000A00", "0x00000600")
        .replace("0x00000A8C", "0x00000600")
        .replace("bytes=2700", "bytes=1536")
    )
    assert "if {$trigger != 0 && $trigger != 0x200 && $trigger != 0x400}" in multi
    assert "V160B_PROGRAM_BEGIN address=0x0 bytes=1536" in multi
    return ref, cold, debug, board, multi


def run_offline_unit_tests():
    img = AES_IMG.read_bytes()
    exp = AES_EXP_B140.read_bytes()
    assert len(img) == 1536
    assert len(exp) == 16384 and sha256_bytes(exp) == EXPECTED_B140_SHA
    fb = struct.unpack("<4I", exp[:16])
    good = struct.pack(
        "<20I",
        EXPECTED_MAGIC, 0x00000000, 16384, 140, 140, fb[0],
        47100, 177957421, 177910321, 0x100, 0x100, 4,
        0x000005F4, 0x12345678, 177957450, EXPECTED_MAGIC,
        fb[0], fb[1], fb[2], fb[3],
    )
    r = decode_aes_mailbox(good, good, img, exp, img, exp)
    assert r["all_pass"] and r["diagnosis"] == "PASS_CLEAN_SINGLE_BOOT"
    # Negative tests: flip last byte of 16 KiB ciphertext -> must FAIL!
    bad_exp = bytearray(exp)
    bad_exp[-1] ^= 1
    r_bad = decode_aes_mailbox(good, good, img, bytes(bad_exp), img, exp)
    assert not r_bad["all_pass"] and not r_bad["full_cipher_match"]
    # Negative test: dual mismatch
    bad_mb = bytearray(good)
    bad_mb[0] ^= 1
    assert not decode_aes_mailbox(good, bytes(bad_mb), img, exp, img, exp)["all_pass"]
    print("[UNITTEST] aes128_revc_board offline tests PASS (0 hardware calls).", flush=True)


def main():
    if len(sys.argv) < 2:
        print("Usage: aes128_revc_board.py <test|preflight|program|sample|restore> [run_name] [--stm32-dir DIR] [--authorize-aes-write|--authorize-aes-sample]")
        sys.exit(2)
    action = sys.argv[1]
    if action == "test":
        run_offline_unit_tests()
        return

    img = AES_IMG.read_bytes()
    audit = json.loads(AES_AUDIT.read_text(encoding="utf-8"))
    exp = AES_EXP_B140.read_bytes()
    assert len(img) == 1536 and sha256_bytes(img) == audit["sha256_bin"]
    assert audit["strict_revc_tail_pass"] and audit["ff_words_count"] == 0
    assert len(exp) == 16384 and sha256_bytes(exp) == EXPECTED_B140_SHA

    ref, cold, debug, board, multi_tcl = load_scaffold()
    hw = cold.board

    if action == "preflight":
        ref.require_probe_idle()
        assert not debug(), "Active debug process detected!"
        assert not list(BOARD_RUNS.rglob("restore_pending.json"))
        cold.preflight(img)
        # Verify newest run's Page 1-2 are 0xFF
        latest = sorted(p for p in BOARD_RUNS.iterdir() if p.is_dir())[-1]
        orig = (latest / "preflight_flash" / "readback.bin").read_bytes()
        assert len(orig) == 65536 and sha256_bytes(orig) == EXPECTED_V2C_SHA
        assert orig[512:1536] == b"\xff" * 1024, "Pages 1-2 are NOT blank 0xFF!"
        print(f"[PREFLIGHT] AES-128 run={latest.name} 64 KiB V2C backup verified & Pages 1-2 confirmed blank 0xFF.", flush=True)
        return

    run_dir = BOARD_RUNS / sys.argv[2]
    run, image, _, orig = cold.existing_run(run_dir, img)
    assert orig[512:1536] == b"\xff" * 1024
    single_tcl = run / "restore512.tcl"
    three_tcl = run / "three1536.tcl"
    journal = run / "restore_pending.json"

    def snapshot(name):
        return hw.run_phase(run, three_tcl, image, name, "snapshot", 65536)

    def erase_page(offset, data1536):
        assert offset in (0, 512, 1024) and len(data1536) == 1536
        j = next(k for k in range(offset, offset + 512, 4) if data1536[k:k+4] != b"\xff" * 4)
        res = hw.run_phase(
            run, three_tcl, image, f"erase_{offset}", "erase", 1536,
            trigger=offset, sentinel=(j, int.from_bytes(data1536[j:j+4], "little")),
        )
        assert res == data1536[:offset] + b"\xff" * 512 + data1536[offset+512:], f"Erase verify mismatch at {offset}"
        return res

    def do_restore():
        assert journal.exists(), "No restore_pending.json!"
        ref.require_probe_idle()
        assert not debug(), "Active debug process before restore!"
        cur = snapshot("before_restore_flash")
        assert cur[1536:] == orig[1536:], "Bytes outside Pages 0-2 changed!"
        data = cur[:1536]
        for off in (1024, 512):
            if data[off:off+512] != b"\xff" * 512:
                data = erase_page(off, data)
        assert data[512:] == orig[512:1536], "Pages 1-2 did not restore to blank 0xFF!"
        cold.recovery.RUN, cold.recovery.JOURNAL = run, journal
        cold.recovery.restore(orig, single_tcl)
        print("[RESTORE] Unconditional AES 3-page -> V2C 64 KiB restore & 2/2 baseline DONE.", flush=True)

    if action == "restore":
        do_restore()
        return

    if action == "program":
        if "--authorize-aes-write" not in sys.argv:
            raise PermissionError("REFUSED: --authorize-aes-write required!")
        ref.require_probe_idle()
        assert not debug(), "Active debug process!"
        assert not list(BOARD_RUNS.rglob("restore_pending.json"))
        three_tcl.write_text(multi_tcl, encoding="utf-8")
        single_tcl.write_text(board.flash_tcl(512), encoding="utf-8")
        cold.claim(run / "program_started.json", {"image_sha256": sha256_bytes(img), "backup_sha256": sha256_bytes(orig)})
        hw.run_ocd(run / "live_prefix", 'dump_image "@OUT@/prefix.bin" 0 1536\necho "Q_DONE"')
        assert (run / "live_prefix" / "prefix.bin").read_bytes() == orig[:1536]
        cold.claim(journal, {"image_sha256": sha256_bytes(img), "backup_sha256": sha256_bytes(orig)})
        try:
            assert erase_page(0, orig[:1536]) == b"\xff" * 1536
            assert image.read_bytes() == img
            prog_rb = hw.run_phase(
                run, three_tcl, image, "programmed", "program", 1536,
                sentinel=(0, 0xFFFFFFFF), program_bytes=1536,
            )
            assert prog_rb == img
            full_rb = snapshot("diagnostic_image")
            assert full_rb == img + orig[1536:]
            cold.claim(run / "program_verified.json", {"diagnostic_full_sha256": sha256_bytes(full_rb)})
            print("[PROGRAM] AES-128 RevC 1536 B (Pages 0-2) programmed & full 64 KiB verified cleanly.", flush=True)
        except BaseException:
            if journal.exists():
                do_restore()
            raise
        return

    if action == "sample":
        if "--authorize-aes-sample" not in sys.argv:
            raise PermissionError("REFUSED: --authorize-aes-sample required!")
        assert (run / "program_verified.json").exists() and journal.exists()
        stm32_dir = None
        if "--stm32-dir" in sys.argv:
            stm32_dir = pathlib.Path(sys.argv[sys.argv.index("--stm32-dir") + 1])

        active_stm32 = c2.check_daplink_probe_idle(allow_stlink_stm32=True)
        print(f"[CHECK] DAPLink idle. Concurrent read-only STM32 monitor count: {len(active_stm32)}", flush=True)

        where = run / "cold_raw_sba_v2"
        read_specs = [
            ("MBA", 0x2000F000, 20),
            ("MBB", 0x2000F000, 20),
            ("IMG", 0x00000000, 384),
            ("CIPHER", 0x20004000, 4096),
        ]
        try:
            parsed = sba.run_raw_sba_session(where, read_specs, timeout_sec=360)
            mba = parsed["blocks"]["MBA"]
            mbb = parsed["blocks"]["MBB"]
            img_rb = parsed["blocks"]["IMG"]
            cipher_rb = parsed["blocks"]["CIPHER"]
            (where / "mailbox_a.bin").write_bytes(mba)
            (where / "mailbox_b.bin").write_bytes(mbb)
            (where / "startup_image_1536.bin").write_bytes(img_rb)
            (where / "cipher_16384.bin").write_bytes(cipher_rb)

            res = decode_aes_mailbox(mba, mbb, img_rb, cipher_rb, img, exp)
            res["run_id"] = run.name
            res["candidate_sha256"] = sha256_bytes(img)
            res["mailbox_a_sha256"] = sha256_bytes(mba)
            res["mailbox_b_sha256"] = sha256_bytes(mbb)
            res["startup_image_sha256"] = sha256_bytes(img_rb)
            res["raw_sba_meta"] = {
                "dmstatus_start": parsed["dmstatus_start"],
                "dmstatus_end": parsed["dmstatus_end"],
                "raw_ra": parsed["raw_ra"],
                "dmi_audit": parsed["dmi_audit"],
            }
            res["session_meta"] = parsed["session_meta"]
            (run / "measurement_aes128_revC_raw_sba.json").write_text(
                json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            print(json.dumps(res, indent=2, ensure_ascii=False), flush=True)
        finally:
            if stm32_dir is not None:
                print("[STM32] Holding 2.5s post-debugger-exit before stopping STM32 capture...", flush=True)
                c2.stop_stm32_monitor_if_present(stm32_dir, wait_post_exit_sec=2.5)
            do_restore()
        return

    raise ValueError(f"Unknown action: {action}")


if __name__ == "__main__":
    main()
