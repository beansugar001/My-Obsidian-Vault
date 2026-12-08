`timescale 1ns / 1ps
`include "defines.v"

/* S4-3: Clean self-checking testbench for Repo_Fanglongrui/rtl/core/bnbcache.v
 * Uses exact 2-cycle base/bound write protocol (bnb_lookup_wt=0 base, bnb_lookup_wt=1 bound).
 */
module tb_new_bnbcache;
    reg clk = 1'b0;
    reg rst = `RstEnable;

    reg  [4:0]  index_addr_i = 0;
    wire [2:0]  index_value_o;
    wire        index_valid_o;
    reg         index_we_i = `WriteDisable;
    reg  [2:0]  index_value_i = 0;
    reg  [4:0]  index_addr_we_i = 0;

    reg  [2:0]  lookup_addr_i = 0;
    wire [31:0] lookup_base_o;
    wire [31:0] lookup_bound_o;
    wire [31:0] lookup_ptr_id_o;
    wire        lookup_valid_o;
    reg         lookup_we_i = `WriteDisable;
    reg  [2:0]  lookup_addr_we_i = 0;
    reg  [31:0] lookup_base_i = 0;
    reg  [31:0] lookup_bound_i = 0;
    reg  [31:0] lookup_ptr_id_i = 0;
    reg         bnb_lookup_wt = 1'b0;

    reg         stack_push_i = 0;
    reg         stack_pop_i = 0;
    reg  [31:0] stack_ptr_id_i = 0;
    wire [31:0] stack_ptr_id_o;

    reg  [31:0] check_addr_i = 0;
    reg         check_en_i = 0;
    wire        check_valid_o;

    reg  [4:0]  exec_index_addr_i = 0;
    wire [2:0]  exec_index_value_o;
    wire        exec_index_valid_o;

    reg         alloc_req_i = 0;
    reg  [31:0] alloc_ptr_id_i = 0;
    wire [2:0]  alloc_addr_o;
    wire        alloc_valid_o;

    reg         ptr_freed_i = 0;
    reg  [15:0] ptr_gen_i = 0;
    reg         ptr_query_en_i = 0;
    wire        ptr_valid_o;
    wire        ptr_freed_o;
    wire [15:0] ptr_gen_o;
    wire [7:0]  lookup_freed_o;

    bnbcache dut (
        .clk(clk), .rst(rst),
        .index_addr_i(index_addr_i), .index_value_o(index_value_o), .index_valid_o(index_valid_o),
        .index_we_i(index_we_i), .index_value_i(index_value_i), .index_addr_we_i(index_addr_we_i),
        .lookup_addr_i(lookup_addr_i), .lookup_base_o(lookup_base_o), .lookup_bound_o(lookup_bound_o),
        .lookup_ptr_id_o(lookup_ptr_id_o), .lookup_valid_o(lookup_valid_o),
        .lookup_we_i(lookup_we_i), .lookup_addr_we_i(lookup_addr_we_i),
        .lookup_base_i(lookup_base_i), .lookup_bound_i(lookup_bound_i),
        .lookup_ptr_id_i(lookup_ptr_id_i), .bnb_lookup_wt(bnb_lookup_wt),
        .stack_push_i(stack_push_i), .stack_pop_i(stack_pop_i),
        .stack_ptr_id_i(stack_ptr_id_i), .stack_ptr_id_o(stack_ptr_id_o),
        .check_addr_i(check_addr_i), .check_en_i(check_en_i), .check_valid_o(check_valid_o),
        .exec_index_addr_i(exec_index_addr_i), .exec_index_value_o(exec_index_value_o), .exec_index_valid_o(exec_index_valid_o),
        .alloc_req_i(alloc_req_i), .alloc_ptr_id_i(alloc_ptr_id_i), .alloc_addr_o(alloc_addr_o), .alloc_valid_o(alloc_valid_o),
        .ptr_freed_i(ptr_freed_i), .ptr_gen_i(ptr_gen_i), .ptr_query_en_i(ptr_query_en_i),
        .ptr_valid_o(ptr_valid_o), .ptr_freed_o(ptr_freed_o), .ptr_gen_o(ptr_gen_o),
        .lookup_freed_o(lookup_freed_o)
    );

    always #5 clk = ~clk;

    integer total_cnt = 0, pass_cnt = 0, fail_cnt = 0;

    task report_case(input [255:0] name, input ok);
        begin
            total_cnt = total_cnt + 1;
            if (ok) begin pass_cnt = pass_cnt + 1; $display("[PASS] %0s", name); end
            else    begin fail_cnt = fail_cnt + 1; $display("[FAIL] %0s", name); end
        end
    endtask

    /* Proper 2-cycle lookup write matching bnbcache.v lines 102-119 & 287-296 */
    task write_lookup_entry(input [2:0] slot, input [31:0] base, input [31:0] bound, input [31:0] pid);
        begin
            @(negedge clk);
            lookup_we_i = `WriteEnable; lookup_addr_we_i = slot;
            lookup_base_i = base; lookup_bound_i = bound; lookup_ptr_id_i = pid;
            bnb_lookup_wt = 1'b0; /* Cycle 1: write base, state->01 */
            @(posedge clk); #1;
            @(negedge clk);
            bnb_lookup_wt = 1'b1; /* Cycle 2: write bound, state->11 */
            @(posedge clk); #1;
            @(negedge clk);
            lookup_we_i = `WriteDisable;
        end
    endtask

    integer k;
    reg [2:0] evict_slot;

    initial begin
        $display("=== S4-3: tb_new_bnbcache (2-cycle BnBCache & Bounds Audit) ===");
        rst = `RstEnable;
        repeat (3) @(posedge clk);
        rst = `RstDisable;
        @(posedge clk);

        /* T1: Index write & read for x5 -> slot 2 */
        @(negedge clk);
        index_we_i = `WriteEnable; index_addr_we_i = 5'd5; index_value_i = 3'd2;
        @(posedge clk); #1;
        @(negedge clk); index_we_i = `WriteDisable; index_addr_i = 5'd5;
        #2;
        report_case("T01_index_write_read_x5_slot2", (index_valid_o === 1'b1 && index_value_o === 3'd2));

        /* T2: ZeroReg always invalid */
        index_addr_i = 5'd0; #2;
        report_case("T02_zeroreg_invalid", (index_valid_o === 1'b0));

        /* T3: 2-cycle Lookup write & read (base=0x20001000, bound=0x200010FF, pid=42) */
        write_lookup_entry(3'd2, 32'h20001000, 32'h200010FF, 32'd42);
        lookup_addr_i = 3'd2; #2;
        report_case("T03_lookup_2cycle_readback",
            (lookup_valid_o === 1'b1 && lookup_base_o === 32'h20001000 &&
             lookup_bound_o === 32'h200010FF && lookup_ptr_id_o === 32'd42));

        /* T4: Bounds check - IN bounds (0x20001080) */
        @(negedge clk); index_addr_i = 5'd5; check_addr_i = 32'h20001080; check_en_i = 1'b1;
        @(posedge clk); #1;
        report_case("T04_bounds_check_valid", (check_valid_o === 1'b1));

        /* T5: Bounds check - BELOW base (0x20000FFC) -> must be INVALID (0) */
        @(negedge clk); check_addr_i = 32'h20000FFC; check_en_i = 1'b1;
        @(posedge clk); #1;
        report_case("T05_bounds_check_below_base", (check_valid_o === 1'b0));

        /* T6: Bounds check - ABOVE bound (0x20001100) -> must be INVALID (0) */
        @(negedge clk); check_addr_i = 32'h20001100; check_en_i = 1'b1;
        @(posedge clk); #1;
        report_case("T06_bounds_check_above_bound", (check_valid_o === 1'b0));

        /* T7: Bounds check on unmapped register x6 (index miss): should miss/reject or silently pass?
         * Note: bnbcache.v:333 only rejects if index_valid_o==1 -> unmapped reg leaves check_valid_o=1!
         */
        @(negedge clk); index_addr_i = 5'd6; check_addr_i = 32'hDEADBEEF; check_en_i = 1'b1;
        @(posedge clk); #1;
        $display("  [INFO] T07_unmapped_reg_check: index_valid=%b check_valid_o=%b (RTL leaves 1 on miss)", index_valid_o, check_valid_o);
        report_case("T07_unmapped_reg_rejects_access", (check_valid_o === 1'b0));

        /* T8: Generation mismatch check on x5 (bnb_lookup_gen[2]==1, feed ptr_gen_i=2) */
        @(negedge clk); index_addr_i = 5'd5; check_addr_i = 32'h20001080; ptr_gen_i = 16'd2; check_en_i = 1'b1;
        @(posedge clk); #1;
        report_case("T08_gen_mismatch_reject", (check_valid_o === 1'b0));
        @(negedge clk); ptr_gen_i = 16'd0; check_en_i = 1'b0;

        /* T9: Fill all 8 slots and test eviction allocation */
        for (k = 0; k < 8; k = k + 1) begin
            write_lookup_entry(k[2:0], 32'h20002000 + (k << 8), 32'h200020FF + (k << 8), 100 + k);
        end
        @(negedge clk); alloc_req_i = 1'b1; alloc_ptr_id_i = 32'd999;
        #2;
        evict_slot = alloc_addr_o;
        $display("  [INFO] T09_full_evict: alloc_valid=%b evict_slot=%0d (round-robin, no LRU/tag weight)", alloc_valid_o, evict_slot);
        report_case("T09_full_cache_alloc_valid", (alloc_valid_o === 1'b1));
        alloc_req_i = 1'b0;

        /* T10: BnBStack push/pop/underflow */
        @(negedge clk); stack_push_i = 1'b1; stack_ptr_id_i = 32'hAA01; @(posedge clk); #1;
        @(negedge clk); stack_push_i = 1'b1; stack_ptr_id_i = 32'hBB02; @(posedge clk); #1;
        @(negedge clk); stack_push_i = 1'b0; #1;
        report_case("T10_stack_push_top", (stack_ptr_id_o === 32'hBB02));

        @(negedge clk); stack_pop_i = 1'b1; @(posedge clk); #1;
        @(negedge clk); stack_pop_i = 1'b0; #1;
        report_case("T11_stack_pop_prev", (stack_ptr_id_o === 32'hAA01));

        @(negedge clk); stack_pop_i = 1'b1; @(posedge clk); #1;
        @(negedge clk); stack_pop_i = 1'b1; @(posedge clk); #1; /* Underflow */
        @(negedge clk); stack_pop_i = 1'b0; #1;
        report_case("T12_stack_underflow_zero", (stack_ptr_id_o === 32'h0));

        $display("=== BNBCACHE SUMMARY: total=%0d pass=%0d fail=%0d ===", total_cnt, pass_cnt, fail_cnt);
        $finish;
    end
endmodule
