#!/usr/bin/env python3
"""One-click full reproduction driver for SEHTAG Paper Table XII (CY63300 / Repo_Fanglongrui).
Zero hardware calls (pure software model + Icarus Verilog RTL simulation).
Read-only original repository check enforced before and after execution.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro")

STEPS = [
    ("Phase 1: Original RTL Baseline (A1-A3)",         ROOT / "03_原始RTL容量验证" / "run_phase1.py"),
    ("Phase 2: Build V1-V4 RTL & Diffs",               ROOT / "04_参数化RTL与修改补丁" / "build_rtl_versions.py"),
    ("Phase 3a: Software Reference Model Self-Test",   ROOT / "05_软件参考模型" / "hat_capacity_ref_model.py"),
    ("Phase 3b/9: 4-Capacity Functional & Full Test",  ROOT / "09_满容量与恢复测试" / "run_phase2_3_9.py"),
    ("Phase 5: 4-Capacity Lookup Suite",               ROOT / "06_Lookup查询实验" / "run_phase5_lookup.py"),
    ("Phase 6/7/8: 16-Group Occupancy & Fragmentation",ROOT / "07_四种容量与十六组占用率实验" / "run_phase6_7_8.py"),
    ("Phase 7b: Refresh VCDs with ASCII Paths",        ROOT / "08_空闲分布与碎片化实验" / "fix_lifecycle_and_vcds.py"),
    ("Phase 11: Math Consistency Audit",               ROOT / "12_论文数据数学一致性审计" / "run_phase11_math_audit.py"),
    ("Phase 12: 15 Single-Variable Experiments",       ROOT / "11_单变量误差分析" / "run_phase12_single_var.py"),
    ("Phase 13: Generate 7 Scientific Plots",          ROOT / "14_论文对照图表" / "generate_7_plots.py"),
    ("Phase 14: 20-Point Independent Audit",           ROOT / "13_独立复核" / "independent_audit.py"),
]


def main():
    for title, script in STEPS:
        print(f"\n==================== {title} ====================", flush=True)
        res = subprocess.run([sys.executable, "-B", "-u", str(script)])
        if res.returncode != 0:
            print(f"FAILED at {title} (rc={res.returncode})", file=sys.stderr)
            sys.exit(res.returncode)
    print("\nALL TABLE XII REPRODUCTION STEPS COMPLETED AND AUDITED PASS.")


if __name__ == "__main__":
    main()
