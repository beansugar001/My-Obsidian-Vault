`timescale 1ns / 1ps
`include "defines.v"

/* Phase 4A: Standalone mcu_memory_security Cycle Latency Benchmark
 * Pre-defined protocol (NO artificial waits, NO selective filtering):
 *   - Part 1: 20 independent clean-reset trials of:
 *       alloc A0..A8 (9 ops) -> free A0..A7 (8 ops, fill) -> free A8 (1 op, evict) -> alloc reuse (1 op)
 *   - Part 2: Steady-state quarantine_long_run (matching quarantine_saturation.c:59-64):
 *       Fill 9 objects & free 9 objects -> 16 warm-up (halloc+hfree) pairs -> 200 measured (halloc+hfree) pairs
 * Emits machine-parseable LAT,<stage>,<sample_idx>,<cycles>,<ok>,<err>,<err_code>,<addr>
 */
module tb_table_x_latency_mod;
    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg enable_i = 1'b0;
    reg [2:0] operation_i = 3'b000;
    reg [`ADDR_WIDTH-1:0] addr_i = 32'h0;
    reg [`SIZE_WIDTH-1:0] size_i = 16'h0;
    reg [`TAG_WIDTH-1:0]  tag_i  = 4'h0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h20007FF0;

    wire [`ADDR_WIDTH-1:0] alloc_addr_o;
    wire valid_o, error_o, stack_overflow_o, ptr_freed_o;
    wire [3:0] error_type_o;
    wire [`GEN_WIDTH-1:0] ptr_gen_o;

    mcu_memory_security dut (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i),
        .stack_ptr_i(stack_ptr_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o),
        .error_o(error_o), .error_type_o(error_type_o),
        .stack_overflow_o(stack_overflow_o),
        .ptr_freed_o(ptr_freed_o), .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );

    always #5 clk = ~clk;

    task hard_reset;
        begin
            enable_i = 1'b0; operation_i = 3'b000; addr_i = 32'h0; size_i = 16'h0; tag_i = 4'h0;
            rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
            repeat (260) @(posedge clk);
        end
    endtask

    task do_op(
        input [2:0] op, input [31:0] a, input [15:0] sz, input [3:0] tg,
        output integer lat, output reg ok, output reg err, output [3:0] ec, output [31:0] res
    );
        begin
            @(negedge clk);
            operation_i = op; addr_i = a; size_i = sz; tag_i = tg; enable_i = 1'b1;
            @(posedge clk); #1;
            enable_i = 1'b0;
            lat = 1;
            while (!valid_o && !error_o && lat < 400) begin
                @(posedge clk); #1;
                lat = lat + 1;
            end
            ok = valid_o; err = error_o; ec = error_type_o; res = alloc_addr_o;
            @(posedge clk); #1;
        end
    endtask

    integer t, i, lat;
    reg ok, err;
    reg [3:0] ec;
    reg [31:0] res, xaddr;
    reg [31:0] A [0:10];

    initial begin
        $display("LAT_HEADER,stage,idx,cycles,valid,error,err_code,addr");

        /* Part 1: 20 independent trials */
        for (t = 0; t < 20; t = t + 1) begin
            hard_reset();
            for (i = 0; i < 9; i = i + 1) begin
                do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, lat, ok, err, ec, res);
                A[i] = res;
                $display("LAT,init_alloc,%0d,%0d,%b,%b,0x%x,0x%08x", t*9 + i, lat, ok, err, ec, res);
            end
            for (i = 0; i < 8; i = i + 1) begin
                do_op(`OP_HFREE, A[i], 16'd0, 4'h0, lat, ok, err, ec, res);
                $display("LAT,fill_free_A0_A7,%0d,%0d,%b,%b,0x%x,0x%08x", t*8 + i, lat, ok, err, ec, A[i]);
            end
            do_op(`OP_HFREE, A[8], 16'd0, 4'h0, lat, ok, err, ec, res);
            $display("LAT,evict_free_A8,%0d,%0d,%b,%b,0x%x,0x%08x", t, lat, ok, err, ec, A[8]);

            do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h2, lat, ok, err, ec, res);
            $display("LAT,reuse_alloc_A0,%0d,%0d,%b,%b,0x%x,0x%08x", t, lat, ok, err, ec, res);
        end

        /* Part 2: Steady-state quarantine_long_run (16 warm-up + 200 measured pairs) */
        hard_reset();
        for (i = 0; i < 9; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, lat, ok, err, ec, res);
            A[i] = res;
        end
        for (i = 0; i < 9; i = i + 1) begin
            do_op(`OP_HFREE, A[i], 16'd0, 4'h0, lat, ok, err, ec, res);
        end
        /* Warm-up: 16 alloc+free pairs */
        for (i = 0; i < 16; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, lat, ok, err, ec, xaddr);
            do_op(`OP_HFREE, xaddr, 16'd0, 4'h0, lat, ok, err, ec, res);
        end
        /* Formal measurement: 200 alloc+free pairs */
        for (i = 0; i < 200; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, lat, ok, err, ec, xaddr);
            $display("LAT,steady_alloc,%0d,%0d,%b,%b,0x%x,0x%08x", i, lat, ok, err, ec, xaddr);
            do_op(`OP_HFREE, xaddr, 16'd0, 4'h0, lat, ok, err, ec, res);
            $display("LAT,steady_free,%0d,%0d,%b,%b,0x%x,0x%08x", i, lat, ok, err, ec, xaddr);
        end

        $finish;
    end
endmodule
