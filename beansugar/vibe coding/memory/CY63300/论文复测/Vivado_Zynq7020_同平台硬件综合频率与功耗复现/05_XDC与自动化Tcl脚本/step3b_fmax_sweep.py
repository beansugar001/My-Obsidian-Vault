#!/usr/bin/env python3
"""Priority 3B Vivado Zynq-7020 Experiment:
Full Fmax Convergence Sweep (50 / 75 / 100 / 104 / 118 MHz + binary search)
for BASE_CLEAN, V3_XIL, and V7_XIL on xc7z020clg400-1.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from step3_priority3_t11_fmax_saif_opt import run_fmax_convergence_sweep


if __name__ == "__main__":
    run_fmax_convergence_sweep()
