import json
import os
import pathlib
import subprocess as sp
import sys
import time

os.environ["PATH"] = (
    r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;"
    + os.environ.get("PATH", "")
)

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import qflow_t13 as qf

ROOT = pathlib.Path(r"D:\project\RISCV-63300\_analysis\t13_fullcore_eval")
QEDA = r"D:\quartus\quartus\bin64\quartus_eda.exe"
SIMLIB = pathlib.Path(r"D:\quartus\quartus\eda\sim_lib")
IV = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe"
VVP = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\vvp.exe"

GATE_TB = r"""`timescale 1ns/1ps
`include "defines.v"

module tb_gate_vcd;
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

    reg [1023:0] rom_path, vcd_path;
    integer cyc, i, max_cyc, vcd_max, vcd_s;
    reg vcd_on;
    reg [31:0] res_val;

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: +ROM"); $finish; end
        if (!$value$plusargs("VCD=%s", vcd_path)) begin $display("ERR: +VCD"); $finish; end
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 15000;
        if (!$value$plusargs("VCD_MAX=%d", vcd_max)) vcd_max = 1500;
        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);
        $dumpfile(vcd_path);
        $dumpvars(0, dut);
        $dumpoff;
        vcd_on = 0; vcd_s = 0; res_val = 0;
        rst = 1'b0; repeat (6) @(negedge clk); rst = 1'b1;
        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;
            if (vcd_on && (cyc - vcd_s >= vcd_max)) begin
                $dumpoff; vcd_on = 0;
                $display("GATE_VCD_DONE cyc=%0d res=0x%08x", cyc, res_val);
                $finish;
            end
            if (s3_we == `WriteEnable) begin
                if (s3_addr[7:0] == 8'h00 && s3_wdata == 32'h1) begin
                    $dumpon; vcd_on = 1; vcd_s = cyc;
                end else if (s3_addr[7:0] == 8'h00 && (s3_wdata == 32'h2 || s3_wdata == 32'h10 || s3_wdata == 32'hDEAD)) begin
                    if (vcd_on) begin $dumpoff; vcd_on = 0; end
                    $display("GATE_SIM_END cyc=%0d ctrl=0x%08x res=0x%08x", cyc, s3_wdata, res_val);
                    $finish;
                end else if (s3_addr[7:0] == 8'h04) begin
                    res_val <= s3_wdata;
                end
            end
        end
        $display("GATE_SIM_TIMEOUT cyc=%0d pc=0x%08x", cyc, m1_addr);
        $finish;
    end
endmodule
"""


def probe_one(cfg: str, proj_dir: pathlib.Path, wl_hex: pathlib.Path, wl_name: str):
    out_dir = ROOT / "07_power" / "gate_level_probe" / cfg
    out_dir.mkdir(parents=True, exist_ok=True)
    res = {"cfg": cfg, "wl": wl_name, "steps": {}}

    # 1. Generate post-fit functional Verilog netlist via quartus_eda
    gate_dir = proj_dir / "gate_sim"
    gate_dir.mkdir(exist_ok=True)
    rc_eda, dt_eda = qf.run_stage(
        [QEDA, "--simulation", "--tool=modelsim_oem", "--format=verilog", "--functional=on", f"--output_directory={gate_dir}", "q"],
        proj_dir,
        out_dir / "eda.log",
        timeout=300,
    )
    res["steps"]["eda"] = {"rc": rc_eda, "dt": dt_eda}
    vo_file = gate_dir / "q.vo"
    if rc_eda != 0 or not vo_file.exists():
        # Try without --functional=on
        rc_eda2, dt_eda2 = qf.run_stage(
            [QEDA, "--simulation", "--tool=modelsim_oem", "--format=verilog", f"--output_directory={gate_dir}", "q"],
            proj_dir,
            out_dir / "eda_timing.log",
            timeout=300,
        )
        res["steps"]["eda_timing"] = {"rc": rc_eda2, "dt": dt_eda2}
        if not vo_file.exists():
            res["status"] = "EDA_FAIL"
            return res

    # 2. Try compiling gate-level netlist with iverilog + cyclonev_atoms.v
    tb_p = out_dir / "tb_gate_vcd.v"
    tb_p.write_text(GATE_TB, encoding="utf-8")
    vvp_p = out_dir / "gate.vvp"
    rtl_v3 = ROOT / "02_rtl" / "v3"
    cmd_iv = [
        IV, "-g2012", "-I", str(rtl_v3), "-s", "tb_gate_vcd", "-o", str(vvp_p),
        str(SIMLIB / "altera_primitives.v"),
        str(SIMLIB / "cyclonev_atoms.v"),
        str(vo_file),
        str(rtl_v3 / "ram.v"),
        str(rtl_v3 / "rib.v"),
        str(tb_p),
    ]
    r_iv = sp.run(cmd_iv, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=180)
    (out_dir / "iverilog_gate.log").write_text(r_iv.stdout, encoding="utf-8")
    res["steps"]["iverilog"] = {"rc": r_iv.returncode, "out_tail": r_iv.stdout[-1200:]}
    if r_iv.returncode != 0:
        res["status"] = "IVERILOG_GATE_FAIL"
        return res

    # 3. Run gate-level sim to produce post-fit VCD
    vcd_p = out_dir / f"{cfg}_{wl_name}_gate.vcd"
    t0 = time.time()
    r_sim = sp.run(
        [VVP, str(vvp_p), f"+ROM={wl_hex}", f"+VCD={vcd_p}", "+MAXCYC=12000", "+VCD_MAX=2000"],
        stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=600,
    )
    (out_dir / "vvp_gate.log").write_text(r_sim.stdout, encoding="utf-8")
    res["steps"]["vvp"] = {"rc": r_sim.returncode, "dt": round(time.time() - t0, 2), "out": r_sim.stdout.strip()}
    if r_sim.returncode != 0 or not vcd_p.exists():
        res["status"] = "VVP_GATE_FAIL"
        return res

    # 4. Run PowerPlay with gate-level VCD!
    pr = qf.run_powerplay(proj_dir, out_dir, f"gate_vcd_{wl_name}_50m", mode="vcd", vcd_path=vcd_p, freq_mhz=50.0)
    res["powerplay"] = pr
    res["status"] = "OK"
    return res


def main():
    # Probe v3_mc8 first; if it succeeds with High/Medium confidence, run all 6 cores!
    probe = probe_one(
        "v3_mc8",
        ROOT / "04_synth" / "v3_mc8_s1",
        ROOT / "fw" / "build" / "mc_sehtag.hex",
        "mc_sehtag",
    )
    print(json.dumps(probe, indent=2, ensure_ascii=False), flush=True)
    all_res = [probe]
    if probe.get("status") == "OK":
        for cfg in ["v3_mc4", "v3_mc16", "v7_mc4", "v7_mc8", "v7_mc16"]:
            r = probe_one(
                cfg,
                ROOT / "04_synth" / f"{cfg}_s1",
                ROOT / "fw" / "build" / "mc_sehtag.hex",
                "mc_sehtag",
            )
            print(f"[GATE] {cfg}: status={r['status']} pow={r.get('powerplay',{}).get('total_mw')} cov={r.get('powerplay',{}).get('sim_coverage_pct')}% conf={r.get('powerplay',{}).get('confidence')}", flush=True)
            all_res.append(r)

    out_p = ROOT / "07_power" / "gate_level_probe" / "gate_probe_summary.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(all_res, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
