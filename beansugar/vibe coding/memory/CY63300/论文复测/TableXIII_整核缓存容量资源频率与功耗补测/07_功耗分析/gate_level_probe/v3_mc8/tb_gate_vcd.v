`timescale 1ns/1ps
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
