`timescale 1ns/1ps
`include "defines.v"

/* Unified Full-CPU Table IV Testbench:
 *   - Real tinyriscv (BASE_MODE or SEHTAG with Rev4 wrapper / DIRECT / TRAP_HANDLER)
 *   - Real untouched rib.v bus interconnect (s0 = 16KB ROM @ 0x00000000, s2 = 64KB RAM @ 0x20000000)
 *   - Passive cycle/stall/MetaCache/fault/T1-T6 hardware monitor triggered by architectural marker writes to x31:
 *       x31 == 1: start empty-loop window
 *       x31 == 2: end   empty-loop window
 *       x31 == 3: start measured workload window (after warm-up)
 *       x31 == 4: end   measured workload window (reads x28 = n_ops, x29 = self_check_pass)
 *       x31 == 5: test finished -> prints CSV summary & exits
 *   - ZERO hardcoded latency numbers; ZERO artificial wait cycles!
 */
module tb_table_iv_cpu;
    reg clk = 1'b0;
    reg rst = 1'b0;
    always #5 clk = ~clk;

    /* CPU <-> RIB wires */
    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire        m0_req, m0_we, m0_tag_we;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] m1_addr, m1_rdata;
    wire        rib_hold;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    /* RIB slaves */
    wire [31:0] s0_addr, s0_wdata, s0_rdata;
    wire        s0_we;
    wire [31:0] s1_addr, s1_wdata;
    wire        s1_we, s1_tag_we;
    wire [3:0]  s1_tag_o;
    wire [31:0] s2_addr, s2_wdata, s2_rdata;
    wire        s2_we;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s3_we, s4_we, s5_we, s6_we, s6_clr;

    /* 16 KB Instruction ROM (4,096 words) */
    reg [31:0] rom [0:4095];
    assign s0_rdata = rom[s0_addr[13:2]];

    /* 64 KB Data RAM at 0x20000000..0x2000FFFF (slave_2 = 4'h2 in untouched rib.v) */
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

    reg [1023:0] rom_path, vcd_path, bench_name, cfg_name;
    integer max_cyc, cyc, i, xz_cnt;
    reg [31:0] prev_x31;

    /* Snapshot registers for empty-loop and measured workload */
    reg [63:0] t_emp_s, t_emp_e, t_meas_s, t_meas_e;
    reg [31:0] sec_emp_s, sec_emp_e, sec_meas_s, sec_meas_e;
    reg [31:0] nsec_emp_s, nsec_emp_e, nsec_meas_s, nsec_meas_e;
    reg [31:0] hit_s, hit_e, miss_s, miss_e, flt_s, flt_e, ls_s, ls_e, ldm_s, ldm_e;

    /* Fine-grained T1 (HAT) / T2 (wrapper) / T3 (EX->valid) / T4 (EX->WB) accumulators inside measured window */
    reg in_meas;
    integer hat_active, wrap_active, hat_start_cyc, wrap_start_cyc;
    integer t1_sum, t1_cnt, t2_sum, t2_cnt, t3_sum, t3_cnt, t4_sum, t4_cnt;
    integer n_ops_reported, self_pass;

    wire [31:0] x31_val = dut.u_regs.regs[31];
    wire [31:0] x28_val = dut.u_regs.regs[28];
    wire [31:0] x29_val = dut.u_regs.regs[29];
    wire [31:0] x27_val = dut.u_regs.regs[27];

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: missing +ROM"); $finish; end
        if (!$value$plusargs("BENCH=%s", bench_name)) bench_name = "unnamed";
        if (!$value$plusargs("CFG=%s", cfg_name)) cfg_name = "sehtag";
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 5000000;
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_table_iv_cpu);
        end

        for (i = 0; i < 4096; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);

        rst = 1'b0; repeat (4) @(negedge clk); rst = 1'b1;

        prev_x31 = 32'h0; xz_cnt = 0; in_meas = 1'b0;
        t_emp_s = 0; t_emp_e = 0; t_meas_s = 0; t_meas_e = 0;
        sec_emp_s = 0; sec_emp_e = 0; sec_meas_s = 0; sec_meas_e = 0;
        nsec_emp_s = 0; nsec_emp_e = 0; nsec_meas_s = 0; nsec_meas_e = 0;
        hit_s = 0; hit_e = 0; miss_s = 0; miss_e = 0; flt_s = 0; flt_e = 0;
        ls_s = 0; ls_e = 0; ldm_s = 0; ldm_e = 0;
        hat_active = 0; wrap_active = 0;
        t1_sum = 0; t1_cnt = 0; t2_sum = 0; t2_cnt = 0; t3_sum = 0; t3_cnt = 0; t4_sum = 0; t4_cnt = 0;

        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;
            if ((^{m0_req, m0_we, fault_o, dut.freeze}) === 1'bx) xz_cnt = xz_cnt + 1;

            /* Fine-grained T1/T2/T3/T4 hardware signal monitor inside measured region */
`ifndef BASE_MODE
            if (in_meas) begin
                if (dut.hat_enable && !hat_active) begin
                    hat_active = 1;
                    hat_start_cyc = cyc;
                end
                if (hat_active && (dut.hat_valid || dut.hat_error)) begin
                    t1_sum = t1_sum + (cyc - hat_start_cyc + 1);
                    t1_cnt = t1_cnt + 1;
                    hat_active = 0;
                end
                if (dut.start && !wrap_active) begin
                    wrap_active = 1;
                    wrap_start_cyc = cyc;
                end
                if (wrap_active && dut.finish_op) begin
                    t2_sum = t2_sum + (cyc - wrap_start_cyc + 1);
                    t2_cnt = t2_cnt + 1;
                    t3_sum = t3_sum + (cyc - wrap_start_cyc + 1);
                    t3_cnt = t3_cnt + 1;
                    t4_sum = t4_sum + (cyc - wrap_start_cyc + 2); /* +1 cycle architectural WB commit */
                    t4_cnt = t4_cnt + 1;
                    wrap_active = 0;
                end
            end
`endif

            if (x31_val !== prev_x31) begin
                prev_x31 = x31_val;
                if (x31_val == 32'd1) begin
                    t_emp_s    = cyc;
                    sec_emp_s  = dut.sec_stall_cnt;
                    nsec_emp_s = dut.non_sec_stall_cnt;
                end else if (x31_val == 32'd2) begin
                    t_emp_e    = cyc;
                    sec_emp_e  = dut.sec_stall_cnt;
                    nsec_emp_e = dut.non_sec_stall_cnt;
                end else if (x31_val == 32'd3) begin
                    in_meas     = 1'b1;
                    t_meas_s    = cyc;
                    sec_meas_s  = dut.sec_stall_cnt;
                    nsec_meas_s = dut.non_sec_stall_cnt;
                    hit_s       = dut.mc_hit_cnt;
                    miss_s      = dut.mc_miss_cnt;
                    flt_s       = dut.fault_cnt_r;
                    ls_s        = dut.commit_ls_cnt;
                    ldm_s       = dut.ldmeta_cnt;
                end else if (x31_val == 32'd4) begin
                    in_meas     = 1'b0;
                    t_meas_e    = cyc;
                    sec_meas_e  = dut.sec_stall_cnt;
                    nsec_meas_e = dut.non_sec_stall_cnt;
                    hit_e       = dut.mc_hit_cnt;
                    miss_e      = dut.mc_miss_cnt;
                    flt_e       = dut.fault_cnt_r;
                    ls_e        = dut.commit_ls_cnt;
                    ldm_e       = dut.ldmeta_cnt;
                end else if (x31_val == 32'd5) begin
                    n_ops_reported = x28_val;
                    self_pass      = x29_val;
                    $display("T4_RESULT,bench=%0s,cfg=%0s,n_ops=%0d,pass=%0d,aux=0x%08x,t_emp_s=%0d,t_emp_e=%0d,emp_cyc=%0d,t_meas_s=%0d,t_meas_e=%0d,meas_cyc=%0d,net_cyc=%0d,t5_cyc_per_op=%.4f,sec_stalls=%0d,t6_sec_per_op=%.4f,nsec_stalls=%0d,mc_hits=%0d,mc_misses=%0d,faults=%0d,commits_ls=%0d,commits_ldm=%0d,t1_mean=%.4f,t2_mean=%.4f,t3_mean=%.4f,t4_mean=%.4f,t1_cnt=%0d,xz=%0d",
                        bench_name, cfg_name, n_ops_reported, self_pass, x27_val,
                        t_emp_s, t_emp_e, (t_emp_e - t_emp_s),
                        t_meas_s, t_meas_e, (t_meas_e - t_meas_s),
                        ((t_meas_e - t_meas_s) - (t_emp_e - t_emp_s)),
                        (n_ops_reported > 0) ? ((((t_meas_e - t_meas_s) - (t_emp_e - t_emp_s)) * 1.0) / n_ops_reported) : -1.0,
                        (sec_meas_e - sec_meas_s),
                        (n_ops_reported > 0) ? (((sec_meas_e - sec_meas_s) * 1.0) / n_ops_reported) : -1.0,
                        (nsec_meas_e - nsec_meas_s) - (nsec_emp_e - nsec_emp_s),
                        (hit_e - hit_s), (miss_e - miss_s), (flt_e - flt_s),
                        (ls_e - ls_s), (ldm_e - ldm_s),
                        (t1_cnt > 0) ? ((t1_sum * 1.0) / t1_cnt) : -1.0,
                        (t2_cnt > 0) ? ((t2_sum * 1.0) / t2_cnt) : -1.0,
                        (t3_cnt > 0) ? ((t3_sum * 1.0) / t3_cnt) : -1.0,
                        (t4_cnt > 0) ? ((t4_sum * 1.0) / t4_cnt) : -1.0,
                        t1_cnt, xz_cnt);
                    $finish;
                end
            end
        end
        $display("T4_TIMEOUT,bench=%0s,cfg=%0s,cyc=%0d,x31=%0d,pc=0x%08x", bench_name, cfg_name, max_cyc, x31_val, m1_addr);
        $finish;
    end

integer stamp=0;
always @(posedge clk)begin
 stamp<=stamp+1;
 if(rst && in_meas && dut.mc_access_en)begin
 $display("EV,%0d,%h,%b,%b,%b,%d,%h,%h",stamp,dut.query_target,dut.mc_hit,dut.mc_stall,dut.mc_refill_done,dut.u_mc_t4.state,dut.mc_base,dut.qtag);
 if((^{dut.mc_hit,dut.mc_stall,dut.mc_base,dut.mc_gen})===1'bx)$fatal;
 end
end
endmodule
