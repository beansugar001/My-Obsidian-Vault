#!/usr/bin/env python3
"""Priority 3A Vivado Zynq-7020 Experiments:
1. Fix m10_hat_mc_combined (top_module='combined' in combined.v) for Table VI.
2. Table XI HAT Capacity Sweep (64 / 128 / 256 / 512 entries, MC=8 fixed) on V3_XIL & V7_XIL,
   plus 1 single-variable LUTRAM/distributed HAT diagnostic (t11_v3_h256_dist) to compare BRAM vs LUTRAM!
3. Real Post-Route Netlist SAIF Power Analysis via Vivado xsim + read_saif on BASE, V3, V7 (50 MHz & 100 MHz).
4. Limited Vivado Strategy & Speed-Grade (-2, -3) Single-Variable Controls (after default results are locked!).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vivado_flow as vf
from step1_regression_and_priority1 import rtl_list, update_progress
from step3_priority3_t11_fmax_saif_opt import run_table_xi_hat, run_saif_power, run_strategy_and_speedgrade_opt

WORK = vf.WORK
ARCHIVE = vf.ARCHIVE


def run_m10_combined_fixed():
    v3d = WORK / "rtl" / "v3_xil"
    common_defs = {"CAP": 8, "POL": 4, "PIPE": 0, "FREE_PIPE": 1, "HAT_ENTRIES": 256,
                   "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16}
    vf.run_vivado_impl(
        run_id="m10_hat_mc_combined",
        top_module="combined",
        rtl_files=[v3d / "mcu_memory_security.v", v3d / "metacache_t4.v", v3d / "combined.v"],
        inc_dirs=[v3d],
        archive_dir=ARCHIVE / "10_TableVI模块资源",
        part="xc7z020clg400-1",
        period_ns=10.0,
        ooc_mode=True,
        defines=common_defs,
        has_clock=True,
        save_dcp=False,
        do_power_50m=False,
        threads=4,
        timeout_s=600,
    )
    update_progress("Table VI 独立组合模块完成 m10_hat_mc_combined")


def main():
    run_m10_combined_fixed()
    run_table_xi_hat()
    run_saif_power()
    run_strategy_and_speedgrade_opt()


if __name__ == "__main__":
    main()
