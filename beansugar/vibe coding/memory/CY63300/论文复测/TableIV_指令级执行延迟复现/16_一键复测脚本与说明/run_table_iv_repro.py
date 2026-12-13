#!/usr/bin/env python3
"""One-click end-to-end reproduction script for SEHTAG Paper Table IV Full-CPU RTL verification.
Runs:
  1. Phase 1: Read-only Repo & Historical SHA-256 verification + V0 baseline
  2. Phase 2: Build Table IV Full-CPU RTL + compile all 5 iverilog binaries
  3. Phase 3-5: Run all 69 Full-CPU Table IV benchmarks (up to 100,000 ops)
  4. Phase 6: Run 15 single-variable studies + 140 repeat-20 runs + Table X regression
  5. Phase 7: Statistical analysis & paper math consistency audit
  6. Phase 8: 13-point independent verification audit
  7. Plots + 8-table final report generation
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency")
IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")


def run_step(title, cmd):
    print(f"\n==================== {title} ====================", flush=True)
    env = os.environ.copy()
    env["PATH"] = str(IVERILOG_BIN) + os.pathsep + str(GCC_BIN) + os.pathsep + env.get("PATH", "")
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        raise SystemExit(f"Step failed ({r.returncode}): {title}")


def compile_5_vvp():
    rtl = ROOT / "06_完整CPU集成" / "rtl"
    tb = ROOT / "06_完整CPU集成" / "tb_table_iv_cpu.v"
    build = ROOT / "build"
    build.mkdir(parents=True, exist_ok=True)
    srcs = [str(p) for p in sorted(rtl.glob("*.v")) if p.name != "defines.v"] + [str(tb)]
    for out_name, defs in [
        ("cpu_base.vvp", ["-DBASE_MODE"]),
        ("cpu_sehtag_wrap.vvp", []),
        ("cpu_sehtag_direct.vvp", ["-DDIRECT"]),
        ("cpu_sehtag_trap.vvp", ["-DTRAP_HANDLER"]),
        ("cpu_sehtag_direct_trap.vvp", ["-DDIRECT", "-DTRAP_HANDLER"]),
    ]:
        run_step(f"Compile {out_name}", [str(IVERILOG_BIN / "iverilog.exe"), "-g2012", "-I", str(rtl)] + defs + ["-o", str(build / out_name)] + srcs)


def main():
    py = sys.executable
    run_step("Phase 1: Env, Repo & Historical SHA-256 Audit + V0 Baseline", [py, "-B", str(ROOT / "01_论文原文与实验要求" / "run_phase1_setup.py")])
    run_step("Phase 2: Build Table IV Full-CPU RTL", [py, "-B", str(ROOT / "06_完整CPU集成" / "build_table_iv_cpu.py")])
    compile_5_vvp()
    run_step("Phase 3-5: Run All 69 Full-CPU Table IV Benchmarks", [py, "-B", "-u", str(ROOT / "05_SEHTAG实验" / "run_table_iv_benchmarks.py")])
    run_step("Phase 6: Run 15 Single-Var + 140 Repeat-20 + Table X Regression", [py, "-B", "-u", str(ROOT / "11_单变量对照实验" / "run_single_var_and_repeats.py")])
    run_step("Phase 7: Math Consistency & Statistics", [py, "-B", str(ROOT / "12_数学一致性与误差分析" / "analyze_table_iv.py")])
    run_step("Phase 8: 13-Point Independent Audit", [py, "-B", str(ROOT / "13_独立复核" / "independent_audit_table_iv.py")])
    run_step("Generate 4 Figures (PNG + SVG)", [py, "-B", str(ROOT / "14_论文对照图表" / "generate_table_iv_plots.py")])
    run_step("Generate Final 8-Table Report", [py, "-B", str(ROOT / "15_最终实验报告" / "generate_final_report.py")])
    print("\nALL TABLE IV REPRODUCTION STEPS COMPLETED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
