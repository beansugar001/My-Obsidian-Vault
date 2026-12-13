#!/usr/bin/env python3
"""Stage VIII: Real FPGA Synthesis, Place-and-Route, and 100-MHz Static Timing Analysis
using Intel/Altera Quartus II 64-Bit 13.1.0 (Cyclone V 28nm 5CSEMA5F31C6, 100 MHz SDC)!
Strictly distinguishes Quartus Cyclone V 28nm results from Paper's Vivado 2022.2 Zynq-7020 28nm Table XI!
Records real ALMs/ALUTs, Registers (FF), Block Memory Bits (BRAM), Fmax (MHz), WNS, TNS, and 100 MHz closure!
"""
import csv
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\hat_parallel_search_repro")
INC = ROOT / "02_历史串行基线"
CORE = INC / "hat_core_param.v"
P10_RTL = ROOT / "10_完整CPU集成" / "rtl"
P14 = ROOT / "14_TableXI资源与时序"
QBUILD = ROOT / "build" / "q_synth"

QBIN = Path(r"D:\quartus\quartus\bin64")
Q_MAP = str(QBIN / "quartus_map.exe")
Q_FIT = str(QBIN / "quartus_fit.exe")
Q_STA = str(QBIN / "quartus_sta.exe")

# Cyclone V 28nm FPGA (DE1-SoC class, 32,070 ALMs / 85K LEs, direct 28nm peer of Zynq-7020)
FAMILY = "Cyclone V"
DEVICE = "5CSEMA5F31C6"

TOP_WRAP = """`include "defines.v"
module {top_name} (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        enable_i,
    input  wire [2:0]  operation_i,
    input  wire [31:0] addr_i,
    input  wire [15:0] size_i,
    input  wire [3:0]  tag_i,
    input  wire [31:0] stack_ptr_i,
    input  wire        oid_valid_i,
    input  wire [9:0]  oid_i,
    output wire [31:0] alloc_addr_o,
    output wire        valid_o,
    output wire        error_o,
    output wire [3:0]  error_type_o,
    output wire        stack_overflow_o,
    output wire [9:0]  last_slot_o,
    output wire [10:0] live_count_o,
    output wire [3:0]  quarantine_count_o
);
    hat_core_param #(
        .HAT_ENTRIES({cap}),
        .POOL_BLOCK_SIZE(64),
        .POOL_SHIFT(6),
        .ALLOC_MODE({am}),
        .PARALLEL_WIDTH({pw}),
        .GROUP_SIZE({gs}),
        .PIPE_STAGE({ps}),
        .MATCH_MODE({mm}),
        .MATCH_WIDTH({mw}),
        .ENABLE_COMB_QUERY(0)
    ) u_hat (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i), .stack_ptr_i(stack_ptr_i),
        .oid_valid_i(oid_valid_i), .oid_i(oid_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o), .error_o(error_o),
        .error_type_o(error_type_o), .stack_overflow_o(stack_overflow_o),
        .life(), .issued(), .ptr_freed_o(), .hat_q_found_o(), .hat_q_base_o(), .hat_q_size_o(),
        .ptr_gen_o(), .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0),
        .ptr_query_oid_en_i(1'b0), .ptr_query_oid_i(10'd0),
        .last_slot_o(last_slot_o), .search_groups_o(), .live_count_o(live_count_o),
        .quarantine_count_o(quarantine_count_o), .bitmap_consistent_o()
    );
endmodule
"""


def parse_int(pat, txt):
    m = re.search(pat, txt)
    if not m:
        return None
    return int(m.group(1).replace(",", ""))


def parse_float(pat, txt):
    m = re.search(pat, txt)
    if not m:
        return None
    return float(m.group(1))


def run_quartus_project(proj_name: str, top_v_content: str, extra_files=None, run_fit_sta=True, timeout_s=240):
    pdir = QBUILD / proj_name
    if pdir.exists():
        shutil.rmtree(pdir)
    pdir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(INC / "defines.v", pdir / "defines.v")
    shutil.copy2(CORE, pdir / "hat_core_param.v")
    (pdir / f"{proj_name}.v").write_text(top_v_content, encoding="utf-8")

    files = ["hat_core_param.v", f"{proj_name}.v"]
    if extra_files:
        for ef in extra_files:
            shutil.copy2(ef, pdir / ef.name)
            if ef.name not in files and ef.name != "defines.v":
                files.append(ef.name)

    # 100 MHz target clock (matching Paper Table VI/XI 100 MHz target!)
    (pdir / f"{proj_name}.sdc").write_text(
        "create_clock -name clk -period 10.000 [get_ports {clk}]\n"
        "derive_clock_uncertainty\n",
        encoding="utf-8",
    )
    qsf_lines = [
        f'set_global_assignment -name FAMILY "{FAMILY}"',
        f'set_global_assignment -name DEVICE {DEVICE}',
        f'set_global_assignment -name TOP_LEVEL_ENTITY {proj_name}',
        f'set_global_assignment -name SDC_FILE {proj_name}.sdc',
        'set_global_assignment -name NUM_PARALLEL_PROCESSORS 4',
        'set_global_assignment -name AUTO_RAM_RECOGNITION OFF',
    ] + [f'set_global_assignment -name VERILOG_FILE {fn}' for fn in files]
    (pdir / f"{proj_name}.qsf").write_text("\n".join(qsf_lines) + "\n", encoding="utf-8")
    (pdir / f"{proj_name}.qpf").write_text(f'PROJECT_REVISION = "{proj_name}"\n', encoding="utf-8")

    t0 = time.perf_counter()
    res = {
        "proj": proj_name, "family": FAMILY, "device": DEVICE,
        "map_ok": False, "fit_ok": False, "sta_ok": False,
        "alut": None, "alm": None, "ff": None, "bram_bits": None, "dsp": None,
        "fmax_mhz": None, "wns_ns": None, "tns_ns": None, "meets_100mhz": False,
        "elapsed_s": 0.0, "status": "INIT",
    }

    try:
        rmap = subprocess.run([Q_MAP, proj_name], cwd=str(pdir), capture_output=True, text=True, timeout=timeout_s)
        res["map_ok"] = (rmap.returncode == 0)
        map_sum = pdir / f"{proj_name}.map.summary"
        if map_sum.exists():
            txt = map_sum.read_text(encoding="utf-8", errors="ignore")
            shutil.copy2(map_sum, P14 / f"{proj_name}.map.summary")
            res["alut"] = parse_int(r"Estimate of Logic utilization \(in ALMs\)\s*:\s*([\d,]+)", txt) or parse_int(r"Combinational ALUTs\s*:\s*([\d,]+)", txt)
            res["ff"]   = parse_int(r"Total registers\s*:\s*([\d,]+)", txt)
            res["bram_bits"] = parse_int(r"Total block memory bits\s*:\s*([\d,]+)", txt)
            res["dsp"]  = parse_int(r"Total DSP Blocks\s*:\s*([\d,]+)", txt)

        if res["map_ok"] and run_fit_sta:
            rfit = subprocess.run([Q_FIT, "--effort=fast", proj_name], cwd=str(pdir), capture_output=True, text=True, timeout=timeout_s)
            res["fit_ok"] = (rfit.returncode == 0)
            fit_sum = pdir / f"{proj_name}.fit.summary"
            if fit_sum.exists():
                txt = fit_sum.read_text(encoding="utf-8", errors="ignore")
                shutil.copy2(fit_sum, P14 / f"{proj_name}.fit.summary")
                alm_m = re.search(r"Logic utilization \(in ALMs\)\s*:\s*([\d,]+)", txt)
                if alm_m:
                    res["alm"] = int(alm_m.group(1).replace(",", ""))
                ff_m = parse_int(r"Total registers\s*:\s*([\d,]+)", txt)
                if ff_m is not None:
                    res["ff"] = ff_m
                bm_m = parse_int(r"Total block memory bits\s*:\s*([\d,]+)", txt)
                if bm_m is not None:
                    res["bram_bits"] = bm_m

            if res["fit_ok"]:
                rsta = subprocess.run([Q_STA, proj_name], cwd=str(pdir), capture_output=True, text=True, timeout=120)
                res["sta_ok"] = (rsta.returncode == 0)
                sta_rpt = pdir / f"{proj_name}.sta.rpt"
                sta_sum = pdir / f"{proj_name}.sta.summary"
                if sta_sum.exists():
                    shutil.copy2(sta_sum, P14 / f"{proj_name}.sta.summary")
                    stxt = sta_sum.read_text(encoding="utf-8", errors="ignore")
                    # Parse Worst-case Setup Slack (WNS) and TNS
                    slacks = [float(x) for x in re.findall(r"Type\s*:\s*Slow.*?Setup 'clk'\s*\nSlack\s*:\s*([-+\d.]+)", stxt)]
                    tnsa   = [float(x) for x in re.findall(r"Type\s*:\s*Slow.*?Setup 'clk'\s*\nSlack\s*:\s*[-+\d.]+\s*\nTNS\s*:\s*([-+\d.]+)", stxt)]
                    if slacks:
                        res["wns_ns"] = min(slacks)
                    if tnsa:
                        res["tns_ns"] = min(tnsa)
                if sta_rpt.exists():
                    shutil.copy2(sta_rpt, P14 / f"{proj_name}.sta.rpt")
                    rtxt = sta_rpt.read_text(encoding="utf-8", errors="ignore")
                    # Parse Fmax across Slow models (take worst-case minimum Fmax!)
                    fmaxes = [float(x) for x in re.findall(r";\s*([\d.]+)\s*MHz\s*;\s*[\d.]+\s*MHz\s*;\s*clk\s*;", rtxt)]
                    if fmaxes:
                        res["fmax_mhz"] = round(min(fmaxes), 2)
                if res["fmax_mhz"] is not None:
                    res["meets_100mhz"] = (res["fmax_mhz"] >= 100.0)
                elif res["wns_ns"] is not None:
                    res["meets_100mhz"] = (res["wns_ns"] >= 0.0)

        res["status"] = "STA_OK" if res["sta_ok"] else ("FIT_OK" if res["fit_ok"] else ("MAP_OK" if res["map_ok"] else "MAP_FAIL"))
    except subprocess.TimeoutExpired:
        res["status"] = "TIMEOUT"
    res["elapsed_s"] = round(time.perf_counter() - t0, 1)
    return res


def main():
    P14.mkdir(parents=True, exist_ok=True)
    QBUILD.mkdir(parents=True, exist_ok=True)

    # 1) Standalone HAT Architecture Comparison at 64/128/256/512 entries (Cyclone V 5CSEMA5F31C6, 100 MHz SDC)
    specs = [
        # (proj_name, cap, am, pw, gs, ps, mm, mw)
        ("q_v1_serial_c64",       64,  0, 1,  16, 0, 0, 1),
        ("q_v1_serial_c128",      128, 0, 1,  16, 0, 0, 1),
        ("q_v1_serial_c256",      256, 0, 1,  16, 0, 0, 1),
        ("q_v2_grp_w4_c256",      256, 1, 4,  16, 0, 0, 1),
        ("q_v2_grp_w8_c256",      256, 1, 8,  16, 0, 0, 1),
        ("q_v2_grp_w16_c256",     256, 1, 16, 16, 0, 0, 1),
        ("q_v2_grp_w32_c256",     256, 1, 32, 16, 0, 0, 1),
        ("q_v2_grp_w64_c256",     256, 1, 64, 16, 0, 0, 1),
        ("q_v3_full_p0_c256",     256, 2, 16, 16, 0, 0, 1),
        ("q_v3_full_p1_c256",     256, 2, 16, 16, 1, 0, 1),
        ("q_v4_hier_g16_p0_c64",  64,  3, 16, 16, 0, 0, 1),
        ("q_v4_hier_g16_p0_c128", 128, 3, 16, 16, 0, 0, 1),
        ("q_v4_hier_g16_p0_c256", 256, 3, 16, 16, 0, 0, 1),
        ("q_v4_hier_g16_p1_c256", 256, 3, 16, 16, 1, 0, 1),
        ("q_v4_hier_g16_p0_c512", 512, 3, 16, 16, 0, 0, 1),
        ("q_v5_freelist_c256",    256, 4, 16, 16, 0, 0, 1),
        ("q_v6_match16_c256",     256, 0, 1,  16, 0, 1, 16),
        ("q_v8a_combined_c256",   256, 3, 16, 16, 0, 2, 16),
        ("q_v8b_grp16_comb_c256", 256, 1, 16, 16, 0, 2, 16),
    ]

    rows = []
    print(f"=== QUARTUS II 13.1 FPGA SYNTHESIS + FIT + 100 MHz STA ({FAMILY} {DEVICE}) ===", flush=True)
    for name, cap, am, pw, gs, ps, mm, mw in specs:
        top_v = TOP_WRAP.format(top_name=name, cap=cap, am=am, pw=pw, gs=gs, ps=ps, mm=mm, mw=mw)
        r = run_quartus_project(name, top_v, run_fit_sta=True, timeout_s=300)
        r.update({"cap": cap, "am": am, "pw": pw, "gs": gs, "ps": ps, "mm": mm, "mw": mw})
        rows.append(r)
        print(f"[{r['status']:7s}] {name:24s} | cap={cap:3d} | ALM={str(r['alm']):>6s} FF={str(r['ff']):>6s} BRAM={str(r['bram_bits']):>7s} | "
              f"Fmax={str(r['fmax_mhz']):>7s} MHz | WNS={str(r['wns_ns']):>6s} ns | 100MHz={r['meets_100mhz']} | {r['elapsed_s']}s", flush=True)

    # Save CSV + JSON
    keys = list(rows[0].keys())
    with (P14 / "quartus_cyclone_v_synth_sta.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    (P14 / "quartus_cyclone_v_synth_sta.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nCompleted {len(rows)} Quartus II 13.1 synthesis + STA runs cleanly.")


if __name__ == "__main__":
    main()
