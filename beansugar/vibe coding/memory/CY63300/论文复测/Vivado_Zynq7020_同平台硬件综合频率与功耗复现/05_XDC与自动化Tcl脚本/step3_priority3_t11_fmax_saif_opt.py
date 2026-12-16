#!/usr/bin/env python3
"""Priority 3 Vivado Zynq-7020 Experiments:
1. Table XI HAT Capacity Sweep (64 / 128 / 256 / 512 entries, MC=8 fixed) on V3_XIL & V7_XIL.
   (256-entry exact config reuses verified c03_v3_xil_h256_m8 / c05_v7_xil_h256_m8.)
2. Fmax Convergence Verification Sweep (50 / 75 / 100 / 104 / 118 MHz + binary search)
   for BASE_CLEAN, V3_XIL, and V7_XIL on xc7z020clg400-1.
3. Real Post-Route Functional Netlist SAIF Power Analysis via Vivado xsim (xvlog/xelab/xsim)
   on c01_base_clean, c03_v3_xil_h256_m8, c05_v7_xil_h256_m8 (at both 50 MHz and 100 MHz!).
4. Limited Single-Variable Implementation Strategy Optimization + Speed-Grade (-2, -3) Controls
   on V7_XIL (and BASE_CLEAN / V3_XIL) — strictly after all default results are locked!
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vivado_flow as vf
from step1_regression_and_priority1 import rtl_list, update_progress

WORK = vf.WORK
ARCHIVE = vf.ARCHIVE
XBIN = Path(r"D:\Xilinx\Vivado\2022.2\bin")
T13_FW = Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval\fw\build")


def run_table_xi_hat():
    print("\n==================== TABLE XI: HAT CAPACITY SWEEP (64 / 128 / 256 / 512) ====================", flush=True)
    for arch, sub in [("v3", "v3_xil"), ("v7", "v7_xil")]:
        for h_n in (64, 128, 512):
            rid = f"t11_{arch}_h{h_n}"
            defs = {"CAP": 8, "POL": 4, "PIPE": 0, "FREE_PIPE": 1, "HAT_ENTRIES": h_n,
                    "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16}
            vf.run_vivado_impl(
                run_id=rid,
                top_module="tinyriscv",
                rtl_files=rtl_list(sub),
                inc_dirs=[WORK / "rtl" / sub],
                archive_dir=ARCHIVE / "13_TableXI_HAT容量",
                part="xc7z020clg400-1",
                period_ns=10.0,
                ooc_mode=True,
                defines=defs,
                save_dcp=False,
                do_power_50m=True,
                threads=4,
            )
            update_progress(f"Table XI HAT 容量完成 {rid}")


def run_fmax_convergence_sweep():
    print("\n==================== PHASE 7B: FMAX CONVERGENCE SWEEP (50/75/100/104/118 MHz + BINARY SEARCH) ====================", flush=True)
    common_defs = {"CAP": 8, "POL": 4, "PIPE": 0, "FREE_PIPE": 1, "HAT_ENTRIES": 256,
                   "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16}
    targets = [
        ("base_clean", "base_clean", {},          "c01_base_clean"),
        ("v3",         "v3_xil",     common_defs, "c03_v3_xil_h256_m8"),
        ("v7",         "v7_xil",     common_defs, "c05_v7_xil_h256_m8"),
    ]
    sweep_summary = {}
    for label, sub, defs, ref_100_id in targets:
        # Read existing 100 MHz result first
        ref_100 = json.loads((WORK / "runs" / ref_100_id / "summary.json").read_text(encoding="utf-8"))
        pts = {100.0: ref_100}
        # Test fixed grid points: 50, 75, 104, 118 (skip 100 since already run)
        for mhz in (50.0, 75.0, 104.0, 118.0):
            # Optimization: if 100 MHz already failed badly (WNS < -1.5 ns), still test 50 & 75, and test 104 for completeness; skip 118 only if 104 failed badly? No, test all 4 requested grid points honestly!
            period = round(1000.0 / mhz, 4)
            rid = f"fmax_{label}_{int(mhz)}m"
            res = vf.run_vivado_impl(
                run_id=rid,
                top_module="tinyriscv",
                rtl_files=rtl_list(sub),
                inc_dirs=[WORK / "rtl" / sub],
                archive_dir=ARCHIVE / "16_最高频率与实现策略优化",
                part="xc7z020clg400-1",
                period_ns=period,
                ooc_mode=True,
                defines=defs,
                save_dcp=False,
                do_power_50m=False,
                threads=4,
            )
            pts[mhz] = res
            update_progress(f"Fmax 扫频完成 {rid}")

        # Binary search (3 steps) between highest passing MHz and lowest failing MHz!
        passing = [m for m, r in pts.items() if r.get("status") == "OK" and r.get("timing", {}).get("setup_met") and r.get("timing", {}).get("hold_met")]
        failing = [m for m, r in pts.items() if r.get("status") == "OK" and not (r.get("timing", {}).get("setup_met") and r.get("timing", {}).get("hold_met"))]
        lo = max(passing) if passing else 30.0
        hi = min([m for m in failing if m > lo]) if any(m > lo for m in failing) else (lo + 25.0)
        for step in range(3):
            mid = round((lo + hi) / 2.0, 1)
            if abs(hi - lo) < 2.0 or mid in pts:
                break
            period = round(1000.0 / mid, 4)
            rid = f"fmax_{label}_bs{step+1}_{str(mid).replace('.', 'p')}m"
            res = vf.run_vivado_impl(
                run_id=rid,
                top_module="tinyriscv",
                rtl_files=rtl_list(sub),
                inc_dirs=[WORK / "rtl" / sub],
                archive_dir=ARCHIVE / "16_最高频率与实现策略优化",
                part="xc7z020clg400-1",
                period_ns=period,
                ooc_mode=True,
                defines=defs,
                save_dcp=False,
                do_power_50m=False,
                threads=4,
            )
            pts[mid] = res
            update_progress(f"Fmax 二分完成 {rid}")
            if res.get("status") == "OK" and res.get("timing", {}).get("setup_met") and res.get("timing", {}).get("hold_met"):
                lo = mid
            else:
                hi = mid
        sweep_summary[label] = {
            "highest_converged_mhz": lo,
            "lowest_failed_mhz": hi,
            "points": {str(k): {
                "run_id": v["run_id"],
                "wns_ns": v["timing"].get("wns_ns"),
                "whs_ns": v["timing"].get("whs_ns"),
                "fmax_est_mhz": v["timing"].get("fmax_est_mhz"),
                "setup_met": v["timing"].get("setup_met"),
            } for k, v in sorted(pts.items())},
        }
    (ARCHIVE / "16_最高频率与实现策略优化" / "fmax_convergence_summary.json").write_text(
        json.dumps(sweep_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def run_strategy_and_speedgrade_opt():
    print("\n==================== PHASE 12: VIVADO STRATEGY & SPEED-GRADE SINGLE-VARIABLE CONTROLS ====================", flush=True)
    common_defs = {"CAP": 8, "POL": 4, "PIPE": 0, "FREE_PIPE": 1, "HAT_ENTRIES": 256,
                   "HAT_ALLOC_MODE": 3, "HAT_MATCH_MODE": 2, "HAT_MATCH_WIDTH": 16}

    # Strictly single-variable experiments on V7_XIL (and BASE_CLEAN/V3_XIL speed grade checks)
    opt_specs = [
        # 1. Synth directive only
        ("opt01_v7_synth_perf",   "v7_xil", common_defs, "xc7z020clg400-1", "-directive PerformanceOptimized", "Default", "Default", "Default", "Default"),
        # 2. Synth area directive only (check LUT vs Fmax trade-off)
        ("opt02_v7_synth_area",   "v7_xil", common_defs, "xc7z020clg400-1", "-directive AreaOptimized_high", "Default", "Default", "Default", "Default"),
        # 3. P&R Explore directives only (default synth)
        ("opt03_v7_pnr_explore",  "v7_xil", common_defs, "xc7z020clg400-1", "", "Explore", "ExtraNetDelay_high", "AggressiveExplore", "AggressiveExplore"),
        # 4. Combined PerfOptimized synth + Explore P&R
        ("opt04_v7_full_perf",    "v7_xil", common_defs, "xc7z020clg400-1", "-directive PerformanceOptimized", "Explore", "ExtraNetDelay_high", "AggressiveExplore", "AggressiveExplore"),
        # 5. Speed-grade sensitivity controls (-2 and -3, default strategy, explicitly labeled as sensitivity!)
        ("opt05_v7_speed2",       "v7_xil", common_defs, "xc7z020clg400-2", "", "Default", "Default", "Default", "Default"),
        ("opt06_v7_speed3",       "v7_xil", common_defs, "xc7z020clg400-3", "", "Default", "Default", "Default", "Default"),
        ("opt07_v3_speed2",       "v3_xil", common_defs, "xc7z020clg400-2", "", "Default", "Default", "Default", "Default"),
        ("opt08_base_speed2",     "base_clean", {},      "xc7z020clg400-2", "", "Default", "Default", "Default", "Default"),
        ("opt09_base_full_perf",  "base_clean", {},      "xc7z020clg400-1", "-directive PerformanceOptimized", "Explore", "ExtraNetDelay_high", "AggressiveExplore", "AggressiveExplore"),
    ]
    for rid, sub, defs, part, sargs, od, pd, phd, rd in opt_specs:
        vf.run_vivado_impl(
            run_id=rid,
            top_module="tinyriscv",
            rtl_files=rtl_list(sub),
            inc_dirs=[WORK / "rtl" / sub],
            archive_dir=ARCHIVE / "16_最高频率与实现策略优化",
            part=part,
            period_ns=10.0,
            ooc_mode=True,
            defines=defs,
            synth_args=sargs,
            opt_directive=od,
            place_directive=pd,
            phys_opt_directive=phd,
            route_directive=rd,
            save_dcp=False,
            do_power_50m=False,
            threads=4,
        )
        update_progress(f"实现策略/速度档对照完成 {rid}")


SAIF_TB_V = r'''`timescale 1ns/1ps
module tb_xsim_saif;
    localparam integer HALF_NS = HALF_NS_PLACEHOLDER;
    reg clk = 1'b0;
    reg rst = 1'b0;
    always #(HALF_NS) clk = ~clk;

    wire [31:0] m0_addr, m0_wdata, m0_rdata, m1_addr, m1_rdata;
    wire        m0_req, m0_we, m0_tag_we, rib_hold;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    wire [31:0] s0_addr, s0_wdata, s0_rdata, s1_addr, s1_wdata, s2_addr, s2_wdata, s2_rdata;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s0_we, s1_we, s1_tag_we, s2_we, s3_we, s4_we, s5_we, s6_we, s6_clr;
    wire [3:0]  s1_tag_o;

    reg [31:0] rom [0:8191];
    assign s0_rdata = rom[s0_addr[14:2]];

    reg [31:0] ram_mem [0:16383];
    integer i;
    initial begin
        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        for (i = 0; i < 16384; i = i + 1) ram_mem[i] = 32'h0;
        $readmemh("ROM_HEX_PLACEHOLDER", rom);
    end
    always @(posedge clk) begin
        if (s2_we) ram_mem[s2_addr[15:2]] <= s2_wdata;
    end
    assign s2_rdata = rst ? ram_mem[s2_addr[15:2]] : 32'h0;

    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(32'h0), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(4'h0), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(32'h0), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(32'h0), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(32'h0), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold),
        .s6_addr_o(s6_addr), .s6_data_o(s6_wdata), .s6_data_i(32'h0), .s6_we_o(s6_we),
        .s6_clear_o(s6_clr), .s6_ptr_id_o(s6_pid)
    );

    tinyriscv dut (
        FAULT_PORTS_PLACEHOLDER
        .clk(clk), .rst(rst),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

    integer cyc, faults;
    reg [31:0] res_val, extra_val;
    initial begin
        res_val = 32'h0; extra_val = 32'h0; faults = 0;
        rst = 1'b0;
        repeat (5) @(negedge clk);
        rst = 1'b1;
        for (cyc = 1; cyc <= 20000; cyc = cyc + 1) begin
            @(posedge clk); #1;
            if (fault_o === 1'b1) faults = faults + 1;
            if (s3_we === 1'b1) begin
                if (s3_addr[7:0] == 8'h04) res_val <= s3_wdata;
                else if (s3_addr[7:0] == 8'h08) extra_val <= s3_wdata;
                else if (s3_addr[7:0] == 8'h00 && (s3_wdata == 32'h10 || s3_wdata == 32'hDEAD)) begin
                    $display("SAIF_SIM_DONE pass=%0d res=0x%08x csr_cyc=%0d total_cyc=%0d faults=%0d half_ns=%0d",
                             (s3_wdata == 32'h10 ? 1 : 0), res_val, extra_val, cyc, faults, HALF_NS);
                    $finish;
                end
            end
        end
        $display("SAIF_SIM_TIMEOUT cyc=%0d pc=0x%08x res=0x%08x faults=%0d half_ns=%0d", cyc, m1_addr, res_val, faults, HALF_NS);
        $finish;
    end
endmodule
'''


def _extract_saif_coverage(plog_txt: str, rpt_path: Path) -> dict:
    """Extract SAIF read_saif mapping and power report confidence/coverage details."""
    info = {"log_lines": [], "report_lines": []}
    for ln in plog_txt.splitlines():
        low = ln.lower()
        if any(k in low for k in ("read_saif", "annotated", "matched", "power 33-", "saif", "error")):
            if not ln.startswith("#"):
                info["log_lines"].append(ln.strip())
    info["log_lines"] = info["log_lines"][:30]
    m = re.search(r"Design nets matched\s*=\s*(\d+)\s+of\s+(\d+)", plog_txt, re.I)
    if m:
        matched, total = int(m.group(1)), int(m.group(2))
        info["nets_matched"] = matched
        info["nets_total"] = total
        info["nets_matched_pct"] = round(100.0 * matched / total, 2) if total else 0.0
    if rpt_path.exists():
        rtxt = rpt_path.read_text(encoding="utf-8", errors="ignore")
        for ln in rtxt.splitlines():
            low = ln.lower()
            if any(k in low for k in ("confidence", "simulation", "saif", "activity", "user specified")):
                info["report_lines"].append(ln.strip())
    info["report_lines"] = info["report_lines"][:20]
    return info


def _run_one_freq_saif(sdir: Path, dcp: Path, funcsim: Path, rib_v: Path, inc_d: Path, glbl_v: Path,
                       rom_hex: Path, is_base: bool, freq_mhz: int, env: dict) -> dict:
    """Compile & run xsim at exact target frequency (50MHz->half=10ns or 100MHz->half=5ns),
    verify post-route functional PASS & SAIF validity, then read_saif + report_power at the SAME frequency."""
    half_ns = 10 if freq_mhz == 50 else 5
    period_ns = 20.0 if freq_mhz == 50 else 10.0
    fdir = sdir / f"f{freq_mhz}m"
    fdir.mkdir(parents=True, exist_ok=True)
    saif_name = f"activity_{freq_mhz}m.saif"
    saif_file = fdir / saif_name
    rpt_path = fdir / f"power_saif_{freq_mhz}m.rpt"
    if saif_file.exists():
        saif_file.unlink()

    fault_ports = "" if is_base else ".fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),"
    tb_src = (
        SAIF_TB_V
        .replace("HALF_NS_PLACEHOLDER", str(half_ns))
        .replace("ROM_HEX_PLACEHOLDER", vf.tcl_posix(rom_hex))
        .replace("FAULT_PORTS_PLACEHOLDER", fault_ports)
    )
    if is_base:
        tb_src = tb_src.replace("wire        fault_o;", "wire        fault_o = 1'b0;")
    (fdir / "tb_xsim_saif.v").write_text(tb_src, encoding="utf-8")

    # 1. xvlog
    rc1, to1, txt1 = vf.run_cmd_safe(
        [str(XBIN / "xvlog.bat"), "-i", vf.tcl_posix(inc_d),
         vf.tcl_posix(glbl_v), vf.tcl_posix(rib_v), vf.tcl_posix(funcsim), "tb_xsim_saif.v"],
        cwd=fdir, env=env, stdout_log=fdir / "xvlog_run.log", timeout_s=300,
    )
    if to1 or rc1 != 0 or "ERROR:" in txt1:
        return {"status": "XVLOG_FAIL", "freq_mhz": freq_mhz, "rc": rc1, "timeout": to1}

    # 2. xelab
    rc2, to2, txt2 = vf.run_cmd_safe(
        [str(XBIN / "xelab.bat"), "-debug", "typical",
         "-L", "unisims_ver", "-L", "unimacro_ver",
         "work.tb_xsim_saif", "work.glbl", "-s", "sim_saif"],
        cwd=fdir, env=env, stdout_log=fdir / "xelab_run.log", timeout_s=300,
    )
    if to2 or rc2 != 0 or "ERROR:" in txt2:
        return {"status": "XELAB_FAIL", "freq_mhz": freq_mhz, "rc": rc2, "timeout": to2}

    # 3. xsim (strictly relative Tcl filename and relative SAIF filename — zero backslashes!)
    reset_ns = 6 * 2 * half_ns  # skip 6 reset cycles before SAIF capture
    (fdir / "run_xsim.tcl").write_text(
        f"run {reset_ns}ns\n"
        f'open_saif "{saif_name}"\n'
        "log_saif [get_objects -r /tb_xsim_saif/dut/*]\n"
        "run all\n"
        "close_saif\n"
        "quit\n",
        encoding="utf-8",
    )
    rc3, to3, txt3 = vf.run_cmd_safe(
        [str(XBIN / "xsim.bat"), "sim_saif", "-tclbatch", "run_xsim.tcl", "-log", "xsim.log"],
        cwd=fdir, env=env, stdout_log=fdir / "xsim_stdout.log", timeout_s=420,
    )
    xsim_log_txt = (fdir / "xsim.log").read_text(encoding="utf-8", errors="ignore") if (fdir / "xsim.log").exists() else txt3
    sim_line = next((ln.strip() for ln in (txt3 + "\n" + xsim_log_txt).splitlines() if ln.strip().startswith("SAIF_SIM_")), "")
    saif_size = saif_file.stat().st_size if saif_file.exists() else 0
    saif_valid = saif_size > 200 and "(SAIFILE" in saif_file.read_text(encoding="utf-8", errors="ignore")[:512] if saif_file.exists() else False
    tcl_err = ("couldn't read file" in xsim_log_txt.lower()) or ("ERROR:" in txt3)
    if to3 or rc3 != 0 or tcl_err or not saif_valid:
        return {"status": "XSIM_FAIL", "freq_mhz": freq_mhz, "rc": rc3, "timeout": to3, "saif_bytes": saif_size, "sim_line": sim_line}

    # 4. Vivado read_saif + report_power (set matching clock period BEFORE read_saif -> zero Power 33-334 mismatch!)
    (fdir / "run_saif_power.tcl").write_text(
        "set_param general.maxThreads 4\n"
        f'open_checkpoint "{vf.tcl_posix(dcp)}"\n'
        f"create_clock -name clk -period {period_ns:.4f} [get_ports clk]\n"
        f'read_saif -strip_path tb_xsim_saif/dut "{vf.tcl_posix(saif_file)}"\n'
        f'report_power -file "{vf.tcl_posix(rpt_path)}"\n'
        'puts "=== SAIF_POWER_DONE ==="\n'
        "exit\n",
        encoding="utf-8",
    )
    rc4, to4, txt4 = vf.run_cmd_safe(
        [vf.VIVADO_BAT, "-mode", "batch", "-nojournal", "-log", "saif_power.log", "-source", "run_saif_power.tcl"],
        cwd=fdir, env=env, stdout_log=fdir / "saif_power_stdout.log", timeout_s=300,
    )
    plog_txt = (fdir / "saif_power.log").read_text(encoding="utf-8", errors="ignore") if (fdir / "saif_power.log").exists() else txt4
    cov = _extract_saif_coverage(plog_txt, rpt_path)
    pw = vf.parse_power(rpt_path)
    ok = (not to4) and (rc4 == 0) and ("=== SAIF_POWER_DONE ===" in txt4) and bool(pw.get("total_on_chip_w"))
    return {
        "status": "OK" if ok else "POW_FAIL",
        "freq_mhz": freq_mhz,
        "period_ns": period_ns,
        "rc_xsim": rc3,
        "rc_power": rc4,
        "sim_line": sim_line,
        "funcsim_pass": ("pass=1" in sim_line),
        "saif_bytes": saif_size,
        "saif_valid": saif_valid,
        "power": pw,
        "coverage": cov,
        "rpt_path": str(rpt_path),
        "xsim_log": str(fdir / "xsim.log"),
        "power_log": str(fdir / "saif_power.log"),
    }


def run_saif_power(only_run_ids: set[str] | None = None, force: bool = False):
    """Generate post-route functional netlist SAIF via Vivado xsim at exact 50 MHz and 100 MHz,
    verify gate-level PASS & net annotation coverage, then run Vivado read_saif + report_power."""
    print("\n==================== PHASE 8B: VIVADO POST-ROUTE NETLIST SAIF POWER ANALYSIS ====================", flush=True)
    saif_root = WORK / "saif"
    arch_pow = ARCHIVE / "12_TableVI功耗"
    arch_pow.mkdir(parents=True, exist_ok=True)
    glbl_v = Path(r"D:\Xilinx\Vivado\2022.2\data\verilog\src\glbl.v")

    specs = [
        ("c01_base_clean",     "base_clean", True,  T13_FW / "mc_base.hex",   "mc_base"),
        ("c03_v3_xil_h256_m8", "v3_xil",     False, T13_FW / "mc_sehtag.hex", "mc_sehtag"),
        ("c05_v7_xil_h256_m8", "v7_xil",     False, T13_FW / "mc_sehtag.hex", "mc_sehtag"),
    ]
    saif_results = []
    env = os.environ.copy()
    env["TEMP"] = str(WORK / "tmp")
    env["TMP"] = str(WORK / "tmp")

    for rid, sub, is_base, rom_hex, wl_name in specs:
        sdir = saif_root / f"{rid}_{wl_name}"
        item_ckpt = sdir / "saif_item_v2.json"
        if only_run_ids is not None and rid not in only_run_ids:
            if item_ckpt.exists():
                saif_results.append(json.loads(item_ckpt.read_text(encoding="utf-8")))
            continue

        if (not force) and item_ckpt.exists():
            old = json.loads(item_ckpt.read_text(encoding="utf-8"))
            if old.get("status") == "OK":
                p50 = old.get("saif_50m", {}).get("power", {})
                p100 = old.get("saif_100m", {}).get("power", {})
                cov50 = old.get("saif_50m", {}).get("coverage", {})
                print(
                    f"[SAIF RESUME] {rid:22s} ({wl_name}) | {old.get('saif_50m',{}).get('sim_line')} | "
                    f"nets={cov50.get('nets_matched')}/{cov50.get('nets_total')} ({cov50.get('nets_matched_pct')}%) | "
                    f"50M={p50.get('total_on_chip_w')}W (dyn={p50.get('dynamic_w')}W) | "
                    f"100M={p100.get('total_on_chip_w')}W (dyn={p100.get('dynamic_w')}W)",
                    flush=True,
                )
                saif_results.append(old)
                continue

        run_d = WORK / "runs" / rid
        dcp = run_d / "post_route.dcp"
        funcsim = run_d / f"{rid}_funcsim.v"
        if not dcp.exists() or not funcsim.exists():
            print(f"[SKIP SAIF] Missing dcp/funcsim for {rid}", flush=True)
            continue

        sdir.mkdir(parents=True, exist_ok=True)
        rib_v = WORK / "rtl" / sub / "rib.v"
        inc_d = WORK / "rtl" / sub

        r50 = _run_one_freq_saif(sdir, dcp, funcsim, rib_v, inc_d, glbl_v, rom_hex, is_base, 50, env)
        r100 = _run_one_freq_saif(sdir, dcp, funcsim, rib_v, inc_d, glbl_v, rom_hex, is_base, 100, env)

        # Archive concise reports (NOT large .saif files!)
        for ftag, rr in (("50m", r50), ("100m", r100)):
            for key, suffix in (("rpt_path", f"power_saif_{ftag}.rpt"), ("power_log", f"saif_power_{ftag}.log"), ("xsim_log", f"xsim_{ftag}.log")):
                p_str = rr.get(key)
                if p_str and Path(p_str).exists():
                    shutil.copy2(p_str, arch_pow / f"{rid}_{wl_name}_{suffix}")

        status = "OK" if (r50.get("status") == "OK" and r100.get("status") == "OK") else "FAIL"
        rec = {
            "run_id": rid,
            "workload": wl_name,
            "status": status,
            "saif_50m": r50,
            "saif_100m": r100,
            "power_saif_50m": r50.get("power", {}),
            "power_saif_100m": r100.get("power", {}),
        }
        item_ckpt.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        saif_results.append(rec)
        p50 = rec["power_saif_50m"]
        p100 = rec["power_saif_100m"]
        cov50 = r50.get("coverage", {})
        print(
            f"[SAIF {status:4s}] {rid:22s} ({wl_name}) | {r50.get('sim_line')} | "
            f"nets={cov50.get('nets_matched')}/{cov50.get('nets_total')} ({cov50.get('nets_matched_pct')}%) | "
            f"50M={p50.get('total_on_chip_w')}W (dyn={p50.get('dynamic_w')}W, conf={p50.get('confidence')}) | "
            f"100M={p100.get('total_on_chip_w')}W (dyn={p100.get('dynamic_w')}W, conf={p100.get('confidence')})",
            flush=True,
        )
        update_progress(f"SAIF 功耗完成 {rid} ({status})")

    (arch_pow / "saif_power_summary.json").write_text(json.dumps(saif_results, indent=2, ensure_ascii=False), encoding="utf-8")
    return saif_results


def main():
    run_table_xi_hat()
    run_saif_power()
    run_fmax_convergence_sweep()
    run_strategy_and_speedgrade_opt()


if __name__ == "__main__":
    main()
