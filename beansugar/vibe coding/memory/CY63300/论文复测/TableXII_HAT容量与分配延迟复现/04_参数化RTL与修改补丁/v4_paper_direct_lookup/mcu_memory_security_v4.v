`include "defines.v"

/* V4 (STRICTLY LABELED PAPER-ALIGNED RECONSTRUCTION — NOT ORIGINAL RTL):
 * Extends V3 with direct-indexed HAT lookup per Paper Section IV Eq. 4:
 *   slot = PID[log2(N)-1:0]  (operation_i == 3'b110, addr_i holds object slot/PID)
 * Returns base address on alloc_addr_o, generation on ptr_gen_o, valid_o=1 in 2 cycles
 * (1 cycle IDLE->DIRECT_LOOKUP + 1 cycle read & check).
 */
module mcu_memory_security_v4 #(
    parameter integer HAT_ENTRIES     = 256,
    parameter integer POOL_BLOCKS     = HAT_ENTRIES,
    parameter [15:0]  POOL_BLOCK_SIZE = 16'd256
)(
    input wire clk,
    input wire rst_n,

    input wire enable_i,
    input wire [2:0] operation_i,
    input wire [`ADDR_WIDTH-1:0] addr_i,
    input wire [`SIZE_WIDTH-1:0] size_i,
    input wire [`TAG_WIDTH-1:0] tag_i,
    input wire [`ADDR_WIDTH-1:0] stack_ptr_i,

    output reg [`ADDR_WIDTH-1:0] alloc_addr_o,
    output reg valid_o,
    output reg error_o,
    output reg [3:0] error_type_o,
    output reg stack_overflow_o,

    output reg ptr_freed_o,
    output reg [`GEN_WIDTH-1:0] ptr_gen_o,
    input wire [`ADDR_WIDTH-1:0] ptr_query_addr_i,
    input wire ptr_query_en_i,
    output reg [`ADDR_WIDTH-1:0] lookup_base_o,
    output reg [`SIZE_WIDTH-1:0] lookup_size_o,
    output reg [`GEN_WIDTH-1:0]  lookup_gen_o
);
    localparam integer HAT_IDX_W  = $clog2(HAT_ENTRIES);
    localparam integer LIVE_CNT_W = $clog2(HAT_ENTRIES) + 1;
    localparam [2:0]   OP_LOOKUP_ID = 3'b110;

    reg [`ADDR_WIDTH-1:0] heap_base_reg;
    reg [`ADDR_WIDTH-1:0] stack_boundary_reg;
    reg [LIVE_CNT_W-1:0]  live_count;

    reg [`HAT_ENTRY_WIDTH-1:0] hat_table [0:HAT_ENTRIES-1];
    reg [7:0]                  ptr_magic_table [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_alloc_count [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       global_alloc_counter;

    reg [HAT_IDX_W-1:0] free_index;
    reg [HAT_IDX_W-1:0] search_index;
    reg [HAT_IDX_W-1:0] direct_idx;
    reg hat_alloc_done;
    integer pool_block;

    reg [2:0] state;
    parameter IDLE          = 3'b000,
              SEARCH        = 3'b001,
              ALLOCATE      = 3'b010,
              DIRECT_LOOKUP = 3'b011,
              ERROR         = 3'b101,
              VALIDATE      = 3'b110,
              INIT          = 3'b111;

    reg [POOL_BLOCKS-1:0] memory_pool_bitmap;
    integer i;

    function [3:0] calculate_checksum;
        input [`ADDR_WIDTH-1:0] addr;
        input [`SIZE_WIDTH-1:0] size;
        input [`TAG_WIDTH-1:0]  tag;
        input [`GEN_WIDTH-1:0]  counter;
        begin
            calculate_checksum = (addr[3:0] ^ addr[11:8]) ^
                                 (size[3:0] ^ size[11:8]) ^
                                 tag ^ counter[3:0];
        end
    endfunction

    always @(*) begin
        ptr_freed_o = 1'b0;
        ptr_gen_o   = 16'h0000;
        if (ptr_query_en_i) begin
            for (i = 0; i < HAT_ENTRIES; i = i + 1) begin
                if (hat_table[i][57:26] <= ptr_query_addr_i &&
                    ptr_query_addr_i < (hat_table[i][57:26] + {16'h0, hat_table[i][25:10]})) begin
                    if (hat_table[i][9:8] == `MEM_FREED || hat_table[i][9:8] == `MEM_QUARANTINE)
                        ptr_freed_o = 1'b1;
                    ptr_gen_o = ptr_alloc_count[i];
                end
            end
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state                <= INIT;
            valid_o              <= 1'b0;
            error_o              <= 1'b0;
            error_type_o         <= `ERR_NONE;
            stack_overflow_o     <= 1'b0;
            alloc_addr_o         <= 32'h0;
            lookup_base_o        <= 32'h0;
            lookup_size_o        <= 16'h0;
            lookup_gen_o         <= 16'h0;
            search_index         <= {HAT_IDX_W{1'b0}};
            free_index           <= {HAT_IDX_W{1'b0}};
            direct_idx           <= {HAT_IDX_W{1'b0}};
            hat_alloc_done       <= 1'b0;
            heap_base_reg        <= 32'h20000000;
            stack_boundary_reg   <= 32'h20008000;
            memory_pool_bitmap   <= {POOL_BLOCKS{1'b0}};
            global_alloc_counter <= 16'h0000;
            live_count           <= {LIVE_CNT_W{1'b0}};
        end else begin
            case (state)
                INIT: begin
                    hat_table[search_index]       <= {`HAT_ENTRY_WIDTH{1'b0}};
                    ptr_magic_table[search_index] <= 8'h00;
                    ptr_alloc_count[search_index] <= 16'h0000;
                    if (search_index == (HAT_ENTRIES - 1)) begin
                        state        <= IDLE;
                        search_index <= {HAT_IDX_W{1'b0}};
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end
                IDLE: begin
                    valid_o          <= 1'b0;
                    error_o          <= 1'b0;
                    stack_overflow_o <= 1'b0;
                    if (enable_i) begin
                        case (operation_i)
                            `OP_HALLOC: begin
                                state          <= SEARCH;
                                search_index   <= {HAT_IDX_W{1'b0}};
                                hat_alloc_done <= 1'b0;
                            end
                            `OP_VALIDATE_PTR: begin
                                state        <= VALIDATE;
                                search_index <= {HAT_IDX_W{1'b0}};
                            end
                            OP_LOOKUP_ID: begin
                                /* Eq. 4 direct index by lower log2(N) bits */
                                direct_idx <= addr_i[HAT_IDX_W-1:0];
                                state      <= DIRECT_LOOKUP;
                            end
                            default: begin
                                state        <= ERROR;
                                error_type_o <= `ERR_INVALID_OP;
                                error_o      <= 1'b1;
                            end
                        endcase
                    end
                end
                SEARCH: begin
                    if (hat_table[search_index][9:8] == `MEM_FREE ||
                        hat_table[search_index][9:8] == `MEM_FREED) begin
                        free_index <= search_index;
                        state      <= ALLOCATE;
                    end else if (search_index == (HAT_ENTRIES - 1)) begin
                        state        <= ERROR;
                        error_type_o <= `ERR_HAT_FULL;
                        error_o      <= 1'b1;
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end
                ALLOCATE: begin
                    if (!hat_alloc_done) begin
                        pool_block = find_free_pool_block();
                        if (pool_block >= 0) begin
                            memory_pool_bitmap[pool_block] <= 1'b1;
                            alloc_addr_o                   <= pool_addr_from_block(pool_block);
                            global_alloc_counter           <= global_alloc_counter + 1'b1;
                            hat_table[free_index]          <= {
                                pool_addr_from_block(pool_block),
                                size_i, `MEM_ALLOC, tag_i,
                                calculate_checksum(pool_addr_from_block(pool_block), size_i, tag_i, ptr_alloc_count[free_index] + 1'b1)
                            };
                            ptr_magic_table[free_index] <= `PTR_MAGIC;
                            ptr_alloc_count[free_index] <= ptr_alloc_count[free_index] + 1'b1;
                            hat_alloc_done              <= 1'b1;
                            valid_o                     <= 1'b1;
                            state                       <= IDLE;
                            live_count                  <= live_count + 1'b1;
                        end else begin
                            state        <= ERROR;
                            error_type_o <= `ERR_POOL_EXHAUSTED;
                            error_o      <= 1'b1;
                        end
                    end
                end
                DIRECT_LOOKUP: begin
                    if (hat_table[direct_idx][9:8] == `MEM_ALLOC && ptr_magic_table[direct_idx] == `PTR_MAGIC) begin
                        lookup_base_o <= hat_table[direct_idx][57:26];
                        lookup_size_o <= hat_table[direct_idx][25:10];
                        lookup_gen_o  <= ptr_alloc_count[direct_idx];
                        valid_o       <= 1'b1;
                    end else begin
                        error_o      <= 1'b1;
                        error_type_o <= `ERR_INVALID_PTR;
                    end
                    state <= IDLE;
                end
                VALIDATE: begin
                    if (hat_table[search_index][57:26] <= addr_i &&
                        addr_i < (hat_table[search_index][57:26] + {16'h0, hat_table[search_index][25:10]})) begin
                        if (hat_table[search_index][9:8] == `MEM_ALLOC && ptr_magic_table[search_index] == `PTR_MAGIC)
                            valid_o <= 1'b1;
                        else begin
                            error_o      <= 1'b1;
                            error_type_o <= `ERR_USE_AFTER_FREE;
                        end
                        state <= IDLE;
                    end else if (search_index == (HAT_ENTRIES - 1)) begin
                        error_o      <= 1'b1;
                        error_type_o <= `ERR_INVALID_PTR;
                        state        <= IDLE;
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end
                ERROR: begin
                    error_o <= 1'b1;
                    state   <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end

    function integer find_free_pool_block;
        integer k;
        begin
            find_free_pool_block = -1;
            for (k = 0; k < POOL_BLOCKS; k = k + 1) begin
                if (memory_pool_bitmap[k] == 1'b0) begin
                    find_free_pool_block = k;
                    k = POOL_BLOCKS;
                end
            end
        end
    endfunction

    function [`ADDR_WIDTH-1:0] pool_addr_from_block;
        input integer block_idx;
        begin
            pool_addr_from_block = heap_base_reg + (block_idx * POOL_BLOCK_SIZE);
        end
    endfunction
endmodule
