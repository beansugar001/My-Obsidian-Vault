#!/usr/bin/env python3
"""One-click full reproduction driver for SEHTAG Paper Table X Round 2."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_x_round2")

STEPS = [
    ("Phase 1: Round 1 Hash & Baseline Audit",          ROOT / "01_论文原文与实验要求核对" / "run_phase1_audit.py"),
    ("Phase 2a: Software Ref Model V2 Self-Test",       ROOT / "04_软件参考模型" / "table_x_ref_model_v2.py"),
    ("Phase 2b: Build Rev5a & Rev5b RTL + Diffs",       ROOT / "05_修订版RTL实验" / "build_rev5_rtl.py"),
    ("Phase 2c: Exp A-E Real-SRAM UAF & GEN_MISMATCH",  ROOT / "06_UAF与代际检查" / "run_phase2_uaf_gen.py"),
    ("Phase 3: Boundary, Wrap & 5-Seed x 1000 Stress",  ROOT / "07_边界与压力测试" / "run_phase3_stress.py"),
    ("Phase 5-8: 3-Stage Latency (20/100/1000) & SV11", ROOT / "08_周期延迟统计" / "run_phase5_6_latency.py"),
    ("Charts: Generate 3 PNG+SVG Figures",              ROOT / "12_最终实验报告" / "generate_table_x_plots.py"),
    ("Phase 9: 16-Point Audit & Negative Mutation",     ROOT / "11_独立复核" / "independent_audit_round2.py"),
    ("Report & Archive: Build MD, SHA-256 & Mirror",    ROOT / "12_最终实验报告" / "build_round2_report_and_archive.py"),
]


def main():
    for title, script in STEPS:
        print(f"\n==================== {title} ====================", flush=True)
        res = subprocess.run([sys.executable, "-B", "-u", str(script)])
        if res.returncode != 0:
            print(f"FAILED at {title} (rc={res.returncode})", file=sys.stderr)
            sys.exit(res.returncode)
    print("\nALL TABLE X ROUND 2 STEPS COMPLETED AND AUDITED PASS.")


if __name__ == "__main__":
    main()
