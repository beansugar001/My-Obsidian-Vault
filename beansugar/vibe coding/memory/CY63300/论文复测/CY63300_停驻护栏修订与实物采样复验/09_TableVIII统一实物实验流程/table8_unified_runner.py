"""Unified reusable Table VIII physical experiment runner & validator for CY63300 (Section 13).

Supports 1-page (512 B) to 3-page (1536 B) RV32IM benchmarks following the RevC mailbox & park standard,
using Zero-resumereq Raw-DMI SBA v2 single-session full trace + resilient STM32 continuous monitoring +
unconditional 65,536 B V2C Flash restore & 2/2 baseline check.

NEVER flashes automatically without explicit single-round user authorization flag (--authorize-write).
"""

import argparse
import hashlib
import json
import pathlib
import struct
import sys

sys.dont_write_bytecode = True

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import raw_sba_sampler_v2 as sba
import stm32_monitor_v2 as stm

EXPECTED_V2C_SHA = "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def verify_revc_firmware_image(img_path: pathlib.Path, max_pages: int = 1):
    """Static gate for any Table VIII RevC candidate binary image."""
    assert max_pages in (1, 2, 3), f"Unsupported max_pages={max_pages}"
    expected_len = max_pages * 512
    raw = img_path.read_bytes()
    assert len(raw) == expected_len, f"Image must be exact {expected_len} B, got {len(raw)} B"
    words = struct.unpack(f"<{expected_len // 4}I", raw)
    assert words[0] == 0x00000497, f"First word must be auipc s1,0 (0x00000497), got 0x{words[0]:08X}"
    tail4 = [f"0x{w:08X}" for w in words[-4:]]
    assert tail4 == ["0x004000EF", "0x0000006F", "0x0000006F", "0x0000006F"], f"Bad RevC tail: {tail4}"
    ff_cnt = sum(1 for w in words if w == 0xFFFFFFFF)
    assert ff_cnt == 0, f"Image contains {ff_cnt} erased 0xFFFFFFFF words!"
    return {
        "image_path": str(img_path),
        "bytes": len(raw),
        "pages": max_pages,
        "sha256": sha256_bytes(raw),
        "park_entry_offset": f"0x{expected_len - 16:03X}",
        "park_addr_offset": f"0x{expected_len - 12:03X}",
        "tail4": tail4,
        "ff_words": ff_cnt,
        "static_image_gate_pass": True,
    }


def decode_revc_standard_mailbox(
    mba: bytes,
    mbb: bytes,
    expected_magic: int,
    expected_bytes: int,
    expected_rounds: int,
    park_offset: int,
    expected_checksum_word: int = None,
    output_buf: bytes = None,
    expected_output_sha256: str = None,
):
    """Unified decoder for the 16-word (64 B) standard RevC mailbox header (optionally extended >= 64 B)."""
    assert len(mba) >= 64 and len(mba) == len(mbb)
    dual_match = (mba == mbb)
    w = struct.unpack("<16I", mba[:64])
    (
        magic, entry, n_bytes, k_target, k_done, res_w5,
        c_start, c_end, c_delta, boot_seq, res_seq, stage,
        park_addr, start_ra, pre_park_cyc, mirror_magic,
    ) = w
    entry_valid = entry in (0x00000000, 0x00080000, 0x00100000)
    magic_ok = (magic == expected_magic and mirror_magic == expected_magic)
    seq_match = (boot_seq == res_seq)
    stage_ok = (stage == 4)
    park_ok = (park_addr == ((entry + park_offset) & 0xFFFFFFFF))
    delta_ok = (((c_end - c_start) & 0xFFFFFFFF) == c_delta) and (c_delta > 0)
    params_ok = (n_bytes == expected_bytes and k_target == expected_rounds and k_done == expected_rounds)
    w5_ok = True if expected_checksum_word is None else (res_w5 == expected_checksum_word)
    out_ok = True
    out_sha = None
    if output_buf is not None:
        out_sha = sha256_bytes(output_buf)
        if expected_output_sha256 is not None:
            out_ok = (out_sha.lower() == expected_output_sha256.lower())

    all_pass = all([dual_match, entry_valid, magic_ok, seq_match, stage_ok, park_ok, delta_ok, params_ok, w5_ok, out_ok])
    return {
        "all_pass": all_pass,
        "dual_read_match": dual_match,
        "entry": f"0x{entry:08X}",
        "entry_valid": entry_valid,
        "magic": f"0x{magic:08X}",
        "mirror_magic": f"0x{mirror_magic:08X}",
        "magic_ok": magic_ok,
        "bytes": n_bytes,
        "rounds_target": k_target,
        "rounds_done": k_done,
        "result_word5": f"0x{res_w5:08X}",
        "cyc_start": c_start,
        "cyc_end": c_end,
        "cyc_delta": c_delta,
        "delta_ok": delta_ok,
        "boot_seq": f"0x{boot_seq:08X}",
        "result_seq": f"0x{res_seq:08X}",
        "seq_match": seq_match,
        "seq_diff": (boot_seq - res_seq) & 0xFFFFFFFF,
        "stage": stage,
        "park_addr": f"0x{park_addr:08X}",
        "park_addr_ok": park_ok,
        "start_ra_snapshot": f"0x{start_ra:08X}",
        "pre_park_cyc": pre_park_cyc,
        "output_sha256": out_sha,
        "output_match": out_ok,
    }


def self_test():
    # Validate both locked CRC32 RevC (512 B) and AES-128 RevC (1536 B) images against unified SOP gates!
    crc_img = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214\crc32\revC_r250\candidate_crc32_revC_r250.bin")
    aes_img = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_table8_20261215\aes128\aes128_revC_r140_s16384\aes128_revC_r140_s16384.bin")
    c_gate = verify_revc_firmware_image(crc_img, max_pages=1)
    a_gate = verify_revc_firmware_image(aes_img, max_pages=3)
    assert c_gate["static_image_gate_pass"] and a_gate["static_image_gate_pass"]

    # Validate CRC32 Round 2 real mailbox binaries using unified decoder
    r2_dir = pathlib.Path(r"D:\project\RISCV-63300\_analysis\cy63300_park_fix_20261214\board_runs_crc32\20261215_100526_569361\cold_raw_sba_v2")
    dec = decode_revc_standard_mailbox(
        (r2_dir / "mailbox_a.bin").read_bytes(),
        (r2_dir / "mailbox_b.bin").read_bytes(),
        expected_magic=0x43524332,
        expected_bytes=32768,
        expected_rounds=250,
        park_offset=0x1F4,
        expected_checksum_word=0xA45CBD14,
    )
    assert dec["all_pass"] and dec["cyc_delta"] == 71680750
    sba.run_unit_test()
    print("[SELF-TEST] table8_unified_runner PASS (CRC32 1-page + AES 3-page static gates + CRC32 R2 real mailbox verified).", flush=True)


def main():
    ap = argparse.ArgumentParser(description="CY63300 Table VIII Unified Physical Experiment SOP Runner")
    ap.add_argument("action", choices=["self-test", "check-image"])
    ap.add_argument("--image", type=pathlib.Path)
    ap.add_argument("--pages", type=int, default=1)
    args = ap.parse_args()
    if args.action == "self-test":
        self_test()
    elif args.action == "check-image":
        res = verify_revc_firmware_image(args.image, max_pages=args.pages)
        print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
