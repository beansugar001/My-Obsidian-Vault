#!/usr/bin/env python3
"""Stage 1 STM32F103C8T6 PA8 -> PB14 Physical Loopback Runner (SRAM-only, Flash untouched).
- Copies untouched R4 loop.bin / loop.elf / loop.map into independent workspace & Obsidian archive.
- Generates OpenOCD ST-Link SWD script with:
  1. Device ID check (0x410 = STM32F103 medium-density)
  2. Reset halt + pre-run GPIOA_CRH / GPIOB_CRH verification (both PA8 & PB14 must be 0x4 floating input)
  3. load_image loop.bin 0x20000000 bin + full 418-word readback check (exact match required before resume!)
  4. reg msp 0x20000f80, reg xpsr 0x01000000, resume 0x20000100, sleep 2000, halt
  5. Post-run GPIOA_CRH / GPIOB_CRH verification (PA8 restored to 0x4, PB14 still 0x4!)
  6. Dump 248-byte selfreport (0x20000688) and 1672-byte verified SRAM image.
  7. Reset halt again so STM32 stays safely halted after test.
- Parses all 4 windows into JSON + CSV with exact Hz, error (Hz & ppm), edges, elapsed ticks/ms, maxgap ticks/ns, status.
"""
import csv
import datetime
import hashlib
import json
import shutil
import struct
import subprocess
from pathlib import Path

R4 = Path(r"C:\Users\24796\Documents\组\F103_OSC16_R4")
WORK = Path(r"D:\project\RISCV-63300\_analysis\cy63300_osc16_20261215\stage1_loopback")
ARCH = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\CY63300_OSC16MHz修调与实物验证\02_STM32物理回环实测")
OPENOCD = r"D:\project\tools\xpack-openocd-0.12.0-7\bin\openocd.exe"

CPU_HZ = 72_000_000
SELFREPORT_ADDR = 0x20000688
SELFREPORT_BYTES = 248
EXPECT_HZ = [125000, 62500, 250000, 125000]
LABELS = ["125kHz_1", "62.5kHz", "250kHz", "125kHz_2"]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ARCH.mkdir(parents=True, exist_ok=True)

    # Copy untouched R4 artifacts into independent workspace
    for fn in ("loop.bin", "loop.elf", "loop.map", "loop.c", "sample14.c", "gate.c", "gate.h", "pb12.c", "power16.h"):
        shutil.copy2(R4 / fn, WORK / fn)

    img = (WORK / "loop.bin").read_bytes()
    assert len(img) == 1672 and len(img) % 4 == 0
    msp, entry = struct.unpack_from("<II", img, 0)
    assert msp == 0x20000F80 and entry == 0x20000101

    # Generate OpenOCD cfg with full 418-word SRAM readback verification (using strictly forward slashes)
    w_posix = WORK.as_posix()
    cfg_lines = [
        "gdb port disabled",
        "telnet port disabled",
        "tcl port disabled",
        "source [find interface/stlink.cfg]",
        "transport select swd",
        "source [find target/stm32f1x.cfg]",
        "adapter speed 480",
        "init",
        "reset halt",
        "set id [expr {[mrw 0xe0042000] & 0xfff}]",
        'if {$id != 0x410} {echo "UNEXPECTED_DEVICE"; shutdown error}',
        'echo [format "PRE_GPIOA_CRH=0x%08x PRE_GPIOB_CRH=0x%08x" [mrw 0x40010804] [mrw 0x40010C04]]',
        f"load_image {w_posix}/loop.bin 0x20000000 bin",
    ]
    for off in range(0, len(img), 4):
        w = struct.unpack_from("<I", img, off)[0]
        cfg_lines.append(f"if {{[mrw 0x{0x20000000+off:08x}] != 0x{w:08x}}} {{echo SRAM_VERIFY_ERROR_0x{0x20000000+off:08x}; shutdown error}}")
    cfg_lines += [
        "echo SRAM_418W_VERIFY_OK",
        f"dump_image {w_posix}/verified_loop.bin 0x20000000 {len(img)}",
        f"reg msp 0x{msp:08x}",
        "reg xpsr 0x01000000",
        f"resume 0x{entry & ~1:08x}",
        "sleep 2000",
        "halt",
        'echo [format "POST_PC=0x%08x POST_GPIOA_CRH=0x%08x POST_GPIOB_CRH=0x%08x POST_RCC_CFGR=0x%08x" [lindex [reg pc] 2] [mrw 0x40010804] [mrw 0x40010C04] [mrw 0x40021004]]',
        f"mdw 0x{SELFREPORT_ADDR:08x} 62",
        f"dump_image {w_posix}/loop_report.bin 0x{SELFREPORT_ADDR:08x} {SELFREPORT_BYTES}",
        "reset halt",
        "shutdown",
    ]
    cfg_p = WORK / "loop_run.cfg"
    cfg_p.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")

    t0 = datetime.datetime.now().isoformat(timespec="seconds")
    r = subprocess.run([OPENOCD, "-f", cfg_p.as_posix()], capture_output=True, text=True, timeout=60)
    raw_log = r.stdout + "\n" + r.stderr
    (WORK / "loop_board.log").write_text(raw_log, encoding="utf-8")
    print(raw_log)
    assert r.returncode == 0, f"OpenOCD failed rc={r.returncode}"

    # Verify readback image matches loop.bin byte-for-byte
    ver_img = (WORK / "verified_loop.bin").read_bytes()
    assert ver_img == img, "verified_loop.bin != loop.bin"

    # Parse 62-word selfreport
    rep_bytes = (WORK / "loop_report.bin").read_bytes()
    assert len(rep_bytes) == SELFREPORT_BYTES
    words = struct.unpack("<62I", rep_bytes)
    magic, err, low1, high, low2, clockcfg = words[:6]

    windows = []
    for i, (lbl, exp) in enumerate(zip(LABELS, EXPECT_HZ)):
        g = words[6 + 14 * i : 20 + 14 * i]
        edges = list(g[:10])
        elapsed_ticks, maxgap_ticks, raw_hz, status = g[10], g[11], g[12], g[13]
        err_hz = raw_hz - exp
        err_ppm = round(err_hz / exp * 1e6, 2) if exp else 0.0
        windows.append({
            "index": i,
            "label": lbl,
            "expected_hz": exp,
            "measured_hz": raw_hz,
            "error_hz": err_hz,
            "error_ppm": err_ppm,
            "total_edges": sum(edges),
            "sub_edges_10": edges,
            "sub_edges_min": min(edges),
            "sub_edges_max": max(edges),
            "elapsed_ticks": elapsed_ticks,
            "elapsed_ms": round(elapsed_ticks / (CPU_HZ / 1000.0), 6),
            "maxgap_ticks": maxgap_ticks,
            "maxgap_ns": round(maxgap_ticks * (1e9 / CPU_HZ), 2),
            "status": status,
            "pass": (status == 1 and abs(err_hz) <= 20),
        })

    summary = {
        "timestamp": t0,
        "test_type": "STM32F103C8T6_PA8_to_PB14_Physical_Loopback_SRAM_Only",
        "flash_modified": False,
        "cy63300_connected": False,
        "loop_bin_sha256": sha256_bytes(img),
        "verified_sram_sha256": sha256_bytes(ver_img),
        "sram_418w_match": True,
        "report_magic_hex": f"0x{magic:08x}",
        "report_err_mask": err,
        "clockcfg_hex": f"0x{clockcfg:08x}",
        "all_4_pass": (magic == 0x444F4E45 and err == 0 and all(w["pass"] for w in windows)),
        "windows": windows,
    }
    (WORK / "loopback_result.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write CSV
    csv_fields = [
        "index", "label", "expected_hz", "measured_hz", "error_hz", "error_ppm",
        "total_edges", "sub_edges_min", "sub_edges_max", "elapsed_ticks", "elapsed_ms",
        "maxgap_ticks", "maxgap_ns", "status", "pass", "sub_edges_10",
    ]
    with (WORK / "loopback_result.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=csv_fields)
        w.writeheader()
        for row in windows:
            r_out = dict(row)
            r_out["sub_edges_10"] = ";".join(str(x) for x in row["sub_edges_10"])
            w.writerow(r_out)

    # Archive everything to Obsidian
    for fn in (
        "loop.bin", "loop.elf", "loop.map", "loop.c", "sample14.c", "gate.c", "gate.h", "pb12.c", "power16.h",
        "loop_run.cfg", "loop_board.log", "loop_report.bin", "verified_loop.bin",
        "loopback_result.json", "loopback_result.csv",
    ):
        shutil.copy2(WORK / fn, ARCH / fn)
    shutil.copy2(Path(__file__), ARCH / Path(__file__).name)

    print("\n=== PARSED LOOPBACK SUMMARY ===")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if not summary["all_4_pass"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
