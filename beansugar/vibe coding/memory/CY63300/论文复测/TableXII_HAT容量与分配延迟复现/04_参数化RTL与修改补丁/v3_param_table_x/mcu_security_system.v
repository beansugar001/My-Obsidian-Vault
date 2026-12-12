`include "defines.v"

module mcu_security_system #(
    parameter integer HAT_ENTRIES     = 256,
    parameter integer POOL_BLOCKS     = HAT_ENTRIES,
    parameter [15:0]  POOL_BLOCK_SIZE = 16'd256,
    parameter integer SEARCH_POLICY   = 0
)(
    input wire clk,
    input wire rst_n,

    input wire [31:0] instruction_i,
    input wire instruction_valid_i,
    input wire [31:0] rs1_data_i,
    input wire [31:0] rs2_data_i,
    input wire [`TAG_WIDTH-1:0] rs1_tag_i,
    input wire [`TAG_WIDTH-1:0] rs2_tag_i,
    input wire [`ADDR_WIDTH-1:0] stack_ptr_i,

    output wire [31:0] result_o,
    output wire [`TAG_WIDTH-1:0] result_tag_o,
    output wire result_valid_o,
    output wire exception_o,
    output wire [3:0] exception_code_o,
    output wire stack_overflow_o,

    output wire ptr_freed_o,
    output wire [`GEN_WIDTH-1:0] ptr_gen_o,
    input wire [`ADDR_WIDTH-1:0] ptr_query_addr_i,
    input wire ptr_query_en_i
);
    wire security_enable;
    wire [2:0] security_operation;
    wire [`ADDR_WIDTH-1:0] security_addr;
    wire [`SIZE_WIDTH-1:0] security_size;
    wire [`TAG_WIDTH-1:0] security_tag;
    wire security_valid;
    wire security_error;
    wire [`ADDR_WIDTH-1:0] security_alloc_addr;
    wire [3:0] security_error_type;

    memory_security_instruction_handler inst_handler (
        .clk(clk),
        .rst_n(rst_n),
        .instruction_i(instruction_i),
        .instruction_valid_i(instruction_valid_i),
        .rs1_data_i(rs1_data_i),
        .rs2_data_i(rs2_data_i),
        .rs1_tag_i(rs1_tag_i),
        .rs2_tag_i(rs2_tag_i),
        .security_enable_o(security_enable),
        .security_operation_o(security_operation),
        .security_addr_o(security_addr),
        .security_size_o(security_size),
        .security_tag_o(security_tag),
        .security_valid_i(security_valid),
        .security_error_i(security_error),
        .security_alloc_addr_i(security_alloc_addr),
        .result_o(result_o),
        .result_tag_o(result_tag_o),
        .result_valid_o(result_valid_o),
        .exception_o(exception_o),
        .exception_code_o(exception_code_o)
    );

    mcu_memory_security #(
        .HAT_ENTRIES(HAT_ENTRIES),
        .POOL_BLOCKS(POOL_BLOCKS),
        .POOL_BLOCK_SIZE(POOL_BLOCK_SIZE),
        .SEARCH_POLICY(SEARCH_POLICY)
    ) mem_security (
        .clk(clk),
        .rst_n(rst_n),
        .enable_i(security_enable),
        .operation_i(security_operation),
        .addr_i(security_addr),
        .size_i(security_size),
        .tag_i(security_tag),
        .stack_ptr_i(stack_ptr_i),
        .alloc_addr_o(security_alloc_addr),
        .valid_o(security_valid),
        .error_o(security_error),
        .error_type_o(security_error_type),
        .stack_overflow_o(stack_overflow_o),
        .ptr_freed_o(ptr_freed_o),
        .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(ptr_query_addr_i),
        .ptr_query_en_i(ptr_query_en_i)
    );
endmodule
