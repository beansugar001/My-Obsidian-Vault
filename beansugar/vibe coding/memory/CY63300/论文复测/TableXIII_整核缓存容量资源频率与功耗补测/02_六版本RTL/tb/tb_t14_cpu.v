`timescale 1ns/1ps
`include "defines.v"

module tb_t14_cpu;
    reg clk = 1'b0;
    reg rst = 1'b0;
    integer half_period_ns;
    initial begin
        if (!$value$plusargs("HALF_NS=%d", half_period_ns)) half_period_ns = 10; /* 50 MHz -> 20 ns */
    end
    always #(half_period_ns) clk = ~clk;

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
        .clk(clk), .rst(rst),
        .fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

    reg [1023:0] rom_path, vcd_path, ver_name, order_name;
    integer max_cyc, cyc, i, xz_cnt, faults, vcd_en, vcd_maxcyc, vcd_start;
    reg vcd_active;
    reg [31:0] prev_x31;
    reg [63:0] t_emp_s, t_emp_e, t_meas_s, t_meas_e;
    reg [31:0] hit_s, hit_e, miss_s, miss_e;
    integer n_ops_reported, self_pass;

    wire [31:0] x31_val = dut.u_regs.regs[31];
    wire [31:0] x28_val = dut.u_regs.regs[28];
    wire [31:0] x29_val = dut.u_regs.regs[29];
    wire [31:0] x27_val = dut.u_regs.regs[27];

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: +ROM"); $finish; end
        if (!$value$plusargs("VER=%s", ver_name)) ver_name = "v3_mc8";
        if (!$value$plusargs("ORDER=%s", order_name)) order_name = "round";
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 500000;
        if (!$value$plusargs("VCD_MAXCYC=%d", vcd_maxcyc)) vcd_maxcyc = 6000;
        vcd_en = 0; vcd_active = 0; vcd_start = 0;
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            vcd_en = 1;
            $dumpfile(vcd_path);
            $dumpvars(0, dut);
            $dumpoff;
        end

        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);

        prev_x31 = 0; xz_cnt = 0; faults = 0;
        t_emp_s = 0; t_emp_e = 0; t_meas_s = 0; t_meas_e = 0;
        hit_s = 0; hit_e = 0; miss_s = 0; miss_e = 0;
        n_ops_reported = 0; self_pass = 0;

        rst = 1'b0; repeat (4) @(negedge clk); rst = 1'b1;

        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;
            if ((^{m0_req, m0_we, fault_o, dut.freeze}) === 1'bx) xz_cnt = xz_cnt + 1;
            if (fault_o === 1'b1) faults = faults + 1;
            if (vcd_active && (cyc - vcd_start >= vcd_maxcyc)) begin
                $dumpoff;
                vcd_active = 0;
            end
            if (x31_val !== prev_x31) begin
                prev_x31 = x31_val;
                case (x31_val)
                    32'd1: t_emp_s = cyc;
                    32'd2: t_emp_e = cyc;
                    32'd3: begin
                        t_meas_s = cyc;
                        hit_s    = dut.u_mc_t4.mc_hit_cnt_o;
                        miss_s   = dut.u_mc_t4.mc_miss_cnt_o;
                        if (vcd_en) begin
                            $dumpon;
                            vcd_active = 1;
                            vcd_start = cyc;
                        end
                    end
                    32'd4: begin
                        t_meas_e = cyc;
                        hit_e    = dut.u_mc_t4.mc_hit_cnt_o;
                        miss_e   = dut.u_mc_t4.mc_miss_cnt_o;
                        if (vcd_active) begin
                            $dumpoff;
                            vcd_active = 0;
                        end
                    end
                    32'd5: begin
                        n_ops_reported = x28_val;
                        self_pass      = x29_val;
                        $display("T14_SUMMARY ver=%0s cap=%0d order=%0s pass=%0d n_ops=%0d hits=%0d miss=%0d hit_pct=%.4f empty_cyc=%0d meas_cyc=%0d net_cyc=%0d avg_net_cyc=%.4f last_addr=0x%08x faults=%0d xz=%0d total_cyc=%0d",
                            ver_name, `CAP, order_name, self_pass, n_ops_reported,
                            (hit_e - hit_s), (miss_e - miss_s),
                            ((hit_e - hit_s) * 100.0 / ((hit_e - hit_s) + (miss_e - miss_s))),
                            (t_emp_e - t_emp_s), (t_meas_e - t_meas_s),
                            ((t_meas_e - t_meas_s) - (t_emp_e - t_emp_s)),
                            (((t_meas_e - t_meas_s) - (t_emp_e - t_emp_s)) * 1.0 / n_ops_reported),
                            x27_val, faults, xz_cnt, cyc);
                        $finish;
                    end
                endcase
            end
        end
        $display("T14_TIMEOUT ver=%0s cap=%0d order=%0s pc=0x%08x faults=%0d xz=%0d total_cyc=%0d",
            ver_name, `CAP, order_name, m1_addr, faults, xz_cnt, cyc);
        $finish;
    end
endmodule
