`include "defines.v"

/* V6: Parallel Grouped Address Match for hfree/Lookup (MW=4..N) */
module hat_v6_parallel_match #(
    parameter integer HAT_ENTRIES       = 256,
    parameter integer POOL_BLOCK_SIZE   = 256,
    parameter integer POOL_SHIFT        = 8,
    parameter integer PARALLEL_WIDTH    = 16,
    parameter integer GROUP_SIZE        = 16,
    parameter integer PIPE_STAGE        = 0,
    parameter integer MATCH_WIDTH       = 16,
    parameter integer ENABLE_COMB_QUERY = 0
)(
    input  wire                   clk,
    input  wire                   rst_n,
    input  wire                   enable_i,
    input  wire [2:0]             operation_i,
    input  wire [`ADDR_WIDTH-1:0] addr_i,
    input  wire [`SIZE_WIDTH-1:0] size_i,
    input  wire [`TAG_WIDTH-1:0]  tag_i,
    input  wire [`ADDR_WIDTH-1:0] stack_ptr_i,
    input  wire                   oid_valid_i,
    input  wire [9:0]             oid_i,
    output wire [`ADDR_WIDTH-1:0] alloc_addr_o,
    output wire                   valid_o,
    output wire                   error_o,
    output wire [3:0]             error_type_o,
    output wire                   stack_overflow_o,
    output wire                   life,
    output wire [15:0]            issued,
    output wire                   ptr_freed_o,
    output wire                   hat_q_found_o,
    output wire [`ADDR_WIDTH-1:0] hat_q_base_o,
    output wire [`SIZE_WIDTH-1:0] hat_q_size_o,
    output wire [`GEN_WIDTH-1:0]  ptr_gen_o,
    input  wire [`ADDR_WIDTH-1:0] ptr_query_addr_i,
    input  wire                   ptr_query_en_i,
    input  wire                   ptr_query_oid_en_i,
    input  wire [9:0]             ptr_query_oid_i,
    output wire [9:0]             last_slot_o,
    output wire [15:0]            search_groups_o,
    output wire [10:0]            live_count_o,
    output wire [3:0]             quarantine_count_o,
    output wire                   bitmap_consistent_o
);
    hat_core_param #(
        .HAT_ENTRIES(HAT_ENTRIES),
        .POOL_BLOCK_SIZE(POOL_BLOCK_SIZE),
        .POOL_SHIFT(POOL_SHIFT),
        .ALLOC_MODE(0),
        .PARALLEL_WIDTH(PARALLEL_WIDTH),
        .GROUP_SIZE(GROUP_SIZE),
        .PIPE_STAGE(PIPE_STAGE),
        .MATCH_MODE(1),
        .MATCH_WIDTH(MATCH_WIDTH),
        .ENABLE_COMB_QUERY(ENABLE_COMB_QUERY)
    ) u_core (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i), .stack_ptr_i(stack_ptr_i),
        .oid_valid_i(oid_valid_i), .oid_i(oid_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o), .error_o(error_o),
        .error_type_o(error_type_o), .stack_overflow_o(stack_overflow_o),
        .life(life), .issued(issued), .ptr_freed_o(ptr_freed_o),
        .hat_q_found_o(hat_q_found_o), .hat_q_base_o(hat_q_base_o), .hat_q_size_o(hat_q_size_o),
        .ptr_gen_o(ptr_gen_o), .ptr_query_addr_i(ptr_query_addr_i), .ptr_query_en_i(ptr_query_en_i),
        .ptr_query_oid_en_i(ptr_query_oid_en_i), .ptr_query_oid_i(ptr_query_oid_i),
        .last_slot_o(last_slot_o), .search_groups_o(search_groups_o),
        .live_count_o(live_count_o), .quarantine_count_o(quarantine_count_o),
        .bitmap_consistent_o(bitmap_consistent_o)
    );
endmodule
