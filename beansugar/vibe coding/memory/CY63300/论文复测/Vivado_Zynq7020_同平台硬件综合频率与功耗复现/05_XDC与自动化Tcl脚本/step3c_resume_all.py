#!/usr/bin/env python3
"""Checkpoint-safe continuation script (resumes cleanly without repeating any of the 30 completed Vivado runs):
1. Remaining post-route SAIF power runs (c03_v3_xil_h256_m8, c05_v7_xil_h256_m8; c01_base_clean resumes from ckpt).
2. Single-variable strategy & speed-grade controls (opt01..opt09).
3. Fmax convergence sweep (50 / 75 / 104 / 118 MHz + binary search) for BASE_CLEAN, V3_XIL, V7_XIL.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from step3_priority3_t11_fmax_saif_opt import (
    run_saif_power,
    run_strategy_and_speedgrade_opt,
    run_fmax_convergence_sweep,
)

if __name__ == "__main__":
    run_saif_power()
    run_strategy_and_speedgrade_opt()
    run_fmax_convergence_sweep()
    print("\n=== ALL STEP3C REMAINING RUNS COMPLETE ===", flush=True)
