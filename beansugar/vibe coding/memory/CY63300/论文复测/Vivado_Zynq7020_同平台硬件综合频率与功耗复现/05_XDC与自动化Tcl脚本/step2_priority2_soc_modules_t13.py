#!/usr/bin/env python3
"""Priority 2 Vivado Zynq-7020 Experiments:
1. Table V Whole-System SoC (soc_top = tinyriscv + RIB + 16KB ROM + 64KB RAM + GPIO):
   - s01_soc_base_clean (top-level 124 IOBs on xc7z020clg400-1)
   - s02_soc_v3         (V3_XIL HAT=256 MC=8)
   - s03_soc_v7         (V7_XIL HAT=256 MC=8)
   (Plus OOC SoC diagnostic if needed; top-level fits xc7z020clg400-1's 125 IOBs cleanly!)
2. Table VI Module Resources:
   - Hierarchical preservation diagnostics (`-flatten_hierarchy none`) for V3 and V7
     (strictly separate from default implementation!)
   - Standalone module Vivado implementations (OOC):
     tcu, seu, ldptr, mcu_memory_security(256), metacache_t4(8), metaindex_only,
     quarantine_only, handler_rev4, bnbcache_orig, hat_mc_combined
3. Table XIII MetaCache Capacity Sweep (4 / 8 / 16 entries, HAT=256 fixed):
   - t13_v3_mc4, t13_v3_mc16 (reusing exact verified c03_v3_xil_h256_m8 for MC=8)
   - t13_v7_mc4, t13_v7_mc16 (reusing exact verified c05_v7_xil_h256_m8 for MC=8)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vivado_flow as vf
from step1_regression_and_priority1 import rtl_list, update_progress

WORK = vf.WORK
ARCHIVE = vf.ARCHIVE


def soc_files(sub: str):
    d = WORK / "rtl" / sub
    files = [p for p in sorted(d.glob("*.v")) if p.name not in ("defines.v", "ram.v", "combined.v")]
    files.append(WORK / "rtl" / "soc" / "soc_top.v")
    return files


def run_table_v_soc():
    print("\n==================== TABLE V: WHOLE-SYSTEM SoC (soc_top, xc7z020clg400-1) ====================", flush=True)
    common_defs = {"CAP": 8, "POL": 4, "PIPE": 0, "FREE_PIPE": 1, "HAT_ENTRIES": 256,
                   "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16}
    specs = [
        ("s01_soc_base_clean", "base_clean", {}),
        ("s02_soc_v3",         "v3_xil",     common_defs),
        ("s03_soc_v7",         "v7_xil",     common_defs),
    ]
    for rid, sub, defs in specs:
        # Use OOC mode so SoC matches full-CPU OOC clock/IO discipline without unplaced IO pin DRC errors
        vf.run_vivado_impl(
            run_id=rid,
            top_module="soc_top",
            rtl_files=soc_files(sub),
            inc_dirs=[WORK / "rtl" / sub, WORK / "rtl" / "soc"],
            archive_dir=ARCHIVE / "09_TableV整系统资源",
            part="xc7z020clg400-1",
            period_ns=10.0,
            ooc_mode=True,
            defines=defs,
            save_dcp=False,
            do_power_50m=True,
            threads=4,
        )
        update_progress(f"Table V 整系统完成 {rid}")


def run_table_vi_modules():
    print("\n==================== TABLE VI: HIERARCHICAL DIAGNOSTICS & STANDALONE MODULES ====================", flush=True)
    common_defs = {"CAP": 8, "POL": 4, "PIPE": 0, "FREE_PIPE": 1, "HAT_ENTRIES": 256,
                   "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16}

    # 1. Preserve-hierarchy diagnostics for V3 & V7 (never replaces default impl!)
    for rid, sub in [("h01_v3_hier_none", "v3_xil"), ("h02_v7_hier_none", "v7_xil")]:
        vf.run_vivado_impl(
            run_id=rid,
            top_module="tinyriscv",
            rtl_files=rtl_list(sub),
            inc_dirs=[WORK / "rtl" / sub],
            archive_dir=ARCHIVE / "10_TableVI模块资源",
            part="xc7z020clg400-1",
            period_ns=10.0,
            ooc_mode=True,
            defines=common_defs,
            flatten_hierarchy="none",
            save_dcp=False,
            do_power_50m=False,
            threads=4,
        )
        update_progress(f"Table VI 分层保持诊断完成 {rid}")

    # 2. Standalone modules
    v3d = WORK / "rtl" / "v3_xil"
    subd = WORK / "rtl" / "submodules"
    mod_specs = [
        ("m01_tcu",             "tcu",                               [v3d / "tcu.v"],                                            [v3d],  {},          False),
        ("m02_seu",             "seu",                               [v3d / "seu.v"],                                            [v3d],  {},          False),
        ("m03_ldptr",           "ldptr",                             [v3d / "ldptr.v"],                                          [v3d],  {},          True),
        ("m04_hat_256_bram",    "mcu_memory_security",               [v3d / "mcu_memory_security.v"],                            [v3d],  common_defs, True),
        ("m05_metacache_8_p4",  "metacache_t4",                      [v3d / "metacache_t4.v"],                                   [v3d],  common_defs, True),
        ("m06_metaindex_only",  "metaindex_only",                    [subd / "metaindex_only.v"],                                [subd], {},          True),
        ("m07_quarantine_only", "quarantine_only",                   [subd / "quarantine_only.v"],                               [subd], {},          True),
        ("m08_handler_rev4",    "memory_security_instruction_handler",[v3d / "memory_security_instruction_handler.v"],           [v3d],  {},          True),
        ("m09_bnbcache_orig",   "bnbcache",                          [v3d / "bnbcache.v"],                                       [v3d],  {},          True),
        ("m10_hat_mc_combined", "hat_mc_combined",                   [v3d / "mcu_memory_security.v", v3d / "metacache_t4.v", v3d / "combined.v"], [v3d], common_defs, True),
    ]
    for rid, top, files, incs, defs, has_clk in mod_specs:
        vf.run_vivado_impl(
            run_id=rid,
            top_module=top,
            rtl_files=files,
            inc_dirs=incs,
            archive_dir=ARCHIVE / "10_TableVI模块资源",
            part="xc7z020clg400-1",
            period_ns=10.0,
            ooc_mode=True,
            defines=defs,
            has_clock=has_clk,
            save_dcp=False,
            do_power_50m=False,
            threads=4,
            timeout_s=600,
        )
        update_progress(f"Table VI 独立模块完成 {rid}")


def run_table_xiii_metacache():
    print("\n==================== TABLE XIII: METACACHE CAPACITY SWEEP (4 / 8 / 16) ====================", flush=True)
    # Note: MC=8 is bit-exact identical to c03_v3_xil_h256_m8 and c05_v7_xil_h256_m8 (verified by SHA-256).
    for arch, sub in [("v3", "v3_xil"), ("v7", "v7_xil")]:
        for cap in (4, 16):
            rid = f"t13_{arch}_mc{cap}"
            defs = {"CAP": cap, "POL": 4, "PIPE": 0, "FREE_PIPE": 1, "HAT_ENTRIES": 256,
                    "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16}
            vf.run_vivado_impl(
                run_id=rid,
                top_module="tinyriscv",
                rtl_files=rtl_list(sub),
                inc_dirs=[WORK / "rtl" / sub],
                archive_dir=ARCHIVE / "14_TableXIII_MetaCache容量",
                part="xc7z020clg400-1",
                period_ns=10.0,
                ooc_mode=True,
                defines=defs,
                save_dcp=False,
                do_power_50m=True,
                threads=4,
            )
            update_progress(f"Table XIII 缓存容量完成 {rid}")


def main():
    run_table_v_soc()
    run_table_vi_modules()
    run_table_xiii_metacache()


if __name__ == "__main__":
    main()
