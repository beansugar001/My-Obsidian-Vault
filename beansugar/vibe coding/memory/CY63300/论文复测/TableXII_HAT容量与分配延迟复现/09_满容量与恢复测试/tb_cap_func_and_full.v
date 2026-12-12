`timescale 1ns / 1ps
`include "defines.v"

`ifndef CAP
`define CAP 256
`endif
`ifndef POOL_BLKS
`define POOL_BLKS `CAP
`endif

/* Phase 3 & Phase 9: Comprehensive Capacity, Functional Correctness, Full-Table, Quarantine Recovery,
 * and Table X Regression Testbench for parameterized V2 / V3 across CAP in {64, 128, 256, 512}.
 */
module tb_cap_func_and_full;
    localparam integer CAP_N = `CAP;
    localparam integer POOL_N = `POOL_BLKS;

    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg enable_i = 1'b0;
    reg [2:0] operation_i = 3'b000;
    reg [`ADDR_WIDTH-1:0] addr_i = 32'h0;
    reg [`SIZE_WIDTH-1:0] size_i = 16'h0;
    reg [`TAG_WIDTH-1:0]  tag_i  = 4'h0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h20007FF0;
    reg [`ADDR_WIDTH-1:0] ptr_query_addr_i = 32'h0;
    reg ptr_query_en_i = 1'b0;

    wire [`ADDR_WIDTH-1:0] alloc_addr_o;
    wire valid_o, error_o, stack_overflow_o, ptr_freed_o;
    wire [3:0] error_type_o;
    wire [`GEN_WIDTH-1:0] ptr_gen_o;

    mcu_memory_security #(
        .HAT_ENTRIES(CAP_N),
        .POOL_BLOCKS(POOL_N),
        .POOL_BLOCK_SIZE(16'd256)
    ) dut (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i),
        .stack_ptr_i(stack_ptr_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o),
        .error_o(error_o), .error_type_o(error_type_o),
        .stack_overflow_o(stack_overflow_o),
        .ptr_freed_o(ptr_freed_o), .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(ptr_query_addr_i), .ptr_query_en_i(ptr_query_en_i)
    );

    always #5 clk = ~clk;

    reg [`ADDR_WIDTH-1:0] saved_addrs [0:1023];
    reg [1023:0] vcd_path;
    integer i, j, lat, ok_cnt, dup_cnt, xz_cnt;
    integer pass_cnt, fail_cnt;
    integer eff_cap;
    reg op_ok, op_err;
    reg [3:0] op_errc;
    reg [`ADDR_WIDTH-1:0] op_addr;
    integer op_lat;

    task automatic do_op(
        input [2:0] op,
        input [`ADDR_WIDTH-1:0] a,
        input [`SIZE_WIDTH-1:0] sz,
        input [`TAG_WIDTH-1:0] tg
    );
    begin
        @(negedge clk);
        operation_i = op; addr_i = a; size_i = sz; tag_i = tg; enable_i = 1'b1;
        @(posedge clk); #1;
        enable_i = 1'b0;
        op_lat = 1;
        while (!valid_o && !error_o && op_lat < (CAP_N + 64)) begin
            @(posedge clk); #1;
            op_lat = op_lat + 1;
        end
        if ((^valid_o === 1'bx) || (^error_o === 1'bx) || (^alloc_addr_o === 1'bx)) begin
            xz_cnt = xz_cnt + 1;
        end
        op_ok   = valid_o;
        op_err  = error_o;
        op_errc = error_type_o;
        op_addr = alloc_addr_o;
        @(posedge clk); #1;
    end
    endtask

    task automatic check_assert(input [255:0] name, input integer cond);
    begin
        if (cond) begin
            pass_cnt = pass_cnt + 1;
            $display("CHECK_PASS,%0s", name);
        end else begin
            fail_cnt = fail_cnt + 1;
            $display("CHECK_FAIL,%0s", name);
        end
    end
    endtask

    initial begin
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_cap_func_and_full);
        end

        pass_cnt = 0; fail_cnt = 0; xz_cnt = 0;
        eff_cap = (CAP_N < POOL_N) ? CAP_N : POOL_N;

        /* 1. Reset & INIT check */
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (CAP_N + 12) @(posedge clk);
        check_assert("T01_RESET_STATE_IDLE_ZERO", (dut.state == 3'b000 && dut.live_count == 0 && dut.quarantine_count == 0));

        /* 2. Fill all eff_cap objects */
        ok_cnt = 0;
        for (i = 0; i < eff_cap; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1);
            if (op_ok) begin
                saved_addrs[i] = op_addr;
                ok_cnt = ok_cnt + 1;
            end
            if (i == 0) check_assert("T02_FIRST_ALLOC", (op_ok && op_addr == 32'h20000000 && dut.live_count == 1));
            if (i == (eff_cap/2 - 1)) check_assert("T03_REACH_50PCT", (op_ok && dut.live_count == eff_cap/2));
            if (i == ((eff_cap*3)/4 - 1)) check_assert("T04_REACH_75PCT", (op_ok && dut.live_count == (eff_cap*3)/4));
            if (i == ((eff_cap*9)/10 - 1)) check_assert("T05_REACH_90PCT", (op_ok && dut.live_count == (eff_cap*9)/10));
            if (i == (eff_cap - 2)) check_assert("T06_REACH_N_MINUS_1", (op_ok && dut.live_count == eff_cap - 1));
            if (i == (eff_cap - 1)) check_assert("T07_REACH_100PCT_NO_WRAP", (op_ok && dut.live_count == eff_cap));
        end

        /* Duplicate / overlap check */
        dup_cnt = 0;
        for (i = 0; i < eff_cap; i = i + 1) begin
            for (j = i + 1; j < eff_cap; j = j + 1) begin
                if (saved_addrs[i] == saved_addrs[j]) dup_cnt = dup_cnt + 1;
                if ((saved_addrs[i] < saved_addrs[j] + 64) && (saved_addrs[j] < saved_addrs[i] + 64))
                    dup_cnt = dup_cnt + 1;
            end
        end
        check_assert("T08_ZERO_DUPLICATE_OR_OVERLAP", (ok_cnt == eff_cap && dup_cnt == 0));

        /* 3. Full-capacity rejection (N+1) */
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1);
        if (CAP_N <= POOL_N) begin
            check_assert("T09_FULL_REJECT_ERR_HAT_FULL", (!op_ok && op_err && op_errc == `ERR_HAT_FULL && dut.live_count == eff_cap));
        end else begin
            check_assert("T09_FULL_REJECT_ERR_POOL_EXHAUSTED", (!op_ok && op_err && op_errc == `ERR_POOL_EXHAUSTED && dut.live_count == eff_cap));
        end
        $display("FULL_REJECT_DETAIL,cap=%0d,pool=%0d,valid=%b,err=%b,err_code=0x%x,lat=%0d,live=%0d",
            CAP_N, POOL_N, op_ok, op_err, op_errc, op_lat, dut.live_count);

        /* 4. Existing live metadata intact after rejection */
        do_op(`OP_VALIDATE_PTR, saved_addrs[0], 16'd0, 4'h0);
        check_assert("T10A_META_INTACT_SLOT0", (op_ok && !op_err));
        do_op(`OP_VALIDATE_PTR, saved_addrs[eff_cap/2], 16'd0, 4'h0);
        check_assert("T10B_META_INTACT_MID", (op_ok && !op_err));
        do_op(`OP_VALIDATE_PTR, saved_addrs[eff_cap-1], 16'd0, 4'h0);
        check_assert("T10C_META_INTACT_LAST", (op_ok && !op_err));

        /* Only run quarantine & recovery test when CAP_N == POOL_N */
        if (CAP_N == POOL_N) begin
            /* 5. Free 8 objects (fill quarantine depth 8) */
            ok_cnt = 0;
            for (i = 0; i < 8; i = i + 1) begin
                do_op(`OP_HFREE, saved_addrs[i], 16'd0, 4'h0);
                if (op_ok) ok_cnt = ok_cnt + 1;
            end
            check_assert("T11_FREE_8_FILL_QUARANTINE", (ok_cnt == 8 && dut.live_count == CAP_N - 8 && dut.quarantine_count == 8));

            /* UAF check on quarantined A0 */
            do_op(`OP_VALIDATE_PTR, saved_addrs[0], 16'd0, 4'h0);
            check_assert("T12_UAF_REJECT_QUARANTINED_A0", (!op_ok && op_err && op_errc == `ERR_USE_AFTER_FREE));

            /* Double-free check on quarantined A0 */
            do_op(`OP_HFREE, saved_addrs[0], 16'd0, 4'h0);
            check_assert("T13_DOUBLE_FREE_REJECT_A0", (!op_ok && op_err && op_errc == `ERR_DOUBLE_FREE));

            /* Alloc while all 8 freed slots are quarantined */
            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1);
            $display("QUAR_ONLY_ALLOC,cap=%0d,valid=%b,err=%b,err_code=0x%x,addr=0x%08x,live=%0d,qcnt=%0d",
                CAP_N, op_ok, op_err, op_errc, op_addr, dut.live_count, dut.quarantine_count);
            check_assert("T14_QUARANTINE_BLOCKS_PREMATURE_REUSE", (!op_ok && op_err && op_errc == `ERR_HAT_FULL && dut.quarantine_count == 8));

            /* Free 9th object A8 -> evicts A0 -> alloc recovers with A0 and gen=2 */
            do_op(`OP_HFREE, saved_addrs[8], 16'd0, 4'h0);
            check_assert("T15_FREE_9TH_EVICTS_A0", (op_ok && dut.live_count == CAP_N - 9 && dut.quarantine_count == 8));

            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1);
            $display("RECOVERY_ALLOC,cap=%0d,valid=%b,err=%b,addr=0x%08x,expect=0x%08x,gen0=%0d,live=%0d",
                CAP_N, op_ok, op_err, op_addr, saved_addrs[0], dut.ptr_alloc_count[0], dut.live_count);
            check_assert("T16_RECOVERY_REUSES_A0_GEN2", (op_ok && op_addr == saved_addrs[0] && dut.ptr_alloc_count[0] == 16'd2 && dut.live_count == CAP_N - 8));

            /* Re-free recovered A0 legally (Table X Rev3 regression) */
            do_op(`OP_HFREE, saved_addrs[0], 16'd0, 4'h0);
            check_assert("T17_LEGAL_REFREE_NO_FALSE_DF", (op_ok && !op_err));

            /* Multi-round alloc/free (20 rounds) */
            ok_cnt = 0;
            for (i = 0; i < 20; i = i + 1) begin
                do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1);
                if (op_ok) begin
                    do_op(`OP_HFREE, op_addr, 16'd0, 4'h0);
                    if (op_ok) ok_cnt = ok_cnt + 1;
                end
            end
            check_assert("T18_MULTI_ROUND_20_CYCLES", (ok_cnt == 20));

            /* Final reset check */
            rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
            repeat (CAP_N + 12) @(posedge clk);
            check_assert("T19_POST_RESET_CLEAN", (dut.state == 3'b000 && dut.live_count == 0 && dut.quarantine_count == 0));
        end

        check_assert("T20_ZERO_XZ_VALUES", (xz_cnt == 0));
        $display("CAP_FUNC_SUMMARY,cap=%0d,pool=%0d,pass=%0d,fail=%0d,xz=%0d", CAP_N, POOL_N, pass_cnt, fail_cnt, xz_cnt);
        $finish;
    end
endmodule
