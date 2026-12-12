`timescale 1ns / 1ps
`include "defines.v"

/* Phase 1 (Exp A1 & A3): Original untouched mcu_memory_security.v 40 consecutive allocations
 * Logs exact per-cycle FSM path, search start/end, search steps, bitmap, live count, valid/error/err_code.
 */
module tb_a1_orig_alloc40;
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

    reg [1023:0] vcd_path;
    integer i, lat, live_before, live_after, search_steps, search_end;
    integer cyc_idle_to_search, cyc_search, cyc_alloc_or_err;
    reg [7:0] first_search_idx;

    initial begin
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_a1_orig_alloc40);
        end

        $display("A1_HEADER,alloc_seq,size,live_before,live_after,hat_occ_pct,pool_occ_pct,addr,search_start,search_end,search_steps,cyc_accept,cyc_search,cyc_update,total_cycles,valid,error,err_code,pool_bitmap,fsm_path");

        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (260) @(posedge clk);

        for (i = 1; i <= 40; i = i + 1) begin
            live_before = dut.mem_alloc_status_reg[7:0];
            @(negedge clk);
            operation_i = `OP_HALLOC; addr_i = 32'h0; size_i = 16'd64; tag_i = 4'h1; enable_i = 1'b1;
            @(posedge clk); #1;
            enable_i = 1'b0;
            lat = 1;
            cyc_idle_to_search = 1;
            cyc_search = 0;
            cyc_alloc_or_err = 0;
            first_search_idx = dut.search_index;
            search_steps = 0;
            search_end = 0;

            while (!valid_o && !error_o && lat < 400) begin
                if (dut.state == 3'b001) begin /* SEARCH */
                    cyc_search = cyc_search + 1;
                    search_steps = search_steps + 1;
                    search_end = dut.search_index;
                end else if (dut.state == 3'b010) begin /* ALLOCATE */
                    cyc_alloc_or_err = cyc_alloc_or_err + 1;
                end
                @(posedge clk); #1;
                lat = lat + 1;
            end
            live_after = dut.mem_alloc_status_reg[7:0];
            $display("A1_ROW,%0d,64,%0d,%0d,%.4f,%.4f,0x%08x,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%b,%b,0x%x,0x%08x,%0s",
                i, live_before, live_after,
                (live_after * 100.0) / 256.0,
                (live_after * 100.0) / 32.0,
                alloc_addr_o, first_search_idx, search_end, search_steps,
                cyc_idle_to_search, cyc_search, cyc_alloc_or_err, lat,
                valid_o, error_o, error_type_o, dut.memory_pool_bitmap,
                valid_o ? "IDLE->SEARCH->ALLOCATE->IDLE" : "IDLE->SEARCH->ALLOCATE->ERROR->IDLE");
            @(posedge clk); #1;
        end
        $finish;
    end
endmodule
