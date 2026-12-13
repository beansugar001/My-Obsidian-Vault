`timescale 1ns / 1ps
`include "defines.v"

/* Phase 5 & Phase 6: Three-Stage Latency Measurement TB (20 / 100 / 1,000 independent runs).
 * Runs BOTH:
 *   - Standalone HAT (T1: enable_i -> valid_o)
 *   - Handler-wrapped mcu_security_system with Rev4 handler (T2: instruction_valid_i -> result_valid_o)
 * Supports:
 *   +N_RUNS=<20|100|1000>
 *   +OBJ_SZ=<16|64>
 *   +PRE_OFFSET=<0|2>   (number of dummy objects allocated before A0..A8 for single-variable slot-offset study)
 *   +REV_FREE=<0|1>     (0 = paper order A0..A7 then A8; 1 = reverse free order A8..A1 then A0)
 * Logs per-stage raw samples (including exact per-object A0..A7 breakdown!) for CSV/histogram/P99 calculation.
 */
module tb_phase5_latency_all;
    localparam [31:0] INST_HALLOC = {12'h0, 5'd1, 3'b001, 5'd3, 7'b0001011};
    localparam [31:0] INST_HFREE  = {12'h0, 5'd1, 3'b010, 5'd0, 7'b0001011};

    reg clk = 1'b0;
    reg rst_n = 1'b0;

    /* Standalone HAT (Rev5a or Rev3 or V0 selected at compile time) */
    reg m_en = 1'b0;
    reg [2:0] m_op = 3'b0;
    reg [31:0] m_addr = 32'h0;
    reg [15:0] m_size = 16'd16;
    reg [3:0]  m_tag  = 4'h1;
    wire [31:0] m_alloc_addr;
    wire m_valid, m_error, m_so, m_pf;
    wire [3:0] m_errc;
    wire [15:0] m_pg;

`ifdef REV5_MODE
    wire m_gm;
    mcu_memory_security_rev5 dut_mod (
        .clk(clk), .rst_n(rst_n),
        .enable_i(m_en), .operation_i(m_op), .addr_i(m_addr), .size_i(m_size), .tag_i(m_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(m_alloc_addr), .valid_o(m_valid), .error_o(m_error), .error_type_o(m_errc),
        .stack_overflow_o(m_so), .ptr_freed_o(m_pf), .ptr_gen_o(m_pg),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0),
        .ptr_gen_i(16'h0), .gen_check_en_i(1'b0), .ptr_gen_mismatch_o(m_gm)
    );
`else
    mcu_memory_security dut_mod (
        .clk(clk), .rst_n(rst_n),
        .enable_i(m_en), .operation_i(m_op), .addr_i(m_addr), .size_i(m_size), .tag_i(m_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(m_alloc_addr), .valid_o(m_valid), .error_o(m_error), .error_type_o(m_errc),
        .stack_overflow_o(m_so), .ptr_freed_o(m_pf), .ptr_gen_o(m_pg),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );
`endif

    /* Handler-wrapped system (Rev4 handler + HAT) */
    reg s_ivalid = 1'b0;
    reg [31:0] s_inst = 32'h0;
    reg [31:0] s_rs1 = 32'h0, s_rs2 = 32'h0;
    wire [31:0] s_res;
    wire [3:0] s_rtag, s_excc;
    wire s_rvalid, s_exc, s_so, s_pf;
    wire [15:0] s_pg;

    wire sec_en, sec_val, sec_err;
    wire [2:0] sec_op;
    wire [31:0] sec_addr, sec_alloc_addr;
    wire [15:0] sec_size;
    wire [3:0] sec_tag, sec_errc;

    memory_security_instruction_handler dut_hdr (
        .clk(clk), .rst_n(rst_n),
        .instruction_i(s_inst), .instruction_valid_i(s_ivalid),
        .rs1_data_i(s_rs1), .rs2_data_i(s_rs2), .rs1_tag_i(4'h0), .rs2_tag_i(4'h0),
        .security_enable_o(sec_en), .security_operation_o(sec_op),
        .security_addr_o(sec_addr), .security_size_o(sec_size), .security_tag_o(sec_tag),
        .security_valid_i(sec_val), .security_error_i(sec_err), .security_alloc_addr_i(sec_alloc_addr),
        .result_o(s_res), .result_tag_o(s_rtag), .result_valid_o(s_rvalid),
        .exception_o(s_exc), .exception_code_o(s_excc)
    );

`ifdef REV5_MODE
    wire s_gm;
    mcu_memory_security_rev5 dut_sys_hat (
        .clk(clk), .rst_n(rst_n),
        .enable_i(sec_en), .operation_i(sec_op), .addr_i(sec_addr), .size_i(sec_size), .tag_i(sec_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(sec_alloc_addr), .valid_o(sec_val), .error_o(sec_err), .error_type_o(sec_errc),
        .stack_overflow_o(s_so), .ptr_freed_o(s_pf), .ptr_gen_o(s_pg),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0),
        .ptr_gen_i(16'h0), .gen_check_en_i(1'b0), .ptr_gen_mismatch_o(s_gm)
    );
`else
    mcu_memory_security dut_sys_hat (
        .clk(clk), .rst_n(rst_n),
        .enable_i(sec_en), .operation_i(sec_op), .addr_i(sec_addr), .size_i(sec_size), .tag_i(sec_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(sec_alloc_addr), .valid_o(sec_val), .error_o(sec_err), .error_type_o(sec_errc),
        .stack_overflow_o(s_so), .ptr_freed_o(s_pf), .ptr_gen_o(s_pg),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );
`endif

    always #5 clk = ~clk;

    reg [1023:0] vcd_path, tag_name;
    integer n_runs, obj_sz, pre_offset, rev_free, r, i, idx_f;
    integer m_lat, s_lat;
    reg m_ok, s_ok;
    reg [31:0] A_m [0:15], A_s [0:15], tmp_a;

    task hard_reset;
    begin
        m_en = 1'b0; s_ivalid = 1'b0;
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (262) @(posedge clk);
    end
    endtask

    task do_mod(input [2:0] op, input [31:0] a, input [15:0] sz, output integer cyc, output reg ok, output [31:0] out_a);
    begin
        @(negedge clk);
        m_op = op; m_addr = a; m_size = sz; m_tag = 4'h1; m_en = 1'b1;
        @(posedge clk); #1; m_en = 1'b0;
        cyc = 1;
        while (!m_valid && !m_error && cyc < 400) begin @(posedge clk); #1; cyc = cyc + 1; end
        ok = m_valid && !m_error; out_a = m_alloc_addr;
        @(posedge clk); #1;
    end
    endtask

    task do_sys(input [31:0] inst, input [31:0] r1, input [31:0] r2, output integer cyc, output reg ok, output [31:0] out_a);
    begin
        @(negedge clk);
        s_inst = inst; s_rs1 = r1; s_rs2 = r2; s_ivalid = 1'b1;
        @(posedge clk); #1; s_ivalid = 1'b0;
        cyc = 1;
        while (!s_rvalid && !s_exc && cyc < 400) begin @(posedge clk); #1; cyc = cyc + 1; end
        ok = s_rvalid && !s_exc; out_a = s_res;
        @(posedge clk); #1;
    end
    endtask

    initial begin
        if (!$value$plusargs("N_RUNS=%d", n_runs)) n_runs = 20;
        if (!$value$plusargs("OBJ_SZ=%d", obj_sz)) obj_sz = 16;
        if (!$value$plusargs("PRE_OFFSET=%d", pre_offset)) pre_offset = 0;
        if (!$value$plusargs("REV_FREE=%d", rev_free)) rev_free = 0;
        if (!$value$plusargs("TAG=%s", tag_name)) tag_name = "rev5";
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_phase5_latency_all);
        end

        $display("LAT_HEADER,tag,run_idx,stage,obj_idx,t1_mod_cyc,t2_sys_cyc,m_ok,s_ok");

        for (r = 0; r < n_runs; r = r + 1) begin
            hard_reset();

            /* Optional pre-offset dummy allocations (for single-variable slot-position study) */
            for (i = 0; i < pre_offset; i = i + 1) begin
                do_mod(`OP_HALLOC, 32'h0, obj_sz[15:0], m_lat, m_ok, tmp_a);
                do_sys(INST_HALLOC, obj_sz, 32'h1, s_lat, s_ok, tmp_a);
            end

            /* Allocate 9 objects A0..A8 */
            for (i = 0; i < 9; i = i + 1) begin
                do_mod(`OP_HALLOC, 32'h0, obj_sz[15:0], m_lat, m_ok, A_m[i]);
                do_sys(INST_HALLOC, obj_sz, 32'h1, s_lat, s_ok, A_s[i]);
            end

            /* Stage A: Free 8 objects (fill quarantine queue to 8/8) */
            for (i = 0; i < 8; i = i + 1) begin
                idx_f = (rev_free == 1) ? (8 - i) : i;
                do_mod(`OP_HFREE, A_m[idx_f], 16'd0, m_lat, m_ok, tmp_a);
                do_sys(INST_HFREE, A_s[idx_f], 32'h0, s_lat, s_ok, tmp_a);
                $display("LAT_ROW,%0s,%0d,STAGE_A_FILL,%0d,%0d,%0d,%b,%b", tag_name, r, idx_f, m_lat, s_lat, m_ok, s_ok);
            end

            /* Stage B: 9th Free (full-queue FIFO eviction) */
            idx_f = (rev_free == 1) ? 0 : 8;
            do_mod(`OP_HFREE, A_m[idx_f], 16'd0, m_lat, m_ok, tmp_a);
            do_sys(INST_HFREE, A_s[idx_f], 32'h0, s_lat, s_ok, tmp_a);
            $display("LAT_ROW,%0s,%0d,STAGE_B_EVICT,%0d,%0d,%0d,%b,%b", tag_name, r, idx_f, m_lat, s_lat, m_ok, s_ok);

            /* Stage C: First halloc reuse */
            do_mod(`OP_HALLOC, 32'h0, obj_sz[15:0], m_lat, m_ok, tmp_a);
            do_sys(INST_HALLOC, obj_sz, 32'h2, s_lat, s_ok, tmp_a);
            $display("LAT_ROW,%0s,%0d,STAGE_C_REUSE,0,%0d,%0d,%b,%b", tag_name, r, m_lat, s_lat, m_ok, s_ok);
        end
        $display("LAT_DONE,tag=%0s,n_runs=%0d", tag_name, n_runs);
        $finish;
    end
endmodule
