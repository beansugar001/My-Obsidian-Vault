`include "defines.v"


module mcu_memory_security_rev5 (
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
    /* REV5 (Paper Eq. 9): Explicit versioned generation check inputs & outputs */
    input wire [`GEN_WIDTH-1:0] ptr_gen_i,
    input wire gen_check_en_i,
    output reg ptr_gen_mismatch_o
);


    reg [`ADDR_WIDTH-1:0] heap_base_reg;
    reg [`ADDR_WIDTH-1:0] stack_boundary_reg;
    reg [`ADDR_WIDTH-1:0] mem_alloc_status_reg;


    reg [`HAT_ENTRY_WIDTH-1:0] hat_table [`HAT_ENTRIES-1:0];


    reg [7:0] ptr_magic_table [`HAT_ENTRIES-1:0];
    reg [`GEN_WIDTH-1:0] ptr_alloc_count [`HAT_ENTRIES-1:0];
    reg [`GEN_WIDTH-1:0] ptr_free_count [`HAT_ENTRIES-1:0];
    reg [`GEN_WIDTH-1:0] global_alloc_counter;


    reg [`ADDR_WIDTH-1:0] quarantine_queue [`QUARANTINE_DEPTH-1:0];
    reg [2:0] quarantine_head;
    reg [2:0] quarantine_tail;
    reg [3:0] quarantine_count;


    reg [`ADDR_WIDTH-1:0] last_freed_addrs [`DF_CACHE_DEPTH-1:0];
    reg [1:0] last_freed_ptr;


    reg [`HAT_INDEX_WIDTH-1:0] free_index;
    reg [`HAT_INDEX_WIDTH-1:0] search_index;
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


    reg [31:0] memory_pool_bitmap;
    parameter POOL_BLOCK_SIZE = 16'd256;

    integer i;


    initial begin
        heap_base_reg = 32'h20000000;
        stack_boundary_reg = 32'h20008000;
        mem_alloc_status_reg = 32'h00000000;
        memory_pool_bitmap = 32'h00000000;
        global_alloc_counter = 16'h0000;

        quarantine_head = 3'h0;
        quarantine_tail = 3'h0;
        quarantine_count = 4'h0;
        last_freed_ptr = 2'h0;
        is_double_free = 1'b0;
        is_use_after_free = 1'b0;

        for (i = 0; i < `HAT_ENTRIES; i = i + 1) begin
            hat_table[i] = {`HAT_ENTRY_WIDTH{1'b0}};
            ptr_magic_table[i] = 8'h00;
            ptr_alloc_count[i] = 16'h0000;
            ptr_free_count[i] = 16'h0000;
        end

        for (i = 0; i < `QUARANTINE_DEPTH; i = i + 1) begin
            quarantine_queue[i] = 32'h0;
        end

        for (i = 0; i < `DF_CACHE_DEPTH; i = i + 1) begin
            last_freed_addrs[i] = 32'h0;
        end
    end


    function check_double_free;
        input [`ADDR_WIDTH-1:0] addr;
        integer i;
        begin
            check_double_free = 1'b0;

            for (i = 0; i < `DF_CACHE_DEPTH; i = i + 1) begin
                if (last_freed_addrs[i] == addr && addr != 32'h0) begin
                    check_double_free = 1'b1;
                end
            end

            for (i = 0; i < `QUARANTINE_DEPTH; i = i + 1) begin
                if (quarantine_queue[i] == addr && addr != 32'h0) begin
                    check_double_free = 1'b1;
                end
            end
        end
    endfunction


    function [`ADDR_WIDTH-1:0] quarantine_head_addr;
        begin
            if (quarantine_count > 0)
                quarantine_head_addr = quarantine_queue[quarantine_head];
            else
                quarantine_head_addr = 32'h0;
        end
    endfunction


    function validate_ptr_magic;
        input [`HAT_INDEX_WIDTH-1:0] index;
        begin
            validate_ptr_magic = (ptr_magic_table[index] == `PTR_MAGIC);
        end
    endfunction


    function [3:0] calculate_checksum;
        input [`ADDR_WIDTH-1:0] addr;
        input [`SIZE_WIDTH-1:0] size;
        input [`TAG_WIDTH-1:0] tag;
        input [`GEN_WIDTH-1:0] counter;
        begin
            calculate_checksum = (addr[3:0] ^ addr[11:8]) ^
                               (size[3:0] ^ size[11:8]) ^
                               tag ^ counter[3:0];
        end
    endfunction


    function verify_checksum;
        input [`HAT_INDEX_WIDTH-1:0] index;
        begin
            verify_checksum = (calculate_checksum(
                hat_table[index][57:26],
                hat_table[index][25:10],
                hat_table[index][7:4],
                ptr_alloc_count[index]
            ) == hat_table[index][3:0]);
        end
    endfunction


    always @ (*) begin
        ptr_freed_o = 1'b0;
        ptr_gen_o = 16'h0000;
        ptr_gen_mismatch_o = 1'b0;

        if (ptr_query_en_i) begin
            for (i = 0; i < `HAT_ENTRIES; i = i + 1) begin
                if (hat_table[i][25:10] != 16'h0 &&
                    hat_table[i][57:26] <= ptr_query_addr_i &&
                    ptr_query_addr_i < (hat_table[i][57:26] + {16'h0, hat_table[i][25:10]})) begin
                    if (hat_table[i][9:8] == `MEM_FREED ||
                        hat_table[i][9:8] == `MEM_QUARANTINE ||
                        ptr_magic_table[i] == `PTR_FREED_MAGIC) begin
                        ptr_freed_o = 1'b1;
                    end else if (gen_check_en_i && hat_table[i][9:8] == `MEM_ALLOC &&
                                 (ptr_gen_i != ptr_alloc_count[i] || !(ptr_alloc_count[i] > ptr_free_count[i]))) begin
                        ptr_gen_mismatch_o = 1'b1;
                    end
                    ptr_gen_o = ptr_alloc_count[i];
                end
            end
        end
    end


    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= INIT;
            valid_o <= 1'b0;
            error_o <= 1'b0;
            error_type_o <= `ERR_NONE;
            stack_overflow_o <= 1'b0;
            alloc_addr_o <= 32'h0;
            search_index <= 8'h0;
            hat_alloc_done <= 1'b0;
            hat_free_done <= 1'b0;
            is_double_free <= 1'b0;
            is_use_after_free <= 1'b0;

            heap_base_reg <= 32'h20000000;
            stack_boundary_reg <= 32'h20008000;
            memory_pool_bitmap <= 32'h00000000;
            global_alloc_counter <= 16'h0000;
            quarantine_head <= 3'h0;
            quarantine_tail <= 3'h0;
            quarantine_count <= 4'h0;
            last_freed_ptr <= 2'h0;
        end else begin
            case (state)
                INIT: begin

                    hat_table[search_index] <= {`HAT_ENTRY_WIDTH{1'b0}};
                    ptr_magic_table[search_index] <= 8'h00;
                    ptr_alloc_count[search_index] <= 16'h0000;
                    ptr_free_count[search_index] <= 16'h0000;


                    quarantine_queue[search_index[2:0]] <= 32'h0;

                    last_freed_addrs[search_index[1:0]] <= 32'h0;

                    if (search_index == (`HAT_ENTRIES - 1)) begin
                        state <= IDLE;
                        search_index <= 8'h0;
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end
                IDLE: begin
                    valid_o <= 1'b0;
                    error_o <= 1'b0;
                    stack_overflow_o <= 1'b0;
                    is_double_free <= 1'b0;
                    is_use_after_free <= 1'b0;

                    if (enable_i) begin
                        case (operation_i)
                            `OP_HALLOC: begin
                                state <= SEARCH;
                                search_index <= 8'h0;
                                hat_alloc_done <= 1'b0;
                            end
                            `OP_HFREE: begin

                                if (check_double_free(addr_i)) begin
                                    state <= ERROR;
                                    error_type_o <= `ERR_DOUBLE_FREE;
                                    error_o <= 1'b1;
                                    is_double_free <= 1'b1;
                                end else begin
                                    state <= FREE;
                                    search_index <= 8'h0;
                                    hat_free_done <= 1'b0;
                                end
                            end
                            `OP_VALIDATE_PTR: begin
                                state <= VALIDATE;
                                search_index <= 8'h0;
                            end
                            `OP_STACK_CHECK: begin
                                state <= STACK_CHECK;
                            end
                            default: begin
                                state <= ERROR;
                                error_type_o <= `ERR_INVALID_OP;
                            end
                        endcase
                    end
                end

                SEARCH: begin
                    /* REV1: Only allocate MEM_FREE or evicted MEM_FREED slots; NEVER MEM_QUARANTINE */
                    if (hat_table[search_index][9:8] == `MEM_FREE ||
                        hat_table[search_index][9:8] == `MEM_FREED) begin
                        free_index <= search_index;
                        state <= ALLOCATE;
                    end else if (search_index == (`HAT_ENTRIES - 1)) begin
                        state <= ERROR;
                        error_type_o <= `ERR_HAT_FULL;
                        error_o <= 1'b1;
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end

                ALLOCATE: begin
                    if (!hat_alloc_done) begin

                        pool_block = find_free_pool_block();
                        if (pool_block >= 0) begin

                            memory_pool_bitmap[pool_block] <= 1'b1;
                            alloc_addr_o <= pool_addr_from_block(pool_block);


                            if (ptr_magic_table[free_index] == `PTR_FREED_MAGIC) begin
                                ptr_magic_table[free_index] <= 8'h00;
                            end


                            global_alloc_counter <= global_alloc_counter + 1'b1;


                            hat_table[free_index] <= {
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
                            ptr_free_count[free_index] <= 16'h0000;

                            /* REV3: Clear stale recent-free cache entries matching newly allocated address */
                            for (i = 0; i < `DF_CACHE_DEPTH; i = i + 1) begin
                                if (last_freed_addrs[i] == pool_addr_from_block(pool_block)) begin
                                    last_freed_addrs[i] <= 32'h0;
                                end
                            end

                            hat_alloc_done <= 1'b1;
                            valid_o <= 1'b1;
                            state <= IDLE;


                            mem_alloc_status_reg[7:0] <= mem_alloc_status_reg[7:0] + 1'b1;
                        end else begin
                            state <= ERROR;
                            error_type_o <= `ERR_POOL_EXHAUSTED;
                            error_o <= 1'b1;
                        end
                    end
                end

                FREE: begin
                    if (!hat_free_done) begin

                        if (hat_table[search_index][57:26] == addr_i) begin

                            if (hat_table[search_index][9:8] != `MEM_ALLOC) begin

                                state <= ERROR;
                                error_type_o <= `ERR_DOUBLE_FREE;
                                error_o <= 1'b1;
                                is_double_free <= 1'b1;
                                hat_free_done <= 1'b1;
                            end

                            else if (ptr_magic_table[search_index] != `PTR_MAGIC) begin
                                state <= ERROR;
                                error_type_o <= `ERR_MAGIC_MISMATCH;
                                error_o <= 1'b1;
                                hat_free_done <= 1'b1;
                            end

                            else if (!verify_checksum(search_index)) begin
                                state <= ERROR;
                                error_type_o <= `ERR_CHECKSUM;
                                error_o <= 1'b1;
                                hat_free_done <= 1'b1;
                            end

                            else begin
                                /* REV2: Keep memory_pool_bitmap bit=1 while object is in MEM_QUARANTINE */
                                hat_table[search_index][9:8] <= `MEM_QUARANTINE;
                                ptr_magic_table[search_index] <= `PTR_FREED_MAGIC;
                                ptr_free_count[search_index] <= ptr_free_count[search_index] + 1'b1;

                                if (quarantine_count < `QUARANTINE_DEPTH) begin
                                    quarantine_queue[quarantine_tail] <= hat_table[search_index][57:26];
                                    quarantine_tail <= quarantine_tail + 1'b1;
                                    quarantine_count <= quarantine_count + 1'b1;
                                end else begin
                                    /* FIFO full (depth=8): evict oldest head entry, release its bitmap bit & mark HAT slot MEM_FREED */
                                    for (i = 0; i < `HAT_ENTRIES; i = i + 1) begin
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

                                hat_free_done <= 1'b1;
                                valid_o <= 1'b1;
                                state <= IDLE;


                                mem_alloc_status_reg[7:0] <= mem_alloc_status_reg[7:0] - 1'b1;
                            end
                        end else if (search_index == (`HAT_ENTRIES - 1)) begin

                            state <= ERROR;
                            error_type_o <= `ERR_ADDR_NOT_FOUND;
                            error_o <= 1'b1;
                            hat_free_done <= 1'b1;
                        end else begin
                            search_index <= search_index + 1'b1;
                        end
                    end
                end

                STACK_CHECK: begin
                    if (stack_ptr_i < stack_boundary_reg) begin
                        stack_overflow_o <= 1'b1;
                        error_o <= 1'b1;
                        error_type_o <= `ERR_STACK_OVERFLOW;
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

                        if (ptr_magic_table[search_index] == `PTR_FREED_MAGIC) begin
                            is_use_after_free <= 1'b1;
                            error_o <= 1'b1;
                            error_type_o <= `ERR_USE_AFTER_FREE;
                        end

                        else if (hat_table[search_index][9:8] == `MEM_FREED ||
                                 hat_table[search_index][9:8] == `MEM_QUARANTINE) begin
                            is_use_after_free <= 1'b1;
                            error_o <= 1'b1;
                            error_type_o <= `ERR_USE_AFTER_FREE;
                        end

                        else if (hat_table[search_index][9:8] == `MEM_ALLOC &&
                                 ptr_magic_table[search_index] == `PTR_MAGIC) begin
                            /* REV5 (Paper Eq. 9): check C_alloc > C_free and gen_snapshot == gen_HAT */
                            if (gen_check_en_i && (ptr_gen_i != ptr_alloc_count[search_index] ||
                                !(ptr_alloc_count[search_index] > ptr_free_count[search_index]))) begin
                                error_o <= 1'b1;
                                error_type_o <= `ERR_GEN_MISMATCH;
                            end else begin
                                valid_o <= 1'b1;
                            end
                        end
                        state <= IDLE;
                    end else if (search_index == (`HAT_ENTRIES - 1)) begin

                        error_o <= 1'b1;
                        error_type_o <= `ERR_INVALID_PTR;
                        state <= IDLE;
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end

                ERROR: begin
                    error_o <= 1'b1;
                    state <= IDLE;
                end

                default: begin
                    state <= IDLE;
                end
            endcase


            mem_alloc_status_reg[31:16] <= memory_pool_bitmap[15:0];
            mem_alloc_status_reg[15:8] <= {4'h0, quarantine_count};
        end
    end


    function integer find_free_pool_block;
        integer i;
        begin
            find_free_pool_block = -1;
            for (i = 0; i < 32; i = i + 1) begin
                if (memory_pool_bitmap[i] == 1'b0) begin
                    find_free_pool_block = i;
                    i = 32;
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
