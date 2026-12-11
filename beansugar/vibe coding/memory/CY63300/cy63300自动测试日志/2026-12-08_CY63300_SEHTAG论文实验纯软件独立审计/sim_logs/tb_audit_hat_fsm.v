`timescale 1ns/1ps
`include "defines.v"

module tb_audit_hat_fsm;
    reg clk = 0;
    reg rst_n = 0;
    reg enable_i = 0;
    reg [2:0] operation_i = 0;
    reg [`ADDR_WIDTH-1:0] addr_i = 0;
    reg [`SIZE_WIDTH-1:0] size_i = 0;
    reg [`TAG_WIDTH-1:0] tag_i = 0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h20008000;
    reg [`ADDR_WIDTH-1:0] ptr_query_addr_i = 0;
    reg ptr_query_en_i = 0;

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
        .ptr_query_addr_i(ptr_query_addr_i), .ptr_query_en_i(ptr_query_en_i)
    );

    always #5 clk = ~clk;

    integer i;
    reg [31:0] addrs [0:35];

    task do_op(input [2:0] op, input [31:0] a, input [15:0] sz, input [3:0] tg, output integer lat, output reg ok, output reg err, output [3:0] ec, output [31:0] res);
        begin
            @(negedge clk);
            operation_i = op; addr_i = a; size_i = sz; tag_i = tg; enable_i = 1;
            lat = 0;
            @(posedge clk); #1;
            enable_i = 0;
            lat = 1;
            while (!valid_o && !error_o && lat < 300) begin
                @(posedge clk); #1;
                lat = lat + 1;
            end
            ok = valid_o; err = error_o; ec = error_type_o; res = alloc_addr_o;
            @(posedge clk); #1;
        end
    endtask

    reg ok, err;
    reg [3:0] ec;
    reg [31:0] res;
    integer lat;

    initial begin
        rst_n = 0;
        repeat(4) @(posedge clk);
        rst_n = 1;
        repeat(260) @(posedge clk);

        $display("=== A. Quarantine bypass test (alloc #1 -> free #1 -> immediate alloc #2) ===");
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
        addrs[0] = res;
        $display("  alloc #1: ok=%b err=%b ec=0x%x addr=0x%08x cycles=%0d state_hat0=%b", ok, err, ec, res, lat, dut.hat_table[0][9:8]);

        do_op(`OP_HFREE, addrs[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        $display("  free  #1: ok=%b err=%b ec=0x%x cycles=%0d state_hat0=%b q_count=%0d", ok, err, ec, lat, dut.hat_table[0][9:8], dut.quarantine_count);

        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h2, lat, ok, err, ec, res);
        $display("  immediate realloc: ok=%b err=%b ec=0x%x addr=0x%08x (reused_same_addr=%0d) cycles=%0d state_hat0=%b q_count=%0d",
                 ok, err, ec, res, (res == addrs[0]), lat, dut.hat_table[0][9:8], dut.quarantine_count);

        $display("=== B. Double Free test on newly allocated address ===");
        do_op(`OP_HFREE, res, 16'd0, 4'h0, lat, ok, err, ec, res);
        $display("  free #1: ok=%b err=%b ec=0x%x cycles=%0d", ok, err, ec, lat);
        do_op(`OP_HFREE, addrs[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        $display("  free #2 (double free): ok=%b err=%b ec=0x%x cycles=%0d", ok, err, ec, lat);

        $display("=== C. Sequential 33 allocations (testing 32-bit pool bitmap cap & linear search latency) ===");
        rst_n = 0; repeat(4) @(posedge clk); rst_n = 1; repeat(260) @(posedge clk);
        for (i = 0; i < 33; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
            addrs[i] = res;
            if (i == 0 || i == 1 || i == 15 || i == 31 || i == 32)
                $display("  alloc #%0d: ok=%b err=%b ec=0x%x addr=0x%08x cycles=%0d", i+1, ok, err, ec, res, lat);
        end

        $finish;
    end
endmodule
