import json
import pathlib
import subprocess as sp
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import qflow_t13 as qf
from step5c_fix_expB_and_reparse_pow import parse_pow_full

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")
MSIM = pathlib.Path(r"D:\quartus\modelsim_ase\win32aloem")
VLIB = str(MSIM / "vlib.exe")
VLOG = str(MSIM / "vlog.exe")
VSIM = str(MSIM / "vsim.exe")
QEDA = r"D:\quartus\quartus\bin64\quartus_eda.exe"

GATE_TB_MSIM = r"""`timescale 1ns/1ps
`include "defines.v"

module tb_gate_msim;
    reg clk = 1'b0;
    reg rst = 1'b0;
    always #10 clk = ~clk; /* 50 MHz -> 20 ns */

    wire [31:0] m0_addr, m0_wdata, m0_rdata, m1_addr, m1_rdata;
    wire        m0_req, m0_we, m0_tag_we, rib_hold;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] s0_addr, s0_wdata, s0_rdata, s1_addr, s1_wdata, s2_addr, s2_wdata, s2_rdata;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s0_we, s1_we, s1_tag_we, s2_we, s3_we, s4_we, s5_we, s6_we, s6_clr;
    wire [3:0]  s1_tag_o, ram_tag_o;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    reg [31:0] rom [0:8191];
    assign s0_rdata = rom[s0_addr[14:2]];

    ram u_ram (
        .clk(clk), .rst(rst),
        .we_i(s2_we), .addr_i(s2_addr - 32'h20000000), .data_i(s2_wdata), .data_o(s2_rdata),
        .tag_we_i(1'b0), .tag_i(4'h0), .tag_o(ram_tag_o)
    );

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
        .fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),
        .clk(clk), .rst(rst),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0),
        .int_i(8'b0)
    );

    reg [1023:0] rom_path;
    integer cyc, i, max_cyc;
    reg [31:0] res_val;
    reg in_win;

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: +ROM"); $finish; end
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 8000;
        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);
        res_val = 0; in_win = 0;
        rst = 1'b0; repeat (6) @(negedge clk); rst = 1'b1;
        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;
            if (s3_we == `WriteEnable) begin
                if (s3_addr[7:0] == 8'h00 && s3_wdata == 32'h1) begin
                    in_win = 1;
                    $display("GATE_WIN_START cyc=%0d time=%0t", cyc, $time);
                end else if (s3_addr[7:0] == 8'h00 && s3_wdata == 32'h2) begin
                    in_win = 0;
                    $display("GATE_WIN_END cyc=%0d time=%0t", cyc, $time);
                end else if (s3_addr[7:0] == 8'h00 && (s3_wdata == 32'h10 || s3_wdata == 32'hDEAD)) begin
                    $display("GATE_SIM_DONE pass=%0d cyc=%0d res=0x%08x", (s3_wdata == 32'h10 ? 1 : 0), cyc, res_val);
                    $finish;
                end else if (s3_addr[7:0] == 8'h04) begin
                    res_val <= s3_wdata;
                end
            end
        end
        $display("GATE_SIM_LIMIT cyc=%0d pc=0x%08x res=0x%08x", cyc, m1_addr, res_val);
        $finish;
    end
endmodule
"""


def run_msim_gate_vcd(cfg: str, proj_dir: pathlib.Path, wl_name: str, rom_hex: pathlib.Path, run_ns: int = 80000):
    out_dir = ROOT / "07_power" / "gate_level_msim" / cfg
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # 1. Generate post-fit functional Verilog netlist with Quartus EDA
    gate_dir = proj_dir / "gate_sim"
    gate_dir.mkdir(exist_ok=True)
    vo_file = gate_dir / "q.vo"
    if not vo_file.exists():
        rc_eda, _ = qf.run_stage(
            [QEDA, "--simulation", "--tool=modelsim_oem", "--format=verilog", "--functional=on",
             f"--output_directory={gate_dir}", "q"],
            proj_dir, out_dir / "eda.log", timeout=300,
        )
        if rc_eda != 0 or not vo_file.exists():
            return {"cfg": cfg, "wl": wl_name, "status": "EDA_FAIL", "rc_eda": rc_eda}

    # 2. Compile in ModelSim-Altera
    tb_p = out_dir / "tb_gate_msim.v"
    tb_p.write_text(GATE_TB_MSIM, encoding="utf-8")
    work_dir = out_dir / "work"
    if not work_dir.exists():
        sp.run([VLIB, str(work_dir)], cwd=out_dir, check=True, stdout=sp.PIPE, stderr=sp.STDOUT)

    rtl_v3 = ROOT / "02_rtl" / "v3"
    r_vlog = sp.run(
        [VLOG, "-work", str(work_dir), f"+incdir+{rtl_v3}",
         str(vo_file), str(rtl_v3 / "ram.v"), str(rtl_v3 / "rib.v"), str(tb_p)],
        cwd=out_dir, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=180,
    )
    (out_dir / f"vlog_{wl_name}.log").write_text(r_vlog.stdout, encoding="utf-8")
    if r_vlog.returncode != 0:
        return {"cfg": cfg, "wl": wl_name, "status": "VLOG_FAIL", "out": r_vlog.stdout[-1000:]}

    # 3. Simulate in vsim -c and dump VCD of /tb_gate_msim/dut/*
    vcd_p = out_dir / f"{cfg}_{wl_name}_gate.vcd"
    do_file = out_dir / f"run_{wl_name}.do"
    do_file.write_text(
        f"vcd file {vcd_p.as_posix()}\n"
        f"vcd add -r /tb_gate_msim/dut/*\n"
        f"run {run_ns} ns\n"
        f"vcd flush\n"
        f"quit -f\n",
        encoding="utf-8",
    )
    cmd_vsim = [
        VSIM, "-c", "-t", "1ps",
        "-L", "cyclonev_ver", "-L", "altera_ver", "-L", "altera_mf_ver",
        "-L", "altera_lnsim_ver", "-L", "lpm_ver", "-L", "sgate_ver",
        "-lib", str(work_dir),
        f"+ROM={rom_hex.as_posix()}", "+MAXCYC=12000",
        "tb_gate_msim", "-do", do_file.as_posix(),
    ]
    r_sim = sp.run(cmd_vsim, cwd=out_dir, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=600)
    (out_dir / f"vsim_{wl_name}.log").write_text(r_sim.stdout, encoding="utf-8")
    if r_sim.returncode != 0 or not vcd_p.exists() or vcd_p.stat().st_size < 1024:
        return {"cfg": cfg, "wl": wl_name, "status": "VSIM_FAIL", "rc": r_sim.returncode, "out": r_sim.stdout[-1500:]}

    # 4. Run PowerPlay on post-fit gate-level VCD @ 50 MHz!
    tag = f"gate_vcd_{wl_name}_50m"
    pr = qf.run_powerplay(proj_dir, out_dir, tag, mode="vcd", vcd_path=vcd_p, freq_mhz=50.0)
    pr_full = parse_pow_full(out_dir / f"pow_{tag}.rpt", out_dir / f"pow_{tag}.summary")
    pr.update(pr_full)
    sim_summary = [l for l in r_sim.stdout.splitlines() if "GATE_" in l]
    return {
        "cfg": cfg, "wl": wl_name, "status": "OK",
        "elapsed_s": round(time.time() - t0, 2),
        "vcd_mb": round(vcd_p.stat().st_size / 1e6, 2),
        "sim_lines": sim_summary,
        "powerplay": pr,
    }


def main():
    # First test v3_mc8 on mc_sehtag (fast ~3500-6100 cyc = ~125,000 ns)
    res0 = run_msim_gate_vcd("v3_mc8", ROOT / "04_synth" / "v3_mc8_s1", "mc_sehtag", ROOT / "fw" / "build" / "mc_sehtag.hex", run_ns=140000)
    print(json.dumps(res0, indent=2, ensure_ascii=False), flush=True)

    all_res = [res0]
    if res0["status"] == "OK":
        print("\n=== GATE-LEVEL VCD WORKED! Running remaining 5 configs (mc_sehtag) ===", flush=True)
        for cfg in ["v3_mc4", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"]:
            r = run_msim_gate_vcd(cfg, ROOT / "04_synth" / f"{cfg}_s1", "mc_sehtag", ROOT / "fw" / "build" / "mc_sehtag.hex", run_ns=150000)
            p = r.get("powerplay", {})
            print(f"  [GATE {cfg:8s}] status={r['status']} tot={p.get('total_mw')}mW dyn={p.get('core_dyn_mw')}mW cov={p.get('sim_coverage_pct')}% (pin={p.get('sim_matched_pins_pct')}% reg={p.get('sim_matched_regs_pct')}% comb={p.get('sim_matched_comb_pct')}%) conf={p.get('confidence')} vcd={r.get('vcd_mb')}MB ({r.get('elapsed_s')}s)", flush=True)
            all_res.append(r)

    out_p = ROOT / "07_power" / "gate_level_msim" / "gate_msim_summary.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(all_res, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
