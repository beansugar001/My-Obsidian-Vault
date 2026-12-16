#!/usr/bin/env python3
"""Phase 4 Functional Regression + Priority 1 Vivado Zynq-7020 Full-CPU Implementations.
1. Runs Icarus Verilog full-CPU functional regression on:
   - base_clean (4 benchmarks)
   - v3, v7 direct migration (4 benchmarks each)
   - v3_xil, v7_xil across HAT_ENTRIES = 64, 128, 256, 512 (proving parameterized HAT works!)
   - v3_xil, v7_xil across CAP = 4, 8, 16 (proving parameterized MetaCache works!)
2. Runs Vivado 2022.2 (xc7z020clg400-1, 100 MHz target, OOC mode) full Synth -> Opt -> Place -> PhysOpt -> Route:
   - c01_base_clean
   - c02_v3_direct (untouched t13 V3)
   - c03_v3_xil_h256_m8 (Xilinx ram_style="block" parameterized HAT=256, MC=8)
   - c04_v7_direct (untouched t13 V7)
   - c05_v7_xil_h256_m8 (Xilinx ram_style="block" parameterized HAT=256, MC=8)
   - c06_orig & c07_orig_on (honest Vivado attempt on raw Repo_Fanglongrui RTL)
3. Updates 00_实时实验进度.md after every run!
"""
import csv
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vivado_flow as vf

WORK = vf.WORK
ARCHIVE = vf.ARCHIVE
T13_FW = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval\fw\build")
T13_TB = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval\tb\tb_reg_vcd.v")
IV_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
IV = str(IV_BIN / "iverilog.exe")
VVP = str(IV_BIN / "vvp.exe")


def update_progress(stage_note: str):
    runs = []
    for p in sorted((WORK / "runs").glob("*/summary.json")):
        try:
            runs.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    d_free = shutil.disk_usage("D:\\").free / 1024**3
    c_free = shutil.disk_usage("C:\\").free / 1024**3
    work_mb = sum(f.stat().st_size for f in WORK.rglob("*") if f.is_file()) / 1024**2
    arch_mb = sum(f.stat().st_size for f in ARCHIVE.rglob("*") if f.is_file()) / 1024**2
    ok_n = sum(1 for r in runs if r.get("status") == "OK")
    fl_n = len(runs) - ok_n

    lines = [
        "# Vivado 2022.2 Zynq-7020 同平台硬件综合、频率与功耗复现 — 实时进度",
        "",
        f"- **最近更新**：{datetime.datetime.now().isoformat(timespec='seconds')}",
        f"- **当前阶段**：{stage_note}",
        f"- **已完成 Vivado 实现数**：`{len(runs)}`（成功 `{ok_n}` / 失败 `{fl_n}`）",
        f"- **空间监控**：`D:` 剩余 `{d_free:.2f} GiB`、`C:` 剩余 `{c_free:.2f} GiB`；工作区 `{work_mb:.1f} MB` / 归档 `{arch_mb:.1f} MB`",
        "",
        "| Run ID | 状态 | 目标 MHz | LUT | FF | BRAM | DSP | Fmax_est (MHz) | WNS (ns) | 100M/目标功耗 (W) | 50M 功耗 (W) | 耗时 (s) |",
        "|---|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in runs:
        u = r.get("util_impl", {})
        t = r.get("timing", {})
        p1 = r.get("power_target", {})
        p5 = r.get("power_50m", {})
        lines.append(
            f"| `{r['run_id']}` | {r['status']} | {t.get('target_mhz','-')} | "
            f"{u.get('slice_luts','-')} | {u.get('slice_regs','-')} | {u.get('bram_tile','-')} | {u.get('dsp','-')} | "
            f"{t.get('fmax_est_mhz','-')} | {t.get('wns_ns','-')} | {p1.get('total_on_chip_w','-')} | {p5.get('total_on_chip_w','-')} | {r.get('elapsed_s','-')} |"
        )
    md = "\n".join(lines) + "\n"
    (ARCHIVE / "00_实时实验进度.md").write_text(md, encoding="utf-8")
    (WORK / "results" / "00_实时实验进度.md").write_text(md, encoding="utf-8")


def run_functional_regression():
    """Verify functional equivalence across BASE_CLEAN, V3, V7, V3_XIL (HAT=64/128/256/512, CAP=4/8/16), V7_XIL."""
    print("\n==================== PHASE 4: RTL FUNCTIONAL REGRESSION ====================", flush=True)
    reg_dir = WORK / "reg"
    arch_reg = ARCHIVE / "04_Xilinx适配与功能回归"
    reg_dir.mkdir(parents=True, exist_ok=True)
    arch_reg.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PATH"] = str(IV_BIN) + os.pathsep + env.get("PATH", "")

    # Regression matrix: (label, rtl_subdir, is_base, cap, hat_entries, workloads)
    matrix = [
        ("base_clean",       "base_clean", True,  None, None, ["crc32", "aes128", "hat_base", "mc_base"]),
        ("v3_direct",        "v3",         False, 8,    256,  ["crc32", "aes128", "hat_sehtag", "mc_sehtag"]),
        ("v7_direct",        "v7",         False, 8,    256,  ["crc32", "aes128", "hat_sehtag", "mc_sehtag"]),
        ("v3_xil_h64_m8",    "v3_xil",     False, 8,    64,   ["crc32", "hat_sehtag", "mc_sehtag"]),
        ("v3_xil_h128_m8",   "v3_xil",     False, 8,    128,  ["crc32", "hat_sehtag", "mc_sehtag"]),
        ("v3_xil_h256_m8",   "v3_xil",     False, 8,    256,  ["crc32", "aes128", "hat_sehtag", "mc_sehtag"]),
        ("v3_xil_h512_m8",   "v3_xil",     False, 8,    512,  ["crc32", "hat_sehtag", "mc_sehtag"]),
        ("v3_xil_h256_m4",   "v3_xil",     False, 4,    256,  ["hat_sehtag", "mc_sehtag"]),
        ("v3_xil_h256_m16",  "v3_xil",     False, 16,   256,  ["hat_sehtag", "mc_sehtag"]),
        ("v7_xil_h64_m8",    "v7_xil",     False, 8,    64,   ["crc32", "hat_sehtag", "mc_sehtag"]),
        ("v7_xil_h128_m8",   "v7_xil",     False, 8,    128,  ["crc32", "hat_sehtag", "mc_sehtag"]),
        ("v7_xil_h256_m8",   "v7_xil",     False, 8,    256,  ["crc32", "aes128", "hat_sehtag", "mc_sehtag"]),
        ("v7_xil_h512_m8",   "v7_xil",     False, 8,    512,  ["crc32", "hat_sehtag", "mc_sehtag"]),
        ("v7_xil_h256_m4",   "v7_xil",     False, 4,    256,  ["hat_sehtag", "mc_sehtag"]),
        ("v7_xil_h256_m16",  "v7_xil",     False, 16,   256,  ["hat_sehtag", "mc_sehtag"]),
    ]

    results = []
    for label, sub, is_base, cap, hat_n, wls in matrix:
        rtl_d = WORK / "rtl" / sub
        vfiles = [str(p) for p in sorted(rtl_d.glob("*.v")) if p.name != "defines.v"]
        defs = ["-I", str(rtl_d)]
        if is_base:
            defs.append("-DNO_FAULT_PORTS")
        else:
            defs.extend([
                f"-DCAP={cap}", "-DPOL=4", "-DPIPE=0", "-DFREE_PIPE=1",
                f"-DHAT_ENTRIES={hat_n}",
                "-DHAT_ALLOC_MODE=3", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16",
            ])
        vvp_out = reg_dir / f"{label}.vvp"
        c = subprocess.run(
            [IV, "-g2012", *defs, "-s", "tb_reg_vcd", "-o", str(vvp_out), str(T13_TB), *vfiles],
            capture_output=True, text=True, env=env, timeout=120,
        )
        assert c.returncode == 0, f"iverilog failed for {label}:\n{c.stdout}\n{c.stderr}"

        for wl in wls:
            rom = T13_FW / f"{wl}.hex"
            r = subprocess.run(
                [VVP, str(vvp_out), f"+ROM={rom}", f"+VER={label}", f"+WL={wl}", "+HALF_NS=10", "+MAXCYC=300000"],
                capture_output=True, text=True, env=env, timeout=180,
            )
            log_p = arch_reg / f"reg_{label}_{wl}.log"
            log_p.write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")
            summ = next((ln.strip() for ln in r.stdout.splitlines() if ln.startswith("REG_SUMMARY")), "")
            ok = ("pass=1" in summ) and ("xz=0" in summ)
            results.append({"label": label, "rtl": sub, "cap": cap, "hat_entries": hat_n, "wl": wl, "pass": ok, "summary": summ})
            print(f"  [{'PASS' if ok else 'FAIL'}] {label:18s} {wl:10s} -> {summ}", flush=True)
            assert ok, f"Functional regression FAILED for {label}/{wl}: {summ}"

    (arch_reg / "functional_regression_summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    with (arch_reg / "functional_regression_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    print(f"[REG DONE] {len(results)}/{len(results)} full-CPU functional regressions ALL PASS!", flush=True)


def rtl_list(sub: str):
    d = WORK / "rtl" / sub
    return [p for p in sorted(d.glob("*.v")) if p.name not in ("defines.v", "ram.v", "rib.v", "combined.v")]


def run_priority1_cores():
    """Priority 1: BASE_CLEAN, V3 (direct & xil), V7 (direct & xil), plus ORIG & ORIG_ON check."""
    print("\n==================== PRIORITY 1: FULL-CPU VIVADO ZYNQ-7020 (100 MHz) ====================", flush=True)
    common_defs = {"CAP": 8, "POL": 4, "PIPE": 0, "FREE_PIPE": 1, "HAT_ENTRIES": 256,
                   "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16}

    specs = [
        ("c01_base_clean",     "base_clean", {},          ARCHIVE / "06_BASE完整CPU", True),
        ("c02_v3_direct",      "v3",         common_defs, ARCHIVE / "07_V3完整CPU",   True),
        ("c03_v3_xil_h256_m8", "v3_xil",     common_defs, ARCHIVE / "07_V3完整CPU",   True),
        ("c04_v7_direct",      "v7",         common_defs, ARCHIVE / "08_V7完整CPU",   True),
        ("c05_v7_xil_h256_m8", "v7_xil",     common_defs, ARCHIVE / "08_V7完整CPU",   True),
    ]
    for rid, sub, defs, adir, wfunc in specs:
        vf.run_vivado_impl(
            run_id=rid,
            top_module="tinyriscv",
            rtl_files=rtl_list(sub),
            inc_dirs=[WORK / "rtl" / sub],
            archive_dir=adir,
            part="xc7z020clg400-1",
            period_ns=10.0,
            ooc_mode=True,
            defines=defs,
            write_funcsim=wfunc,
            save_dcp=True,
            do_power_50m=True,
            threads=4,
        )
        update_progress(f"Priority 1 完成 {rid}")

    # Also test raw Repo_Fanglongrui ORIG & ORIG_ON in Vivado (record honest PASS or exact Vivado error)
    for rid, sub in [("c06_orig", "orig"), ("c07_orig_on", "orig_on")]:
        vf.run_vivado_impl(
            run_id=rid,
            top_module="tinyriscv",
            rtl_files=rtl_list(sub),
            inc_dirs=[WORK / "rtl" / sub],
            archive_dir=ARCHIVE / "03_RTL工程及版本清单",
            part="xc7z020clg400-1",
            period_ns=10.0,
            ooc_mode=True,
            defines={},
            write_funcsim=False,
            save_dcp=False,
            do_power_50m=True,
            threads=4,
            timeout_s=600,
        )
        update_progress(f"原始仓库对照完成 {rid}")


def main():
    run_functional_regression()
    run_priority1_cores()


if __name__ == "__main__":
    main()
