`timescale 1ns/1ps
`include "defines.v"

/* Unified Trace-Driven Verification & Timing Testbench for ALL HAT Architectures (V1..V8).
 * Reads +TRACE=<file> with lines: "<op> <arg1_hex> <arg2_hex> <oid_v> <oid>"
 *   op=1: HALLOC (size=arg1, tag=arg2)
 *   op=2: HFREE  (addr=arg1, oid_v, oid)
 *   op=3: VALIDATE (addr=arg1, oid_v, oid)
 *   op=4: COLD_RESET
 * Outputs exact per-step hardware response, slot, gen, live_count, quarantine_count,
 * real clock cycles (enable_i posedge to valid_o/error_o posedge), search_groups, X/Z, bitmap consistency!
 */
module tb_hat_unified_verify #(
    parameter integer HAT_ENTRIES       = 256,
    parameter integer POOL_BLOCK_SIZE   = 256,
    parameter integer POOL_SHIFT        = 8,
    parameter integer ALLOC_MODE        = 0,
    parameter integer PARALLEL_WIDTH    = 16,
    parameter integer GROUP_SIZE        = 16,
    parameter integer PIPE_STAGE        = 0,
    parameter integer MATCH_MODE        = 0,
    parameter integer MATCH_WIDTH       = 16
);
    reg clk = 1'b0;
    reg rst_n = 1'b0;
    always #5 clk = ~clk;

    reg                   enable_i;
    reg  [2:0]            operation_i;
    reg  [`ADDR_WIDTH-1:0] addr_i;
    reg  [`SIZE_WIDTH-1:0] size_i;
    reg  [`TAG_WIDTH-1:0]  tag_i;
    reg  [`ADDR_WIDTH-1:0] stack_ptr_i;
    reg                   oid_valid_i;
    reg  [9:0]            oid_i;

    wire [`ADDR_WIDTH-1:0] alloc_addr_o;
    wire                   valid_o, error_o, stack_overflow_o;
    wire [3:0]             error_type_o;
    wire                   life, ptr_freed_o, hat_q_found_o;
    wire [15:0]            issued, ptr_gen_o, search_groups_o;
    wire [`ADDR_WIDTH-1:0] hat_q_base_o;
    wire [`SIZE_WIDTH-1:0] hat_q_size_o;
    wire [9:0]             last_slot_o;
    wire [10:0]            live_count_o;
    wire [3:0]             quarantine_count_o;
    wire                   bitmap_consistent_o;

    hat_core_param #(
        .HAT_ENTRIES(HAT_ENTRIES),
        .POOL_BLOCK_SIZE(POOL_BLOCK_SIZE),
        .POOL_SHIFT(POOL_SHIFT),
        .ALLOC_MODE(ALLOC_MODE),
        .PARALLEL_WIDTH(PARALLEL_WIDTH),
        .GROUP_SIZE(GROUP_SIZE),
        .PIPE_STAGE(PIPE_STAGE),
        .MATCH_MODE(MATCH_MODE),
        .MATCH_WIDTH(MATCH_WIDTH),
        .ENABLE_COMB_QUERY(0)
    ) dut (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i), .stack_ptr_i(stack_ptr_i),
        .oid_valid_i(oid_valid_i), .oid_i(oid_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o), .error_o(error_o),
        .error_type_o(error_type_o), .stack_overflow_o(stack_overflow_o),
        .life(life), .issued(issued), .ptr_freed_o(ptr_freed_o),
        .hat_q_found_o(hat_q_found_o), .hat_q_base_o(hat_q_base_o), .hat_q_size_o(hat_q_size_o),
        .ptr_gen_o(ptr_gen_o), .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0),
        .ptr_query_oid_en_i(1'b0), .ptr_query_oid_i(10'd0),
        .last_slot_o(last_slot_o), .search_groups_o(search_groups_o),
        .live_count_o(live_count_o), .quarantine_count_o(quarantine_count_o),
        .bitmap_consistent_o(bitmap_consistent_o)
    );

    reg [1023:0] trace_path, vcd_path, out_path;
    integer fd_in, fd_out, rc;
    integer op, oid_v, oid, step_idx, cyc_cnt, max_wait, xz_seen, bcons_err, timeout_cnt;
    reg [31:0] arg1, arg2;
    integer live_q;

    task do_reset;
        begin
            rst_n       = 1'b0;
            enable_i    = 1'b0;
            operation_i = 3'b000;
            addr_i      = 32'h0;
            size_i      = 16'h0;
            tag_i       = 4'h0;
            stack_ptr_i = 32'h2000F000;
            oid_valid_i = 1'b0;
            oid_i       = 10'd0;
            repeat (3) @(negedge clk);
            rst_n = 1'b1;
            repeat (HAT_ENTRIES + 4) @(negedge clk);
        end
    endtask

    initial begin
        if (!$value$plusargs("TRACE=%s", trace_path)) begin $display("ERR: missing +TRACE"); $finish; end
        if (!$value$plusargs("OUT=%s", out_path))     begin $display("ERR: missing +OUT");   $finish; end
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_hat_unified_verify);
        end

        fd_in  = $fopen(trace_path, "r");
        fd_out = $fopen(out_path, "w");
        if (fd_in == 0 || fd_out == 0) begin $display("ERR: cannot open trace/out"); $finish; end

        max_wait = HAT_ENTRIES + 64;
        xz_seen = 0; bcons_err = 0; timeout_cnt = 0; step_idx = 0;

        do_reset();

        while (!$feof(fd_in)) begin
            rc = $fscanf(fd_in, "%d %h %h %d %d\n", op, arg1, arg2, oid_v, oid);
            if (rc == 5) begin
                step_idx = step_idx + 1;
                if (op == 4) begin
                    do_reset();
                    $fwrite(fd_out, "STEP,%0d,4,1,0,00000000,0,0,0,0,0,0,0,1\n", step_idx);
                end else begin
                    @(negedge clk);
                    enable_i    = 1'b1;
                    operation_i = (op == 1) ? `OP_HALLOC :
                                  (op == 2) ? `OP_HFREE  : `OP_VALIDATE_PTR;
                    addr_i      = (op == 1) ? 32'h0 : arg1;
                    size_i      = (op == 1) ? arg1[15:0] : 16'h0;
                    tag_i       = (op == 1) ? arg2[3:0]  : 4'h0;
                    oid_valid_i = (oid_v != 0);
                    oid_i       = oid[9:0];

                    /* Single-cycle enable handshake */
                    @(posedge clk); #1;
                    cyc_cnt = 1;
                    if (!bitmap_consistent_o) bcons_err = bcons_err + 1;
                    @(negedge clk);
                    enable_i = 1'b0;

                    while (!valid_o && !error_o && cyc_cnt < max_wait) begin
                        @(posedge clk); #1;
                        cyc_cnt = cyc_cnt + 1;
                        if (!bitmap_consistent_o) bcons_err = bcons_err + 1;
                        if ((^{valid_o, error_o, error_type_o}) === 1'bx) xz_seen = xz_seen + 1;
                    end

                    if (!valid_o && !error_o) begin
                        timeout_cnt = timeout_cnt + 1;
                        $fwrite(fd_out, "STEP,%0d,%0d,0,15,00000000,0,0,%0d,%0d,%0d,%0d,%0d,%0d\n",
                            step_idx, op, dut.live_count, quarantine_count_o, cyc_cnt, search_groups_o, xz_seen, bcons_err == 0);
                    end else begin
                        if ((^{alloc_addr_o, valid_o, error_o, error_type_o, last_slot_o, issued}) === 1'bx)
                            xz_seen = xz_seen + 1;
                        $fwrite(fd_out, "STEP,%0d,%0d,%0d,%0d,%08x,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d\n",
                            step_idx, op, valid_o ? 1 : 0, error_o ? error_type_o : 0,
                            (op == 1 && valid_o) ? alloc_addr_o : 32'h0,
                            last_slot_o, (op == 1 && valid_o) ? issued : 0,
                            dut.live_count, quarantine_count_o, cyc_cnt, search_groups_o,
                            xz_seen, bcons_err == 0);
                    end
                    /* Return to IDLE cleanly (1 idle cycle if ERROR state needs to clear) */
                    @(negedge clk);
                    if (dut.state != 4'd0) @(negedge clk);
                end
            end
        end

        $display("VERIFY_DONE,steps=%0d,xz=%0d,bcons_err=%0d,timeouts=%0d", step_idx, xz_seen, bcons_err, timeout_cnt);
        $fclose(fd_in);
        $fclose(fd_out);
        $finish;
    end
endmodule
