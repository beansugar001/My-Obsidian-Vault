`timescale 1ns / 1ps
`include "defines.v"

/* S4-4: Characterization testbench for Repo_Fanglongrui/rtl/core/mcu_memory_security.v
 * Measures 1..32 alloc latency curve, 33rd alloc pool exhaustion, quarantine immediate-reuse defect,
 * post-realloc false-positive Double Free defect, and Double Free error handshake.
 */
module tb_new_hat_char;
    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg enable_i = 1'b0;
    reg [2:0] operation_i = 3'b000;
    reg [`ADDR_WIDTH-1:0] addr_i = 32'h0;
    reg [`SIZE_WIDTH-1:0] size_i = 16'h0;
    reg [`TAG_WIDTH-1:0]  tag_i  = 4'h0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h2000FFF0;
    reg [`ADDR_WIDTH-1:0] ptr_query_addr_i = 32'h0;
    reg ptr_query_en_i = 1'b0;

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

    integer i, lat;
    reg ok, err;
    reg [3:0] ec;
    reg [31:0] res;
    reg [31:0] addrs [0:35];
    integer total_checks = 0, pass_checks = 0, fail_checks = 0;

    task check_spec(input [255:0] name, input cond);
        begin
            total_checks = total_checks + 1;
            if (cond) begin pass_checks = pass_checks + 1; $display("[PASS] %0s", name); end
            else      begin fail_checks = fail_checks + 1; $display("[FAIL_RTL_SPEC_MISMATCH] %0s", name); end
        end
    endtask

    initial begin
        $display("=== S4-4: tb_new_hat_char (HAT 1..33 Alloc Curve, Quarantine & Double-Free Audit) ===");
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        /* Wait for 256-cycle INIT FSM to reach IDLE */
        repeat (260) @(posedge clk);

        $display("--- Phase 1: Sequential Allocations #1..#33 ---");
        for (i = 0; i < 33; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
            addrs[i] = res;
            if (i < 4 || i == 7 || i == 15 || i == 23 || i == 31 || i == 32)
                $display("  alloc #%02d: valid=%b err=%b err_code=0x%x addr=0x%08x cycles=%0d",
                         i + 1, ok, err, ec, res, lat);
        end
        /* Paper Table XII claims 50%..99% HAT occupancy (128..253 live objs) */
        check_spec("P1_alloc_32_succeeds", (addrs[31] == 32'h20001F00));
        check_spec("P1_alloc_33_reaches_50pct_HAT (EXP valid=1, RTL fails ERR_POOL_EXHAUSTED)", (ok == 1'b1 && err == 1'b0));

        $display("--- Phase 2: Quarantine Depth-8 Enforcement & Post-Realloc Free ---");
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1; repeat (260) @(posedge clk);
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
        addrs[0] = res;
        $display("  alloc #1: valid=%b addr=0x%08x cycles=%0d", ok, addrs[0], lat);

        do_op(`OP_HFREE, addrs[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        $display("  free  #1: valid=%b err=%b ec=0x%x cycles=%0d q_count=%0d", ok, err, ec, lat, dut.quarantine_count);

        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h2, lat, ok, err, ec, res);
        $display("  immediate realloc: valid=%b addr=0x%08x (reused_same=%0d) cycles=%0d q_count=%0d",
                 ok, res, (res == addrs[0]), lat, dut.quarantine_count);
        /* Paper Table X claims immediate reuse is blocked by 8-entry FIFO quarantine */
        check_spec("P2_quarantine_blocks_immediate_reuse", (res != addrs[0]));

        /* Free the newly legally reallocated object -> must succeed (NOT false-positive double free!) */
        do_op(`OP_HFREE, res, 16'd0, 4'h0, lat, ok, err, ec, res);
        $display("  free of fresh realloc: valid=%b err=%b ec=0x%x cycles=%0d", ok, err, ec, lat);
        check_spec("P2_free_fresh_realloc_succeeds_no_FP", (ok == 1'b1 && err == 1'b0));

        $display("--- Phase 3: True Double Free Handshake ---");
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1; repeat (260) @(posedge clk);
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
        addrs[0] = res;
        do_op(`OP_HFREE, addrs[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        do_op(`OP_HFREE, addrs[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        $display("  true double free: valid=%b err=%b ec=0x%x (0x8=ERR_DOUBLE_FREE) cycles=%0d", ok, err, ec, lat);
        check_spec("P3_true_double_free_detected", (err == 1'b1 && ec == 4'h8 && ok == 1'b0));

        $display("=== HAT_CHAR SUMMARY: total=%0d pass=%0d fail_spec_mismatch=%0d ===",
                 total_checks, pass_checks, fail_checks);
        $finish;
    end
endmodule
