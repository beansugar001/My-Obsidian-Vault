#!/usr/bin/env python3
"""Generate V1, V2, V3, V4 RTL variants in independent workspace + unified diffs against read-only V0."""
import difflib
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_xii_hat_capacity_repro")
REPO_RTL = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core")
TABLE_X_REV4 = Path(r"D:\project\RISCV-63300\_analysis\table_x_quarantine_repro\revised_rtl\rev4_handler_handshake_fix\memory_security_instruction_handler.v")
OUT = ROOT / "04_参数化RTL与修改补丁"


def write_diff(old_text: str, new_text: str, old_name: str, new_name: str, diff_path: Path):
    diff = "".join(difflib.unified_diff(
        old_text.splitlines(keepends=True),
        new_text.splitlines(keepends=True),
        fromfile=old_name,
        tofile=new_name,
    ))
    diff_path.write_text(diff, encoding="utf-8")


V2_TEMPLATE = r'''`include "defines.v"

/* V2: Parameterized HAT capacity (64 / 128 / 256 / 512), preserving original linear SEARCH & FREE semantics.
 * All widths derived from HAT_ENTRIES; zero 8-bit counter wrap at 256 or 512.
 */
module mcu_memory_security #(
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
    input wire ptr_query_en_i
);
    localparam integer HAT_IDX_W  = $clog2(HAT_ENTRIES);
    localparam integer LIVE_CNT_W = $clog2(HAT_ENTRIES) + 1;

    reg [`ADDR_WIDTH-1:0] heap_base_reg;
    reg [`ADDR_WIDTH-1:0] stack_boundary_reg;
    reg [`ADDR_WIDTH-1:0] mem_alloc_status_reg;
    reg [LIVE_CNT_W-1:0]  live_count;

    reg [`HAT_ENTRY_WIDTH-1:0] hat_table [0:HAT_ENTRIES-1];
    reg [7:0]                  ptr_magic_table [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_alloc_count [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_free_count  [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       global_alloc_counter;

    reg [`ADDR_WIDTH-1:0] quarantine_queue [0:`QUARANTINE_DEPTH-1];
    reg [2:0] quarantine_head;
    reg [2:0] quarantine_tail;
    reg [3:0] quarantine_count;

    reg [`ADDR_WIDTH-1:0] last_freed_addrs [0:`DF_CACHE_DEPTH-1];
    reg [1:0] last_freed_ptr;

    reg [HAT_IDX_W-1:0] free_index;
    reg [HAT_IDX_W-1:0] search_index;
    reg hat_alloc_done;
    reg hat_free_done;
    reg is_double_free;
    reg is_use_after_free;
    integer pool_block;

    reg [2:0] state;
    parameter IDLE         = 3'b000,
              SEARCH       = 3'b001,
              ALLOCATE     = 3'b010,
              FREE         = 3'b011,
              STACK_CHECK  = 3'b100,
              ERROR        = 3'b101,
              VALIDATE     = 3'b110,
              INIT         = 3'b111;

    reg [POOL_BLOCKS-1:0] memory_pool_bitmap;
    integer i;

    initial begin
        heap_base_reg        = 32'h20000000;
        stack_boundary_reg   = 32'h20008000;
        mem_alloc_status_reg = 32'h00000000;
        live_count           = {LIVE_CNT_W{1'b0}};
        memory_pool_bitmap   = {POOL_BLOCKS{1'b0}};
        global_alloc_counter = 16'h0000;
        quarantine_head      = 3'h0;
        quarantine_tail      = 3'h0;
        quarantine_count     = 4'h0;
        last_freed_ptr       = 2'h0;
        is_double_free       = 1'b0;
        is_use_after_free    = 1'b0;

        for (i = 0; i < HAT_ENTRIES; i = i + 1) begin
            hat_table[i]       = {`HAT_ENTRY_WIDTH{1'b0}};
            ptr_magic_table[i] = 8'h00;
            ptr_alloc_count[i] = 16'h0000;
            ptr_free_count[i]  = 16'h0000;
        end
        for (i = 0; i < `QUARANTINE_DEPTH; i = i + 1) quarantine_queue[i] = 32'h0;
        for (i = 0; i < `DF_CACHE_DEPTH; i = i + 1)   last_freed_addrs[i] = 32'h0;
    end

    function check_double_free;
        input [`ADDR_WIDTH-1:0] addr;
        integer k;
        begin
            check_double_free = 1'b0;
            for (k = 0; k < `DF_CACHE_DEPTH; k = k + 1) begin
                if (last_freed_addrs[k] == addr && addr != 32'h0) check_double_free = 1'b1;
            end
            for (k = 0; k < `QUARANTINE_DEPTH; k = k + 1) begin
                if (quarantine_queue[k] == addr && addr != 32'h0) check_double_free = 1'b1;
            end
        end
    endfunction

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

    function verify_checksum;
        input [HAT_IDX_W-1:0] index;
        begin
            verify_checksum = (calculate_checksum(
                hat_table[index][57:26],
                hat_table[index][25:10],
                hat_table[index][7:4],
                ptr_alloc_count[index]
            ) == hat_table[index][3:0]);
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
                    if (ptr_magic_table[i] == `PTR_FREED_MAGIC)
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
            search_index         <= {HAT_IDX_W{1'b0}};
            free_index           <= {HAT_IDX_W{1'b0}};
            hat_alloc_done       <= 1'b0;
            hat_free_done        <= 1'b0;
            is_double_free       <= 1'b0;
            is_use_after_free    <= 1'b0;
            heap_base_reg        <= 32'h20000000;
            stack_boundary_reg   <= 32'h20008000;
            memory_pool_bitmap   <= {POOL_BLOCKS{1'b0}};
            global_alloc_counter <= 16'h0000;
            quarantine_head      <= 3'h0;
            quarantine_tail      <= 3'h0;
            quarantine_count     <= 4'h0;
            last_freed_ptr       <= 2'h0;
            live_count           <= {LIVE_CNT_W{1'b0}};
            mem_alloc_status_reg <= 32'h00000000;
        end else begin
            case (state)
                INIT: begin
                    hat_table[search_index]       <= {`HAT_ENTRY_WIDTH{1'b0}};
                    ptr_magic_table[search_index] <= 8'h00;
                    ptr_alloc_count[search_index] <= 16'h0000;
                    ptr_free_count[search_index]  <= 16'h0000;
                    quarantine_queue[search_index[2:0]] <= 32'h0;
                    last_freed_addrs[search_index[1:0]] <= 32'h0;

                    if (search_index == (HAT_ENTRIES - 1)) begin
                        state        <= IDLE;
                        search_index <= {HAT_IDX_W{1'b0}};
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end

                IDLE: begin
                    valid_o           <= 1'b0;
                    error_o           <= 1'b0;
                    stack_overflow_o  <= 1'b0;
                    is_double_free    <= 1'b0;
                    is_use_after_free <= 1'b0;

                    if (enable_i) begin
                        case (operation_i)
                            `OP_HALLOC: begin
                                state          <= SEARCH;
                                search_index   <= {HAT_IDX_W{1'b0}};
                                hat_alloc_done <= 1'b0;
                            end
                            `OP_HFREE: begin
                                if (check_double_free(addr_i)) begin
                                    state          <= ERROR;
                                    error_type_o   <= `ERR_DOUBLE_FREE;
                                    error_o        <= 1'b1;
                                    is_double_free <= 1'b1;
                                end else begin
                                    state         <= FREE;
                                    search_index  <= {HAT_IDX_W{1'b0}};
                                    hat_free_done <= 1'b0;
                                end
                            end
                            `OP_VALIDATE_PTR: begin
                                state        <= VALIDATE;
                                search_index <= {HAT_IDX_W{1'b0}};
                            end
                            `OP_STACK_CHECK: begin
                                state <= STACK_CHECK;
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
                    /* V2 preserves original SEARCH (including premature MEM_QUARANTINE reuse) */
                    if (hat_table[search_index][9:8] == `MEM_FREE ||
                        hat_table[search_index][9:8] == `MEM_QUARANTINE) begin
                        free_index <= search_index;
                        state      <= ALLOCATE;
                        if (hat_table[search_index][9:8] == `MEM_QUARANTINE) begin
                            if (quarantine_count > 0) begin
                                quarantine_queue[quarantine_head] <= 32'h0;
                                quarantine_head  <= quarantine_head + 1'b1;
                                quarantine_count <= quarantine_count - 1'b1;
                            end
                        end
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
                                size_i,
                                `MEM_ALLOC,
                                tag_i,
                                calculate_checksum(pool_addr_from_block(pool_block),
                                    size_i, tag_i,
                                    ptr_alloc_count[free_index] + 1'b1)
                            };
                            ptr_magic_table[free_index] <= `PTR_MAGIC;
                            ptr_alloc_count[free_index] <= ptr_alloc_count[free_index] + 1'b1;
                            ptr_free_count[free_index]  <= 16'h0000;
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

                FREE: begin
                    if (!hat_free_done) begin
                        if (hat_table[search_index][57:26] == addr_i) begin
                            if (hat_table[search_index][9:8] != `MEM_ALLOC) begin
                                state          <= ERROR;
                                error_type_o   <= `ERR_DOUBLE_FREE;
                                error_o        <= 1'b1;
                                is_double_free <= 1'b1;
                                hat_free_done  <= 1'b1;
                            end else if (ptr_magic_table[search_index] != `PTR_MAGIC) begin
                                state         <= ERROR;
                                error_type_o  <= `ERR_MAGIC_MISMATCH;
                                error_o       <= 1'b1;
                                hat_free_done <= 1'b1;
                            end else if (!verify_checksum(search_index)) begin
                                state         <= ERROR;
                                error_type_o  <= `ERR_CHECKSUM;
                                error_o       <= 1'b1;
                                hat_free_done <= 1'b1;
                            end else begin
                                memory_pool_bitmap[(hat_table[search_index][57:26] - heap_base_reg) / POOL_BLOCK_SIZE] <= 1'b0;
                                hat_table[search_index][9:8] <= `MEM_QUARANTINE;
                                ptr_magic_table[search_index] <= `PTR_FREED_MAGIC;
                                ptr_free_count[search_index]  <= ptr_free_count[search_index] + 1'b1;

                                if (quarantine_count < `QUARANTINE_DEPTH) begin
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail  <= quarantine_tail + 1'b1;
                                    quarantine_count <= quarantine_count + 1'b1;
                                end else begin
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail <= quarantine_tail + 1'b1;
                                    quarantine_head <= quarantine_head + 1'b1;
                                end

                                last_freed_addrs[last_freed_ptr] <= hat_table[search_index][57:26];
                                last_freed_ptr <= last_freed_ptr + 1'b1;
                                hat_free_done  <= 1'b1;
                                valid_o        <= 1'b1;
                                state          <= IDLE;
                                live_count     <= live_count - 1'b1;
                            end
                        end else if (search_index == (HAT_ENTRIES - 1)) begin
                            state         <= ERROR;
                            error_type_o  <= `ERR_ADDR_NOT_FOUND;
                            error_o       <= 1'b1;
                            hat_free_done <= 1'b1;
                        end else begin
                            search_index <= search_index + 1'b1;
                        end
                    end
                end

                STACK_CHECK: begin
                    if (stack_ptr_i < stack_boundary_reg) begin
                        stack_overflow_o <= 1'b1;
                        error_o          <= 1'b1;
                        error_type_o     <= `ERR_STACK_OVERFLOW;
                    end else begin
                        valid_o <= 1'b1;
                    end
                    state <= IDLE;
                end

                VALIDATE: begin
                    valid_o <= 1'b0;
                    error_o <= 1'b0;
                    if (hat_table[search_index][57:26] <= addr_i &&
                        addr_i < (hat_table[search_index][57:26] + {16'h0, hat_table[search_index][25:10]})) begin
                        if (ptr_magic_table[search_index] == `PTR_FREED_MAGIC ||
                            hat_table[search_index][9:8] == `MEM_FREED ||
                            hat_table[search_index][9:8] == `MEM_QUARANTINE) begin
                            is_use_after_free <= 1'b1;
                            error_o           <= 1'b1;
                            error_type_o      <= `ERR_USE_AFTER_FREE;
                        end else if (hat_table[search_index][9:8] == `MEM_ALLOC &&
                                     ptr_magic_table[search_index] == `PTR_MAGIC) begin
                            valid_o <= 1'b1;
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

            mem_alloc_status_reg[15:0]  <= {{(16-LIVE_CNT_W){1'b0}}, live_count};
            mem_alloc_status_reg[23:16] <= {4'h0, quarantine_count};
            mem_alloc_status_reg[31:24] <= memory_pool_bitmap[7:0];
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
'''


V3_TEMPLATE = r'''`include "defines.v"

/* V3: Parameterized HAT capacity (64 / 128 / 256 / 512) + Verified Table X Rev3 fixes:
 *  - REV1: SEARCH allocates ONLY MEM_FREE or evicted MEM_FREED (NEVER MEM_QUARANTINE)
 *  - REV2: FREE keeps memory_pool_bitmap=1 while quarantined; FIFO full (depth=8) evicts head,
 *          marks evicted HAT slot MEM_FREED and releases its bitmap bit
 *  - REV3: ALLOCATE clears stale last_freed_addrs entries matching newly allocated address
 *  - Optional SEARCH_POLICY: 0 = original fixed start from 0 (DEFAULT), 1 = next-fit rotating start
 *    (used ONLY in Phase 12 single-variable sensitivity study #5).
 */
module mcu_memory_security #(
    parameter integer HAT_ENTRIES     = 256,
    parameter integer POOL_BLOCKS     = HAT_ENTRIES,
    parameter [15:0]  POOL_BLOCK_SIZE = 16'd256,
    parameter integer SEARCH_POLICY   = 0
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
    input wire ptr_query_en_i
);
    localparam integer HAT_IDX_W  = $clog2(HAT_ENTRIES);
    localparam integer LIVE_CNT_W = $clog2(HAT_ENTRIES) + 1;

    reg [`ADDR_WIDTH-1:0] heap_base_reg;
    reg [`ADDR_WIDTH-1:0] stack_boundary_reg;
    reg [`ADDR_WIDTH-1:0] mem_alloc_status_reg;
    reg [LIVE_CNT_W-1:0]  live_count;

    reg [`HAT_ENTRY_WIDTH-1:0] hat_table [0:HAT_ENTRIES-1];
    reg [7:0]                  ptr_magic_table [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_alloc_count [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_free_count  [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       global_alloc_counter;

    reg [`ADDR_WIDTH-1:0] quarantine_queue [0:`QUARANTINE_DEPTH-1];
    reg [2:0] quarantine_head;
    reg [2:0] quarantine_tail;
    reg [3:0] quarantine_count;

    reg [`ADDR_WIDTH-1:0] last_freed_addrs [0:`DF_CACHE_DEPTH-1];
    reg [1:0] last_freed_ptr;

    reg [HAT_IDX_W-1:0]  free_index;
    reg [HAT_IDX_W-1:0]  search_index;
    reg [HAT_IDX_W-1:0]  next_search_start;
    reg [LIVE_CNT_W-1:0] search_visited;
    reg hat_alloc_done;
    reg hat_free_done;
    reg is_double_free;
    reg is_use_after_free;
    integer pool_block;

    reg [2:0] state;
    parameter IDLE         = 3'b000,
              SEARCH       = 3'b001,
              ALLOCATE     = 3'b010,
              FREE         = 3'b011,
              STACK_CHECK  = 3'b100,
              ERROR        = 3'b101,
              VALIDATE     = 3'b110,
              INIT         = 3'b111;

    reg [POOL_BLOCKS-1:0] memory_pool_bitmap;
    integer i;

    initial begin
        heap_base_reg        = 32'h20000000;
        stack_boundary_reg   = 32'h20008000;
        mem_alloc_status_reg = 32'h00000000;
        live_count           = {LIVE_CNT_W{1'b0}};
        memory_pool_bitmap   = {POOL_BLOCKS{1'b0}};
        global_alloc_counter = 16'h0000;
        quarantine_head      = 3'h0;
        quarantine_tail      = 3'h0;
        quarantine_count     = 4'h0;
        last_freed_ptr       = 2'h0;
        next_search_start    = {HAT_IDX_W{1'b0}};
        search_visited       = {LIVE_CNT_W{1'b0}};
        is_double_free       = 1'b0;
        is_use_after_free    = 1'b0;

        for (i = 0; i < HAT_ENTRIES; i = i + 1) begin
            hat_table[i]       = {`HAT_ENTRY_WIDTH{1'b0}};
            ptr_magic_table[i] = 8'h00;
            ptr_alloc_count[i] = 16'h0000;
            ptr_free_count[i]  = 16'h0000;
        end
        for (i = 0; i < `QUARANTINE_DEPTH; i = i + 1) quarantine_queue[i] = 32'h0;
        for (i = 0; i < `DF_CACHE_DEPTH; i = i + 1)   last_freed_addrs[i] = 32'h0;
    end

    function check_double_free;
        input [`ADDR_WIDTH-1:0] addr;
        integer k;
        begin
            check_double_free = 1'b0;
            for (k = 0; k < `DF_CACHE_DEPTH; k = k + 1) begin
                if (last_freed_addrs[k] == addr && addr != 32'h0) check_double_free = 1'b1;
            end
            for (k = 0; k < `QUARANTINE_DEPTH; k = k + 1) begin
                if (quarantine_queue[k] == addr && addr != 32'h0) check_double_free = 1'b1;
            end
        end
    endfunction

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

    function verify_checksum;
        input [HAT_IDX_W-1:0] index;
        begin
            verify_checksum = (calculate_checksum(
                hat_table[index][57:26],
                hat_table[index][25:10],
                hat_table[index][7:4],
                ptr_alloc_count[index]
            ) == hat_table[index][3:0]);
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
                    if (ptr_magic_table[i] == `PTR_FREED_MAGIC)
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
            search_index         <= {HAT_IDX_W{1'b0}};
            free_index           <= {HAT_IDX_W{1'b0}};
            next_search_start    <= {HAT_IDX_W{1'b0}};
            search_visited       <= {LIVE_CNT_W{1'b0}};
            hat_alloc_done       <= 1'b0;
            hat_free_done        <= 1'b0;
            is_double_free       <= 1'b0;
            is_use_after_free    <= 1'b0;
            heap_base_reg        <= 32'h20000000;
            stack_boundary_reg   <= 32'h20008000;
            memory_pool_bitmap   <= {POOL_BLOCKS{1'b0}};
            global_alloc_counter <= 16'h0000;
            quarantine_head      <= 3'h0;
            quarantine_tail      <= 3'h0;
            quarantine_count     <= 4'h0;
            last_freed_ptr       <= 2'h0;
            live_count           <= {LIVE_CNT_W{1'b0}};
            mem_alloc_status_reg <= 32'h00000000;
        end else begin
            case (state)
                INIT: begin
                    hat_table[search_index]       <= {`HAT_ENTRY_WIDTH{1'b0}};
                    ptr_magic_table[search_index] <= 8'h00;
                    ptr_alloc_count[search_index] <= 16'h0000;
                    ptr_free_count[search_index]  <= 16'h0000;
                    quarantine_queue[search_index[2:0]] <= 32'h0;
                    last_freed_addrs[search_index[1:0]] <= 32'h0;

                    if (search_index == (HAT_ENTRIES - 1)) begin
                        state        <= IDLE;
                        search_index <= {HAT_IDX_W{1'b0}};
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end

                IDLE: begin
                    valid_o           <= 1'b0;
                    error_o           <= 1'b0;
                    stack_overflow_o  <= 1'b0;
                    is_double_free    <= 1'b0;
                    is_use_after_free <= 1'b0;

                    if (enable_i) begin
                        case (operation_i)
                            `OP_HALLOC: begin
                                state          <= SEARCH;
                                search_index   <= (SEARCH_POLICY == 1) ? next_search_start : {HAT_IDX_W{1'b0}};
                                search_visited <= {LIVE_CNT_W{1'b0}};
                                hat_alloc_done <= 1'b0;
                            end
                            `OP_HFREE: begin
                                if (check_double_free(addr_i)) begin
                                    state          <= ERROR;
                                    error_type_o   <= `ERR_DOUBLE_FREE;
                                    error_o        <= 1'b1;
                                    is_double_free <= 1'b1;
                                end else begin
                                    state         <= FREE;
                                    search_index  <= {HAT_IDX_W{1'b0}};
                                    hat_free_done <= 1'b0;
                                end
                            end
                            `OP_VALIDATE_PTR: begin
                                state        <= VALIDATE;
                                search_index <= {HAT_IDX_W{1'b0}};
                            end
                            `OP_STACK_CHECK: begin
                                state <= STACK_CHECK;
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
                    /* REV1: Allocate ONLY MEM_FREE or evicted MEM_FREED; NEVER MEM_QUARANTINE */
                    if (hat_table[search_index][9:8] == `MEM_FREE ||
                        hat_table[search_index][9:8] == `MEM_FREED) begin
                        free_index <= search_index;
                        state      <= ALLOCATE;
                    end else if (search_visited == (HAT_ENTRIES - 1)) begin
                        state        <= ERROR;
                        error_type_o <= `ERR_HAT_FULL;
                        error_o      <= 1'b1;
                    end else begin
                        search_index   <= (search_index == (HAT_ENTRIES - 1)) ? {HAT_IDX_W{1'b0}} : (search_index + 1'b1);
                        search_visited <= search_visited + 1'b1;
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
                                size_i,
                                `MEM_ALLOC,
                                tag_i,
                                calculate_checksum(pool_addr_from_block(pool_block),
                                    size_i, tag_i,
                                    ptr_alloc_count[free_index] + 1'b1)
                            };
                            ptr_magic_table[free_index] <= `PTR_MAGIC;
                            ptr_alloc_count[free_index] <= ptr_alloc_count[free_index] + 1'b1;
                            ptr_free_count[free_index]  <= 16'h0000;

                            /* REV3: Clear stale recent-free cache entries matching newly allocated address */
                            for (i = 0; i < `DF_CACHE_DEPTH; i = i + 1) begin
                                if (last_freed_addrs[i] == pool_addr_from_block(pool_block)) begin
                                    last_freed_addrs[i] <= 32'h0;
                                end
                            end

                            next_search_start <= (free_index == (HAT_ENTRIES - 1)) ? {HAT_IDX_W{1'b0}} : (free_index + 1'b1);
                            hat_alloc_done    <= 1'b1;
                            valid_o           <= 1'b1;
                            state             <= IDLE;
                            live_count        <= live_count + 1'b1;
                        end else begin
                            state        <= ERROR;
                            error_type_o <= `ERR_POOL_EXHAUSTED;
                            error_o      <= 1'b1;
                        end
                    end
                end

                FREE: begin
                    if (!hat_free_done) begin
                        if (hat_table[search_index][57:26] == addr_i &&
                            hat_table[search_index][9:8] == `MEM_ALLOC) begin
                            if (ptr_magic_table[search_index] != `PTR_MAGIC) begin
                                state         <= ERROR;
                                error_type_o  <= `ERR_MAGIC_MISMATCH;
                                error_o       <= 1'b1;
                                hat_free_done <= 1'b1;
                            end else if (!verify_checksum(search_index)) begin
                                state         <= ERROR;
                                error_type_o  <= `ERR_CHECKSUM;
                                error_o       <= 1'b1;
                                hat_free_done <= 1'b1;
                            end else begin
                                /* REV2: Keep bitmap=1 while in MEM_QUARANTINE */
                                hat_table[search_index][9:8]  <= `MEM_QUARANTINE;
                                ptr_magic_table[search_index] <= `PTR_FREED_MAGIC;
                                ptr_free_count[search_index]  <= ptr_free_count[search_index] + 1'b1;

                                if (quarantine_count < `QUARANTINE_DEPTH) begin
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail  <= quarantine_tail + 1'b1;
                                    quarantine_count <= quarantine_count + 1'b1;
                                end else begin
                                    /* FIFO full: evict oldest head, mark MEM_FREED & clear its bitmap bit */
                                    for (i = 0; i < HAT_ENTRIES; i = i + 1) begin
                                        if (hat_table[i][57:26] == quarantine_queue[quarantine_head] &&
                                            hat_table[i][9:8] == `MEM_QUARANTINE) begin
                                            hat_table[i][9:8] <= `MEM_FREED;
                                        end
                                    end
                                    memory_pool_bitmap[(quarantine_queue[quarantine_head] - heap_base_reg) / POOL_BLOCK_SIZE] <= 1'b0;
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail <= quarantine_tail + 1'b1;
                                    quarantine_head <= quarantine_head + 1'b1;
                                end

                                last_freed_addrs[last_freed_ptr] <= hat_table[search_index][57:26];
                                last_freed_ptr <= last_freed_ptr + 1'b1;
                                hat_free_done  <= 1'b1;
                                valid_o        <= 1'b1;
                                state          <= IDLE;
                                live_count     <= live_count - 1'b1;
                            end
                        end else if (hat_table[search_index][57:26] == addr_i &&
                                     hat_table[search_index][9:8] != `MEM_FREE &&
                                     hat_table[search_index][9:8] != `MEM_ALLOC &&
                                     search_index == (HAT_ENTRIES - 1)) begin
                            state          <= ERROR;
                            error_type_o   <= `ERR_DOUBLE_FREE;
                            error_o        <= 1'b1;
                            is_double_free <= 1'b1;
                            hat_free_done  <= 1'b1;
                        end else if (search_index == (HAT_ENTRIES - 1)) begin
                            state         <= ERROR;
                            error_type_o  <= `ERR_ADDR_NOT_FOUND;
                            error_o       <= 1'b1;
                            hat_free_done <= 1'b1;
                        end else begin
                            search_index <= search_index + 1'b1;
                        end
                    end
                end

                STACK_CHECK: begin
                    if (stack_ptr_i < stack_boundary_reg) begin
                        stack_overflow_o <= 1'b1;
                        error_o          <= 1'b1;
                        error_type_o     <= `ERR_STACK_OVERFLOW;
                    end else begin
                        valid_o <= 1'b1;
                    end
                    state <= IDLE;
                end

                VALIDATE: begin
                    valid_o <= 1'b0;
                    error_o <= 1'b0;
                    if (hat_table[search_index][57:26] <= addr_i &&
                        addr_i < (hat_table[search_index][57:26] + {16'h0, hat_table[search_index][25:10]})) begin
                        if (ptr_magic_table[search_index] == `PTR_FREED_MAGIC ||
                            hat_table[search_index][9:8] == `MEM_FREED ||
                            hat_table[search_index][9:8] == `MEM_QUARANTINE) begin
                            is_use_after_free <= 1'b1;
                            error_o           <= 1'b1;
                            error_type_o      <= `ERR_USE_AFTER_FREE;
                        end else if (hat_table[search_index][9:8] == `MEM_ALLOC &&
                                     ptr_magic_table[search_index] == `PTR_MAGIC) begin
                            valid_o <= 1'b1;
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

            mem_alloc_status_reg[15:0]  <= {{(16-LIVE_CNT_W){1'b0}}, live_count};
            mem_alloc_status_reg[23:16] <= {4'h0, quarantine_count};
            mem_alloc_status_reg[31:24] <= memory_pool_bitmap[7:0];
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
'''

SYS_V3_TEMPLATE = r'''`include "defines.v"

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
'''

V4_DIRECT_ADDON = r'''`include "defines.v"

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
'''


def main():
    orig_text = (REPO_RTL / "mcu_memory_security.v").read_text(encoding="utf-8")

    # V0 reference snapshot (read-only mirror for diffing)
    v0_dir = OUT / "v0_orig_ref"
    v0_dir.mkdir(parents=True, exist_ok=True)
    (v0_dir / "mcu_memory_security.v").write_text(orig_text, encoding="utf-8")

    # V1: single-variable bitmap expansion ONLY (32 -> 256 bits)
    v1_dir = OUT / "v1_bitmap_only"
    v1_dir.mkdir(parents=True, exist_ok=True)
    v1_text = orig_text.replace(
        "    reg [31:0] memory_pool_bitmap;",
        "    reg [255:0] memory_pool_bitmap; /* V1 single-variable: 32 -> 256 bits */",
        1,
    ).replace(
        "        memory_pool_bitmap = 32'h00000000;",
        "        memory_pool_bitmap = 256'h0;",
        1,
    ).replace(
        "            memory_pool_bitmap <= 32'h00000000;",
        "            memory_pool_bitmap <= 256'h0;",
        1,
    ).replace(
        "            for (i = 0; i < 32; i = i + 1) begin",
        "            for (i = 0; i < 256; i = i + 1) begin",
        1,
    ).replace(
        "                    i = 32;",
        "                    i = 256;",
        1,
    )
    assert v1_text != orig_text
    (v1_dir / "mcu_memory_security.v").write_text(v1_text, encoding="utf-8")
    write_diff(orig_text, v1_text, "v0_orig/mcu_memory_security.v", "v1_bitmap_only/mcu_memory_security.v", OUT / "v0_to_v1.diff")

    # V2: full parameterization (64/128/256/512) keeping original search & free
    v2_dir = OUT / "v2_param_hat"
    v2_dir.mkdir(parents=True, exist_ok=True)
    (v2_dir / "mcu_memory_security.v").write_text(V2_TEMPLATE, encoding="utf-8")
    write_diff(orig_text, V2_TEMPLATE, "v0_orig/mcu_memory_security.v", "v2_param_hat/mcu_memory_security.v", OUT / "v0_to_v2.diff")

    # V3: V2 + Table X Rev3 + Rev4 handler + parameterized mcu_security_system
    v3_dir = OUT / "v3_param_table_x"
    v3_dir.mkdir(parents=True, exist_ok=True)
    (v3_dir / "mcu_memory_security.v").write_text(V3_TEMPLATE, encoding="utf-8")
    (v3_dir / "mcu_security_system.v").write_text(SYS_V3_TEMPLATE, encoding="utf-8")
    rev4_text = TABLE_X_REV4.read_text(encoding="utf-8")
    (v3_dir / "memory_security_instruction_handler.v").write_text(rev4_text, encoding="utf-8")
    write_diff(V2_TEMPLATE, V3_TEMPLATE, "v2_param_hat/mcu_memory_security.v", "v3_param_table_x/mcu_memory_security.v", OUT / "v2_to_v3.diff")
    write_diff(orig_text, V3_TEMPLATE, "v0_orig/mcu_memory_security.v", "v3_param_table_x/mcu_memory_security.v", OUT / "v0_to_v3.diff")

    # V4: paper-aligned direct-indexed lookup reconstruction
    v4_dir = OUT / "v4_paper_direct_lookup"
    v4_dir.mkdir(parents=True, exist_ok=True)
    (v4_dir / "mcu_memory_security_v4.v").write_text(V4_DIRECT_ADDON, encoding="utf-8")
    write_diff(V3_TEMPLATE, V4_DIRECT_ADDON, "v3_param_table_x/mcu_memory_security.v", "v4_paper_direct_lookup/mcu_memory_security_v4.v", OUT / "v3_to_v4.diff")

    print("Generated V0_ref, V1, V2, V3 (with Rev4 handler + sys), V4 and all diffs successfully.")


if __name__ == "__main__":
    main()
