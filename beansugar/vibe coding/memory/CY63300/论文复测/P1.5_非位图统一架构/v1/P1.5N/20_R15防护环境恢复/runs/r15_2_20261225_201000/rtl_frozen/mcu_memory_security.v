`include "defines.v"

`ifndef HAT_ENTRIES
`define HAT_ENTRIES 256
`endif
`ifndef HAT_BLOCK_SIZE
`define HAT_BLOCK_SIZE 64
`endif
`ifndef HAT_POOL_SHIFT
`define HAT_POOL_SHIFT 6
`endif
`ifndef HAT_ALLOC_MODE
`define HAT_ALLOC_MODE 5
`endif
`ifndef HAT_PARALLEL_WIDTH
`define HAT_PARALLEL_WIDTH 16
`endif
`ifndef HAT_GROUP_SIZE
`define HAT_GROUP_SIZE 16
`endif
`ifndef HAT_PIPE_STAGE
`define HAT_PIPE_STAGE 0
`endif
`ifndef HAT_MATCH_MODE
`define HAT_MATCH_MODE 1
`endif
`ifndef HAT_MATCH_WIDTH
`define HAT_MATCH_WIDTH 32
`endif
`ifndef HAT_ALLOC_ARCH
`define HAT_ALLOC_ARCH 0
`endif
`ifndef HAT_SPLIT_POLICY
`define HAT_SPLIT_POLICY 2
`endif
`ifndef HAT_FREE_TX_MODE
`define HAT_FREE_TX_MODE 0
`endif

module mcu_memory_security (
    input  wire [31:0]            ahead,
    output wire                   q_ok,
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
    output wire [3:0]             qtag,
    output wire [9:0]             last_slot_o
);
    hat_core_param #(
        .HAT_ENTRIES       (`HAT_ENTRIES),
        .POOL_BLOCK_SIZE   (`HAT_BLOCK_SIZE),
        .POOL_SHIFT        (`HAT_POOL_SHIFT),
        .ALLOC_MODE        (`HAT_ALLOC_MODE),
        .PARALLEL_WIDTH    (`HAT_PARALLEL_WIDTH),
        .GROUP_SIZE        (`HAT_GROUP_SIZE),
        .PIPE_STAGE        (`HAT_PIPE_STAGE),
        .MATCH_MODE        (`HAT_MATCH_MODE),
        .MATCH_WIDTH       (`HAT_MATCH_WIDTH),
        .ENABLE_COMB_QUERY (1),
        .ALLOC_ARCH        (`HAT_ALLOC_ARCH),
        .SPLIT_POLICY      (`HAT_SPLIT_POLICY),
        .FREE_TX_MODE      (`HAT_FREE_TX_MODE)
    ) u_hat_par (
        .ahead(ahead), .q_ok(q_ok), .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i), .stack_ptr_i(stack_ptr_i),
        .oid_valid_i(oid_valid_i), .oid_i(oid_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o), .error_o(error_o),
        .error_type_o(error_type_o), .stack_overflow_o(stack_overflow_o),
        .life(life), .issued(issued), .ptr_freed_o(ptr_freed_o),
        .hat_q_found_o(hat_q_found_o), .hat_q_base_o(hat_q_base_o), .hat_q_size_o(hat_q_size_o),
        .ptr_gen_o(ptr_gen_o), .ptr_query_addr_i(ptr_query_addr_i), .ptr_query_en_i(ptr_query_en_i),
        .ptr_query_oid_en_i(ptr_query_oid_en_i), .ptr_query_oid_i(ptr_query_oid_i),
        .qtag(qtag), .last_slot_o(last_slot_o), .search_groups_o(), .live_count_o(),
        .quarantine_count_o()
    );
endmodule
