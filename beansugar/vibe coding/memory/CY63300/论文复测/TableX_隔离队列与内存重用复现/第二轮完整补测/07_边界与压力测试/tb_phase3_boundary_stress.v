`timescale 1ns / 1ps
`include "defines.v"

/* Phase 3: Boundary, Wrap-Around, Multi-Size, 5-Seed x 1000-Op Differential Stress,
 * and 16-bit Generation Wrap Testbench.
 * Mode 0 (+MODE=0): Deterministic boundary suite (Q depth 0..9, DF cache 0..5, sizes 16/32/64/128,
 *                   10x continuous reuse, 4x full circular Q wrap, cold reset, 16-bit gen 0xFFFF->0x0000).
 * Mode 1 (+MODE=1 +OPS_FILE=<hex> +N_OPS=1000): Exact replay of Python-generated mixed op stream
 *                   logging every op result (valid, err_code, addr, q_count, q_head, q_tail, bitmap, gen, cycles)
 *                   for step-by-step differential comparison against TableXRefModelV2!
 */
module tb_phase3_boundary_stress;
    reg clk = 1'b0;
    reg rst_n = 1'b0;

    reg enable_i = 1'b0;
    reg [2:0] operation_i = 3'b000;
    reg [31:0] addr_i = 32'h0;
    reg [15:0] size_i = 16'd16;
    reg [3:0]  tag_i  = 4'h1;
    reg [15:0] ptr_gen_i = 16'h0;
    reg        gen_check_en_i = 1'b0;

    wire [31:0] alloc_addr_o;
    wire valid_o, error_o, so_o, pf_o, gen_mm_o;
    wire [3:0] error_type_o;
    wire [15:0] ptr_gen_o;

`ifdef REV5_MODE
    mcu_memory_security_rev5 dut (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o),
        .error_o(error_o), .error_type_o(error_type_o),
        .stack_overflow_o(so_o),
        .ptr_freed_o(pf_o), .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0),
        .ptr_gen_i(ptr_gen_i), .gen_check_en_i(gen_check_en_i),
        .ptr_gen_mismatch_o(gen_mm_o)
    );
`else
    mcu_memory_security dut (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o),
        .error_o(error_o), .error_type_o(error_type_o),
        .stack_overflow_o(so_o),
        .ptr_freed_o(pf_o), .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );
    assign gen_mm_o = 1'b0;
`endif

    always #5 clk = ~clk;

    /* Replay stream memory: 3 words per op: [op_code, addr, (gen<<16)|size] */
    reg [31:0] ops_mem [0:5999];
    reg [1023:0] ops_file, tag_name;
    integer mode, n_ops, i, k, r, lat, pass_cnt, fail_cnt, xz_cnt;
    reg op_ok, op_err;
    reg [3:0] op_errc;
    reg [31:0] op_res;
    reg [31:0] A [0:31];
    reg [31:0] cur_a, reuse_a;
    reg [15:0] cur_sz, cur_gen;
    reg [2:0]  cur_op;

    task hard_reset;
    begin
        enable_i = 1'b0; operation_i = 3'b0; addr_i = 32'h0; size_i = 16'd16; tag_i = 4'h1;
        ptr_gen_i = 16'h0; gen_check_en_i = 1'b0;
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (262) @(posedge clk);
    end
    endtask

    task do_op(input [2:0] op, input [31:0] a, input [15:0] sz, input [3:0] tg, input [15:0] g_in, input g_en);
    begin
        @(negedge clk);
        operation_i = op; addr_i = a; size_i = sz; tag_i = tg;
        ptr_gen_i = g_in; gen_check_en_i = g_en; enable_i = 1'b1;
        @(posedge clk); #1; enable_i = 1'b0;
        lat = 1;
        while (!valid_o && !error_o && lat < 400) begin @(posedge clk); #1; lat = lat + 1; end
        if ((^valid_o === 1'bx) || (^error_o === 1'bx)) xz_cnt = xz_cnt + 1;
        op_ok = valid_o; op_err = error_o; op_errc = error_type_o; op_res = alloc_addr_o;
        @(posedge clk); #1;
        gen_check_en_i = 1'b0;
    end
    endtask

    task chk(input [383:0] name, input integer cond);
    begin
        if (cond === 1) begin pass_cnt = pass_cnt + 1; $display("B_PASS,%0s", name); end
        else begin fail_cnt = fail_cnt + 1; $display("B_FAIL,%0s", name); end
    end
    endtask

    integer q_ok, sz_list [0:3], si, wrap_ok, reuse_ok;

    initial begin
        mode = 0; n_ops = 1000;
        if (!$value$plusargs("MODE=%d", mode)) mode = 0;
        if (!$value$plusargs("N_OPS=%d", n_ops)) n_ops = 1000;
        if (!$value$plusargs("TAG=%s", tag_name)) tag_name = "rev5";

        pass_cnt = 0; fail_cnt = 0; xz_cnt = 0;

        if (mode == 0) begin
            /* 1. Quarantine depth 0,1,2,3,4,5,6,7,8 + 9th free */
            hard_reset();
            chk("B01_Q_DEPTH_0", (dut.quarantine_count == 4'd0 && dut.quarantine_head == 3'd0 && dut.quarantine_tail == 3'd0));
            for (i = 0; i < 10; i = i + 1) begin
                do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[i] = op_res;
            end
            q_ok = 1;
            for (i = 0; i < 8; i = i + 1) begin
                do_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
                if (!op_ok || dut.quarantine_count != (i + 1)) q_ok = 0;
            end
            chk("B02_Q_DEPTH_1_TO_8_EXACT", (q_ok == 1 && dut.quarantine_count == 4'd8));
            /* 9th free -> count stays 8, head=1 (A1), A0 evicted MEM_FREED */
            do_op(`OP_HFREE, A[8], 16'd0, 4'h0, 16'h0, 1'b0);
            chk("B03_Q_9TH_FREE_EVICTS_A0",
                (op_ok && dut.quarantine_count == 4'd8 && dut.quarantine_head == 3'd1 &&
                 dut.quarantine_queue[1] == A[1] && dut.hat_table[0][9:8] == `MEM_FREED));

            /* 2. Recent-free table capacity 0, 1, 3, 4, 5 */
            hard_reset();
            chk("B04_DF_CACHE_0_INIT", (dut.last_freed_ptr == 2'd0 && dut.last_freed_addrs[0] == 32'h0));
            for (i = 0; i < 6; i = i + 1) begin
                do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[i] = op_res;
            end
            do_op(`OP_HFREE, A[0], 16'd0, 4'h0, 16'h0, 1'b0);
            chk("B05_DF_CACHE_1", (dut.last_freed_ptr == 2'd1 && dut.last_freed_addrs[0] == A[0]));
            do_op(`OP_HFREE, A[1], 16'd0, 4'h0, 16'h0, 1'b0);
            do_op(`OP_HFREE, A[2], 16'd0, 4'h0, 16'h0, 1'b0);
            chk("B06_DF_CACHE_3", (dut.last_freed_ptr == 2'd3 && dut.last_freed_addrs[2] == A[2]));
            do_op(`OP_HFREE, A[3], 16'd0, 4'h0, 16'h0, 1'b0);
            chk("B07_DF_CACHE_4_WRAP_PTR0", (dut.last_freed_ptr == 2'd0 && dut.last_freed_addrs[3] == A[3]));
            do_op(`OP_HFREE, A[4], 16'd0, 4'h0, 16'h0, 1'b0);
            chk("B08_DF_CACHE_5_OVERWRITES_SLOT0", (dut.last_freed_ptr == 2'd1 && dut.last_freed_addrs[0] == A[4]));
            /* A0 was evicted from df_cache[0], yet double-free on A0 MUST still be caught via quarantine_queue! */
            do_op(`OP_HFREE, A[0], 16'd0, 4'h0, 16'h0, 1'b0);
            chk("B09_DF_BEYOND_DFCACHE_CAUGHT_BY_QUAR", (!op_ok && op_err && op_errc == `ERR_DOUBLE_FREE));

            /* 3. Object sizes 16, 32, 64, 128 B */
            sz_list[0] = 16; sz_list[1] = 32; sz_list[2] = 64; sz_list[3] = 128;
            for (si = 0; si < 4; si = si + 1) begin
                hard_reset();
                for (i = 0; i < 9; i = i + 1) begin
                    do_op(`OP_HALLOC, 32'h0, sz_list[si][15:0], 4'h1, 16'h0, 1'b0); A[i] = op_res;
                end
                for (i = 0; i < 9; i = i + 1) begin
                    do_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
                end
                do_op(`OP_HALLOC, 32'h0, sz_list[si][15:0], 4'h2, 16'h0, 1'b0);
                $display("SIZE_SENS,sz=%0d,reuse_addr=0x%08x,expect=0x%08x,gen=%0d,lat=%0d",
                    sz_list[si], op_res, A[0], dut.ptr_alloc_count[0], lat);
                chk("B10_SIZE_SENS_PASS", (op_ok && op_res == A[0] && dut.ptr_alloc_count[0] == 16'd2 && lat == 3));
            end

            /* 4 & 5. Continuous reuse (10 rounds on same address) + 4 full FIFO circular wrap revolutions (32 evictions) */
            hard_reset();
            for (i = 0; i < 9; i = i + 1) begin
                do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[i] = op_res;
            end
            for (i = 0; i < 8; i = i + 1) begin
                do_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
            end
            /* Now A0..A7 in Q (len=8), A8 live. Perform 36 cycles of (free live -> alloc evicted) = 4.5 full Q wraps! */
            cur_a = A[8];
            wrap_ok = 1;
            for (r = 0; r < 36; r = r + 1) begin
                do_op(`OP_HFREE, cur_a, 16'd0, 4'h0, 16'h0, 1'b0);
                if (!op_ok || dut.quarantine_count != 4'd8) wrap_ok = 0;
                do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0);
                if (!op_ok || dut.quarantine_count != 4'd8) wrap_ok = 0;
                cur_a = op_res;
            end
            /* After 36 cycles over 9 objects (36 / 9 = 4 full rotations), slot 0 has been allocated 1 + 4 = 5 times! */
            $display("WRAP_INFO,wrap_ok=%0d,q_count=%0d,q_head=%0d,q_tail=%0d,slot0_gen=%0d",
                wrap_ok, dut.quarantine_count, dut.quarantine_head, dut.quarantine_tail, dut.ptr_alloc_count[0]);
            chk("B11_36_ROUND_4_REVOLUTIONS_FIFO_WRAP_AND_REUSE",
                (wrap_ok == 1 && dut.quarantine_count == 4'd8 && dut.ptr_alloc_count[0] == 16'd5));

            /* 6. Cold reset mid-saturation */
            hard_reset();
            chk("B12_COLD_RESET_CLEAN",
                (dut.quarantine_count == 4'd0 && dut.quarantine_head == 3'd0 &&
                 dut.memory_pool_bitmap == 32'h0 && dut.ptr_alloc_count[0] == 16'd0 &&
                 dut.last_freed_addrs[0] == 32'h0));

            /* 9. Supplementary boundary study: 16-bit generation counter wrap 0xFFFF -> 0x0000
             * (Explicitly labeled supplementary study — uses direct init of counter to 0xFFFF ONLY to avoid 65535*9 cycles) */
            hard_reset();
            for (i = 0; i < 9; i = i + 1) begin
                do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[i] = op_res;
            end
            dut.ptr_alloc_count[0] = 16'hFFFF;
            /* Re-sync checksum for slot 0 after setting counter to 0xFFFF so legal free passes */
            dut.hat_table[0][3:0] = (A[0][3:0] ^ A[0][11:8]) ^ (16'd16 & 4'hF) ^ 4'h1 ^ 4'hF;
            for (i = 0; i < 9; i = i + 1) begin
                do_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
            end
            do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0);
            $display("GEN_WRAP_INFO,alloc_ok=%b,addr=0x%08x,gen_after_wrap=0x%04x", op_ok, op_res, dut.ptr_alloc_count[0]);
            /* Validate with old gen=0xFFFF AND with wrapped gen=0x0000 under Eq.9 (C_alloc > C_free fails at 0!) */
            do_op(`OP_VALIDATE_PTR, A[0], 16'd0, 4'h0, 16'hFFFF, 1'b1);
            $display("GEN_WRAP_VAL_OLD_FFFF,ok=%b,err=%b,errc=0x%x", op_ok, op_err, op_errc);
            chk("B13_GEN_WRAP_0XFFFF_TO_0X0000_DETECTS_OLD_FFFF", (dut.ptr_alloc_count[0] == 16'h0000 && op_err && op_errc == `ERR_GEN_MISMATCH));
            do_op(`OP_VALIDATE_PTR, A[0], 16'd0, 4'h0, 16'h0000, 1'b1);
            $display("GEN_WRAP_VAL_CUR_0000,ok=%b,err=%b,errc=0x%x", op_ok, op_err, op_errc);
            chk("B14_GEN_WRAP_0X0000_CAUGHT_BY_EQ9_ALLOC_GT_FREE", (op_err && op_errc == `ERR_GEN_MISMATCH));

            chk("B15_ZERO_XZ", (xz_cnt == 0));
            $display("BOUNDARY_SUMMARY,pass=%0d,fail=%0d,xz=%0d", pass_cnt, fail_cnt, xz_cnt);
        end else begin
            /* MODE 1: Replay exact 1,000-op mixed stream for SW vs RTL differential comparison */
            if (!$value$plusargs("OPS_FILE=%s", ops_file)) begin $display("ERR: missing OPS_FILE"); $finish; end
            $readmemh(ops_file, ops_mem);
            hard_reset();
            $display("DIFF_HEADER,seq,op,req_addr,req_gen,valid,err,err_code,out_addr,q_count,q_head,q_tail,bitmap,cycles");
            for (i = 0; i < n_ops; i = i + 1) begin
                cur_op  = ops_mem[i*3 + 0][2:0];
                cur_a   = ops_mem[i*3 + 1];
                cur_sz  = ops_mem[i*3 + 2][15:0];
                cur_gen = ops_mem[i*3 + 2][31:16];
                do_op(cur_op, cur_a, cur_sz, 4'h1, cur_gen, (cur_op == `OP_VALIDATE_PTR));
                $display("DIFF_ROW,%0d,%0d,0x%08x,%0d,%b,%b,0x%x,0x%08x,%0d,%0d,%0d,0x%08x,%0d",
                    i, cur_op, cur_a, cur_gen, op_ok, op_err, op_errc,
                    (cur_op == `OP_HALLOC && op_ok) ? op_res : 32'h0,
                    dut.quarantine_count, dut.quarantine_head, dut.quarantine_tail,
                    dut.memory_pool_bitmap, lat);
            end
            $display("DIFF_DONE,tag=%0s,n_ops=%0d,xz=%0d", tag_name, n_ops, xz_cnt);
        end
        $finish;
    end
endmodule
