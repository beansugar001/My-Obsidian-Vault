`timescale 1ns/1ps
`include "defines.v"

/* Full-CPU Table XII 4-Capacity Lookup Testbench
 * - Runs REAL tinyriscv + rib + 64KB ram + 32KB rom + 8-entry MetaCache (POL=3 Tag-Aware LRU) + hat_core_param (CAP=64/128/256/512)
 * - Captures BOTH aggregate window metrics (empty loop vs measured loop) AND per-LDMETA op breakdown:
 *     hit_count, miss_count, hit_lat_sum, miss_lat_sum, sec_stalls (MetaCache refill), nsec_stalls (RIB bus)
 * - Supports optional warm-up phase before x31==3!
 */
module tb_table_xii_lookup_fullcpu;
    reg clk = 1'b0;
    reg rst = 1'b0;
    always #5 clk = ~clk;

    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire        m0_req, m0_we, m0_tag_we;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] m1_addr, m1_rdata;
    wire        rib_hold;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    wire [31:0] s0_addr, s0_wdata, s0_rdata;
    wire        s0_we;
    wire [31:0] s1_addr, s1_wdata;
    wire        s1_we, s1_tag_we;
    wire [3:0]  s1_tag_o;
    wire [31:0] s2_addr, s2_wdata, s2_rdata;
    wire        s2_we;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s3_we, s4_we, s5_we, s6_we, s6_clr;

    /* 32 KB ROM (8,192 words) to fit empty + warmup + 1,024-op unrolled LDMETA sequences */
    reg [31:0] rom [0:8191];
    assign s0_rdata = rom[s0_addr[14:2]];

    wire [3:0] ram_tag_o;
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
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

    reg [1023:0] rom_path, cfg_name, csv_path;
    integer max_cyc, cyc, i, xz_cnt, fd, dump_ops;
    reg [31:0] prev_x31;
    reg in_meas;

    reg [63:0] t_emp_s, t_emp_e, t_meas_s, t_meas_e;
    reg [31:0] sec_emp_s, sec_emp_e, sec_meas_s, sec_meas_e;
    reg [31:0] nsec_emp_s, nsec_emp_e, nsec_meas_s, nsec_meas_e;
    reg [31:0] hit_s, hit_e, miss_s, miss_e, flt_s, flt_e, ldm_s, ldm_e;

    /* Per-LDMETA hardware tracker */
    reg     op_active, op_was_hit;
    integer op_start_cyc, op_refill_cyc, op_bus_cyc, op_idx;
    integer hit_lat_sum, miss_lat_sum, hit_op_cnt, miss_op_cnt;
    integer refill_sum, bus_sum;
    reg [31:0] op_addr, prev_ldm_cnt;

    wire [31:0] x31_val = dut.u_regs.regs[31];
    wire [31:0] x28_val = dut.u_regs.regs[28];
    wire [31:0] x29_val = dut.u_regs.regs[29];

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: missing +ROM"); $finish; end
        if (!$value$plusargs("CFG=%s", cfg_name)) cfg_name = "q256";
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 100000;
        dump_ops = 0;
        if ($value$plusargs("CSV=%s", csv_path)) begin
            fd = $fopen(csv_path, "w");
            $fwrite(fd, "op_idx,addr,hit,op_lat,refill_cyc,bus_cyc,hat_base\n");
            dump_ops = 1;
        end

        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);
        for (i = 0; i < 32; i = i + 1) dut.u_regs.regs[i] = 32'h0;

        rst = 1'b0; repeat (4) @(negedge clk); rst = 1'b1;

        prev_x31 = 32'h0; xz_cnt = 0; in_meas = 1'b0;
        op_active = 0; op_idx = 0; prev_ldm_cnt = 32'h0;
        hit_lat_sum = 0; miss_lat_sum = 0; hit_op_cnt = 0; miss_op_cnt = 0;
        refill_sum = 0; bus_sum = 0;

        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;
            if ((^{m0_req, m0_we, fault_o, dut.freeze}) === 1'bx) xz_cnt = xz_cnt + 1;

            if (in_meas) begin
                if (dut.ldmeta_ex && !op_active) begin
                    op_active = 1;
                    op_start_cyc = cyc;
                    op_was_hit = dut.mc_hit;
                    op_addr = dut.query_target;
                    op_refill_cyc = dut.mc_stall ? 1 : 0;
                    op_bus_cyc = (!dut.mc_stall && rib_hold) ? 1 : 0;
                end else if (op_active) begin
                    if (dut.mc_stall) op_refill_cyc = op_refill_cyc + 1;
                    else if (rib_hold) op_bus_cyc = op_bus_cyc + 1;
                end
                /* LDMETA retires when dut.ldmeta_cnt increments */
                if (op_active && dut.ldmeta_cnt !== prev_ldm_cnt) begin
                    if (op_was_hit) begin
                        hit_op_cnt = hit_op_cnt + 1;
                        hit_lat_sum = hit_lat_sum + (cyc - op_start_cyc + 1);
                    end else begin
                        miss_op_cnt = miss_op_cnt + 1;
                        miss_lat_sum = miss_lat_sum + (cyc - op_start_cyc + 1);
                    end
                    refill_sum = refill_sum + op_refill_cyc;
                    bus_sum = bus_sum + 1;
                    if (dump_ops) begin
                        $fwrite(fd, "%0d,0x%08x,%0d,%0d,%0d,1,0x%08x\n",
                            op_idx, op_addr, op_was_hit, (cyc - op_start_cyc + 1),
                            op_refill_cyc, dut.mc_base);
                    end
                    op_idx = op_idx + 1;
                    op_active = 0;
                end
            end
            prev_ldm_cnt = dut.ldmeta_cnt;

            if (x31_val !== prev_x31) begin
                prev_x31 = x31_val;
                if (x31_val == 32'd1) begin
                    t_emp_s = cyc; sec_emp_s = dut.sec_stall_cnt; nsec_emp_s = dut.non_sec_stall_cnt;
                end else if (x31_val == 32'd2) begin
                    t_emp_e = cyc; sec_emp_e = dut.sec_stall_cnt; nsec_emp_e = dut.non_sec_stall_cnt;
                end else if (x31_val == 32'd3) begin
                    in_meas = 1'b1;
                    t_meas_s = cyc; sec_meas_s = dut.sec_stall_cnt; nsec_meas_s = dut.non_sec_stall_cnt;
                    hit_s = dut.mc_hit_cnt; miss_s = dut.mc_miss_cnt; flt_s = dut.fault_cnt_r; ldm_s = dut.ldmeta_cnt;
                end else if (x31_val == 32'd4) begin
                    in_meas = 1'b0;
                    t_meas_e = cyc; sec_meas_e = dut.sec_stall_cnt; nsec_meas_e = dut.non_sec_stall_cnt;
                    hit_e = dut.mc_hit_cnt; miss_e = dut.mc_miss_cnt; flt_e = dut.fault_cnt_r; ldm_e = dut.ldmeta_cnt;
                end else if (x31_val == 32'd5) begin
                    if (dump_ops) $fclose(fd);
                    $display("TXII_LKP_SUMMARY cfg=%0s cap=%0d n_ops=%0d pass=%0d emp_cyc=%0d meas_cyc=%0d net_cyc=%0d t5=%.10f sec_stalls=%0d nsec_stalls=%0d mc_hits=%0d mc_misses=%0d faults=%0d commits_ldm=%0d op_hits=%0d op_misses=%0d hit_lat_mean=%.6f miss_lat_mean=%.6f per_op_mean=%.10f refill_sum=%0d bus_sum=%0d xz=%0d",
                        cfg_name, `HAT_ENTRIES, x28_val, x29_val,
                        (t_emp_e - t_emp_s), (t_meas_e - t_meas_s),
                        ((t_meas_e - t_meas_s) - (t_emp_e - t_emp_s)),
                        (x28_val > 0) ? ((((t_meas_e - t_meas_s) - (t_emp_e - t_emp_s)) * 1.0) / x28_val) : -1.0,
                        (sec_meas_e - sec_meas_s),
                        ((nsec_meas_e - nsec_meas_s) - (nsec_emp_e - nsec_emp_s)),
                        (hit_e - hit_s), (miss_e - miss_s), (flt_e - flt_s), (ldm_e - ldm_s),
                        hit_op_cnt, miss_op_cnt,
                        (hit_op_cnt > 0) ? ((hit_lat_sum * 1.0) / hit_op_cnt) : 0.0,
                        (miss_op_cnt > 0) ? ((miss_lat_sum * 1.0) / miss_op_cnt) : 0.0,
                        ((hit_op_cnt + miss_op_cnt) > 0) ? (((hit_lat_sum + miss_lat_sum) * 1.0) / (hit_op_cnt + miss_op_cnt)) : 0.0,
                        refill_sum, bus_sum, xz_cnt);
                    $finish;
                end
            end
        end
        if (dump_ops) $fclose(fd);
        $display("TXII_LKP_TIMEOUT cfg=%0s cyc=%0d x31=%0d", cfg_name, max_cyc, x31_val);
        $finish;
    end
endmodule
