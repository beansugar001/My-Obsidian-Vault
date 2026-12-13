#!/usr/bin/env python3
"""One-click end-to-end reproduction script for CY63300/SEHTAG HAT Parallel Search Architecture Study."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\hat_parallel_search_repro")


def run_step(title, script_rel):
    print(f"\n==================== {title} ====================", flush=True)
    r = subprocess.run([sys.executable, "-B", "-u", str(ROOT / script_rel)])
    if r.returncode != 0:
        raise SystemExit(f"Failed ({r.returncode}): {title}")


def main():
    run_step("1. Build & Compile V0-V8 Parameterized Wrappers (64/128/256/512)", "02_历史串行基线/build_wrappers_and_test_compile.py")
    run_step("2. 20-Point Functional & 5-Seed Differential Stress (325,000 ops)", "15_随机压力与功能回归/run_functional_and_stress.py")
    run_step("3. Table XII Parallel Sweep (4 Caps x 16 Occ x 8 Layouts x 6 Lookup Trajs)", "13_TableXII容量复测/run_table_xii_parallel_bench.py")
    run_step("4. Full-CPU Integration: Table IV & Table X Parallel Benchmarks", "10_完整CPU集成/build_and_run_fullcpu_parallel.py")
    run_step("5. Quartus II 13.1 Cyclone V 28nm Synthesis + Fit + 100 MHz STA", "14_TableXI资源与时序/run_quartus_2tier_synth.py")
    run_step("6. Physical Execution Time & Error Analysis", "16_单变量误差分析/analyze_parallel_summary.py")
    run_step("7. 15-Point Independent Evidence Audit", "17_独立证据复核/independent_audit_parallel.py")
    run_step("8. Generate 5 Chinese Figures (PNG + SVG)", "18_论文对照图表/generate_parallel_plots.py")
    run_step("9. Generate 9-Table Final Report", "19_最终中文实验报告/generate_parallel_report.py")
    print("\nALL HAT PARALLEL SEARCH REPRODUCTION STEPS COMPLETED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
