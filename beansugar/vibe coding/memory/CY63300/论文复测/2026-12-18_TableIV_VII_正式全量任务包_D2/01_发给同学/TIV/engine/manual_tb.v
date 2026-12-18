`timescale 1ns/1ps
`include "defines.v"

/* Table IV Full-Scale 20-Round Passive-Monitor Full-CPU Testbench
 * - Instantiates the EXACT untouched Table IV Full-CPU RTL (tinyriscv + rib.v + 64KB ram.v +
 *   256-entry HAT + Rev4 handler + 8-entry LRU metacache_t4).
 * - ZERO modifications to RTL; ZERO hardcoded latencies; ZERO artificial wait cycles!
 * - Passive hardware monitors:
 *     * Empty-loop window (x31 == 1 -> 2): emp_cyc, emp_retired, emp_sec_stalls, emp_nsec_stalls
 *     * Warmup window (reset -> x31 == 1): wu_mc_hits, wu_mc_misses, wu_mc_refills, wu_commits_ls, wu_commits_ldm, wu_retired
 *     * Measured window (x31 == 3 -> 4): meas_cyc, net_cyc, t5, sec_stalls, t6, nsec_stalls,
 *       mc_hits, mc_misses, mc_refills, faults, commits_ls, commits_ldm, meas_retired, net_retired
 *     * Expanded passive X/Z monitor on bus, control, and MetaCache signals (post-reset).
 */
module tb_table_iv_full20;    reg clk = 1'b0;
    reg rst = 1'b0;

`ifndef BASE_MODE
integer aw=0,fw=0,ac=0,fc=0,am=0,fm=0;
integer hist[0:1023];
integer h,slot,at,ft;
initial for(h=0;h<1024;h=h+1) hist[h]=0;
always @(posedge clk) if(rst) begin
 if(dut.finish_op && dut.hfailed) $fatal(1,"operation failed");
 if(dut.u_regs.regs[31]==3) begin
  if(dut.lifecycle && !dut.finish_op) begin
   if(dut.alloc_ex) begin aw=aw+1;am=am+1;end
   else begin fw=fw+1;fm=fm+1;end
  end
  if(dut.finish_op) begin
   if(dut.alloc_ex) begin
    ac=ac+1; hist[aw+1]=hist[aw+1]+1;
    if(ac<=20) $display("ALLOC_SAMPLE %0d %0d %h",ac,aw+1,dut.hresult);
    aw=0;
   end else begin fc=fc+1;hist[512+fw+1]=hist[512+fw+1]+1;fw=0;end
  end
 end
end
`endif
`ifndef BASE_MODE
always @(posedge clk) if (rst && dut.alloc_ex && dut.finish_op) begin
 if (dut.hfailed !== 1'b0 || dut.final_reg_we !== 1'b1 || ^dut.hresult === 1'bx) $fatal(1,"allocation failed");
 $display("ALLOC_OK %h",dut.hresult);
end
`endif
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

    /* 64 KB Data RAM at 0x20000000..0x2000FFFF */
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
    integer max_cyc, cyc, i, xz_cnt, xz_ctrl_cnt, xz_bus_cnt, vcd_lite;
    reg [31:0] prev_x31;

    /* Snapshot registers */
    reg [63:0] t_emp_s, t_emp_e, t_meas_s, t_meas_e;
    reg [31:0] sec_emp_s, sec_emp_e, sec_meas_s, sec_meas_e;
    reg [31:0] nsec_emp_s, nsec_emp_e, nsec_meas_s, nsec_meas_e;
    reg [31:0] hit_s, hit_e, miss_s, miss_e, flt_s, flt_e, ls_s, ls_e, ldm_s, ldm_e;
    reg [31:0] refill_total, refill_wu, refill_s, refill_e;
    reg [31:0] retired_total, ret_wu, ret_emp_s, ret_emp_e, ret_meas_s, ret_meas_e;
    reg [31:0] wu_hits, wu_misses, wu_ls, wu_ldm;

    integer n_ops_reported, self_pass;

    wire [31:0] x31_val = dut.u_regs.regs[31];
    wire [31:0] x28_val = dut.u_regs.regs[28];
    wire [31:0] x29_val = dut.u_regs.regs[29];
    wire [31:0] x27_val = dut.u_regs.regs[27];

    /* Passive retired-instruction pulse: real non-NOP instruction completing EX stage */
    wire inst_retire_pulse = (dut.ie_inst_o != `INST_NOP) && !dut.freeze;

`ifdef BASE_MODE
    wire mc_refill_pulse = 1'b0;
`else
    wire mc_refill_pulse = dut.u_mc_t4.mc_refill_done_o;
`endif

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: missing +ROM"); $finish; end
        if (!$value$plusargs("BENCH=%s", bench_name)) bench_name = "unnamed";
        if (!$value$plusargs("CFG=%s", cfg_name)) cfg_name = "sehtag";
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 5000000;
        if (!$value$plusargs("VCD_LITE=%d", vcd_lite)) vcd_lite = 0;

        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            if (vcd_lite) begin
                $dumpvars(1, tb_table_iv_full20);

`ifndef BASE_MODE
                $dumpvars(0, dut.ie_inst_o, dut.ie_inst_addr_o, dut.freeze, dut.reject,
                          dut.lifecycle, dut.finish_op, dut.alloc_ex, dut.mc_hit, dut.mc_stall, dut.sec_stall_cnt, dut.non_sec_stall_cnt,
                          dut.mc_hit_cnt, dut.mc_miss_cnt, dut.commit_ls_cnt, dut.ldmeta_cnt);
                $dumpvars(0, dut.u_mc_t4.state, dut.u_mc_t4.mc_refill_done_o,
                          dut.u_mc_t4.query_addr_i, dut.u_mc_t4.en_i, dut.u_mc_t4.hat_found_i);
`endif
            end else begin
                $dumpvars(0, tb_table_iv_full20);
            end
        end

        for (i = 0; i < 4096; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);

        rst = 1'b0; repeat (4) @(negedge clk); rst = 1'b1;

        prev_x31 = 32'h0;
        xz_cnt = 0; xz_ctrl_cnt = 0; xz_bus_cnt = 0;
        t_emp_s = 0; t_emp_e = 0; t_meas_s = 0; t_meas_e = 0;
        sec_emp_s = 0; sec_emp_e = 0; sec_meas_s = 0; sec_meas_e = 0;
        nsec_emp_s = 0; nsec_emp_e = 0; nsec_meas_s = 0; nsec_meas_e = 0;
        hit_s = 0; hit_e = 0; miss_s = 0; miss_e = 0; flt_s = 0; flt_e = 0;
        ls_s = 0; ls_e = 0; ldm_s = 0; ldm_e = 0;
        refill_total = 0; refill_wu = 0; refill_s = 0; refill_e = 0;
        retired_total = 0; ret_wu = 0; ret_emp_s = 0; ret_emp_e = 0; ret_meas_s = 0; ret_meas_e = 0;
        wu_hits = 0; wu_misses = 0; wu_ls = 0; wu_ldm = 0;

        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;

            /* Expanded passive X/Z monitor */
            if ((^{m0_req, m0_we, fault_o, fault_code_o, dut.freeze, dut.reject,
                   dut.mc_hit, dut.mc_stall, s2_we, rib_hold, m1_addr, m1_rdata}) === 1'bx) begin
                xz_ctrl_cnt = xz_ctrl_cnt + 1;
            end
            if (m0_req && ((^m0_addr) === 1'bx || (m0_we && (^m0_wdata) === 1'bx))) begin
                xz_bus_cnt = xz_bus_cnt + 1;
            end
            xz_cnt = xz_ctrl_cnt + xz_bus_cnt;

            if (inst_retire_pulse) retired_total = retired_total + 32'd1;
            if (mc_refill_pulse)   refill_total  = refill_total  + 32'd1;

            if (x31_val !== prev_x31) begin
                prev_x31 = x31_val;
                if (x31_val == 32'd1) begin
                    t_emp_s    = cyc;
                    sec_emp_s  = dut.sec_stall_cnt;
                    nsec_emp_s = dut.non_sec_stall_cnt;
                    ret_emp_s  = retired_total;
                    /* Warmup summary snapshot right before empty loop */
                    wu_hits    = dut.mc_hit_cnt;
                    wu_misses  = dut.mc_miss_cnt;
                    refill_wu  = refill_total;
                    wu_ls      = dut.commit_ls_cnt;
                    wu_ldm     = dut.ldmeta_cnt;
                    ret_wu     = retired_total;
                end else if (x31_val == 32'd2) begin
                    t_emp_e    = cyc;
                    sec_emp_e  = dut.sec_stall_cnt;
                    nsec_emp_e = dut.non_sec_stall_cnt;
                    ret_emp_e  = retired_total;
                end else if (x31_val == 32'd3) begin
                    t_meas_s    = cyc;
                    sec_meas_s  = dut.sec_stall_cnt;
                    nsec_meas_s = dut.non_sec_stall_cnt;
                    hit_s       = dut.mc_hit_cnt;
                    miss_s      = dut.mc_miss_cnt;
                    refill_s    = refill_total;
                    flt_s       = dut.fault_cnt_r;
                    ls_s        = dut.commit_ls_cnt;
                    ldm_s       = dut.ldmeta_cnt;
                    ret_meas_s  = retired_total;
                end else if (x31_val == 32'd4) begin
                    t_meas_e    = cyc;
                    sec_meas_e  = dut.sec_stall_cnt;
                    nsec_meas_e = dut.non_sec_stall_cnt;
                    hit_e       = dut.mc_hit_cnt;
                    miss_e      = dut.mc_miss_cnt;
                    refill_e    = refill_total;
                    flt_e       = dut.fault_cnt_r;
                    ls_e        = dut.commit_ls_cnt;
                    ldm_e       = dut.ldmeta_cnt;
                    ret_meas_e  = retired_total;
                end else if (x31_val == 32'd5) begin
                    n_ops_reported = x28_val;
                    self_pass      = x29_val;
                    $display("T4F20_RESULT,bench=%0s,cfg=%0s,n_ops=%0d,pass=%0d,aux=0x%08x,t_emp_s=%0d,t_emp_e=%0d,emp_cyc=%0d,t_meas_s=%0d,t_meas_e=%0d,meas_cyc=%0d,net_cyc=%0d,t5_cyc_per_op=%.6f,sec_stalls=%0d,t6_sec_per_op=%.6f,nsec_stalls=%0d,mc_hits=%0d,mc_misses=%0d,mc_refills=%0d,faults=%0d,commits_ls=%0d,commits_ldm=%0d,emp_retired=%0d,meas_retired=%0d,net_retired=%0d,wu_mc_hits=%0d,wu_mc_misses=%0d,wu_mc_refills=%0d,wu_commits_ls=%0d,wu_commits_ldm=%0d,wu_retired=%0d,xz=%0d,xz_ctrl=%0d,xz_bus=%0d,total_cyc=%0d",
                        bench_name, cfg_name, n_ops_reported, self_pass, x27_val,
                        t_emp_s, t_emp_e, (t_emp_e - t_emp_s),
                        t_meas_s, t_meas_e, (t_meas_e - t_meas_s),
                        ((t_meas_e - t_meas_s) - (t_emp_e - t_emp_s)),
                        (n_ops_reported > 0) ? ((((t_meas_e - t_meas_s) - (t_emp_e - t_emp_s)) * 1.0) / n_ops_reported) : -1.0,
                        (sec_meas_e - sec_meas_s),
                        (n_ops_reported > 0) ? (((sec_meas_e - sec_meas_s) * 1.0) / n_ops_reported) : -1.0,
                        (nsec_meas_e - nsec_meas_s) - (nsec_emp_e - nsec_emp_s),
                        (hit_e - hit_s), (miss_e - miss_s), (refill_e - refill_s),
                        (flt_e - flt_s),
                        (ls_e - ls_s), (ldm_e - ldm_s),
                        (ret_emp_e - ret_emp_s), (ret_meas_e - ret_meas_s),
                        ((ret_meas_e - ret_meas_s) - (ret_emp_e - ret_emp_s)),
                        wu_hits, wu_misses, refill_wu, wu_ls, wu_ldm, ret_wu,
                        xz_cnt, xz_ctrl_cnt, xz_bus_cnt, cyc);
                    `ifndef BASE_MODE
                    $display("CSR %d %d %d %d %d %d %d %d %d %d",dut.u_regs.regs[25],dut.u_regs.regs[26],sec_meas_s,sec_meas_e,ac,fc,am,fm,dut.u_hat.u_hat_par.live_count,dut.u_hat.u_hat_par.quarantine_count);
                    for(h=0;h<1024;h=h+1) if(hist[h]>0) $display("HIST %d %d",h,hist[h]);
                    `endif
                    $finish;
                end
            end
        end
        $display("T4F20_TIMEOUT,bench=%0s,cfg=%0s,cyc=%0d,x31=%0d,pc=0x%08x", bench_name, cfg_name, max_cyc, x31_val, m1_addr);
        $finish;
    end
endmodule



