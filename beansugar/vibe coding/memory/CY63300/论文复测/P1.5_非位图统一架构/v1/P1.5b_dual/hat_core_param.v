`include "defines.v"
// Fixed size double free-list allocator, one slot and one block per object.
module hat_core_param #(
    parameter integer HAT_ENTRIES       = 256,
    parameter integer POOL_BLOCK_SIZE   = 256,
    parameter integer POOL_SHIFT        = 8,      /* 8 for 256B, 6 for 64B */
    parameter integer ALLOC_MODE        = 0,      /* 0=V1, 1=V2, 2=V3, 3=V4, 4=V5 */
    parameter integer PARALLEL_WIDTH    = 16,     /* for V2 (2,4,8,16,32,64) */
    parameter integer GROUP_SIZE        = 16,     /* for V4 (4,8,16,32,64) */
    parameter integer PIPE_STAGE        = 0,      /* 0=comb, 1=pipelined for V3/V4 */
    parameter integer MATCH_MODE        = 0,      /* 0=serial, 1=V6 parallel, 2=V7 OID */
    parameter integer MATCH_WIDTH       = 16,     /* for V6/V7 fallback (4,8,16,32,64,N) */
    parameter integer ENABLE_COMB_QUERY = 1
)(
    input wire [31:0] ahead, output wire q_ok, input  wire                   clk,
    input  wire                   rst_n,
    /* Standard HAT operation handshake */
    input  wire                   enable_i,
    input  wire [2:0]             operation_i,
    input  wire [`ADDR_WIDTH-1:0] addr_i,
    input  wire [`SIZE_WIDTH-1:0] size_i,
    input  wire [`TAG_WIDTH-1:0]  tag_i,
    input  wire [`ADDR_WIDTH-1:0] stack_ptr_i,
    /* V7 Direct OID (MetaIndex) input (only used when MATCH_MODE==2) */
    input  wire                   oid_valid_i,
    input  wire [9:0]             oid_i,
    /* Standard HAT outputs */
    output reg  [`ADDR_WIDTH-1:0] alloc_addr_o,
    output reg                    valid_o,
    output reg                    error_o,
    output reg  [3:0]             error_type_o,
    output reg                    stack_overflow_o,
    /* Full-CPU & MetaCache metadata query outputs */
    output reg                    life,
    output reg  [15:0]            issued,
    output reg                    ptr_freed_o,
    output reg                    hat_q_found_o,
    output reg [3:0] qtag, output reg  [`ADDR_WIDTH-1:0] hat_q_base_o,
    output reg  [`SIZE_WIDTH-1:0] hat_q_size_o,
    output reg  [`GEN_WIDTH-1:0]  ptr_gen_o,
    input  wire [`ADDR_WIDTH-1:0] ptr_query_addr_i,
    input  wire                   ptr_query_en_i,
    input  wire                   ptr_query_oid_en_i,
    input  wire [9:0]             ptr_query_oid_i,
    /* Observability & verification telemetry outputs */
    output reg  [9:0]             last_slot_o,
    output reg  [15:0]            search_groups_o,
    output reg  [10:0]            live_count_o,
    output wire [3:0] quarantine_count_o
);
    /* Constant clog2 helper (Quartus II 13.1 + Icarus Verilog 12 safe) */
    function integer c_clog2;
        input integer val;
        integer v;
        begin
            v = val - 1;
            c_clog2 = 0;
            while (v > 0) begin
                c_clog2 = c_clog2 + 1;
                v = v >> 1;
            end
            if (c_clog2 < 1) c_clog2 = 1;
        end
    endfunction
    localparam integer HAT_IDX_W   = c_clog2(HAT_ENTRIES);
    localparam integer LIVE_CNT_W  = HAT_IDX_W + 1;
    localparam integer NUM_PGROUPS = (HAT_ENTRIES + PARALLEL_WIDTH - 1) / PARALLEL_WIDTH;
    localparam integer NUM_HGROUPS = (HAT_ENTRIES + GROUP_SIZE - 1) / GROUP_SIZE;
    localparam integer NUM_MGROUPS = (HAT_ENTRIES + MATCH_WIDTH - 1) / MATCH_WIDTH;
    localparam integer HGRP_IDX_W  = c_clog2(NUM_HGROUPS);
    localparam integer HOFF_W      = c_clog2(GROUP_SIZE);
    localparam integer V3_SUB_W    = 16;
    localparam integer V3_NUM_SUB  = (HAT_ENTRIES + V3_SUB_W - 1) / V3_SUB_W;
    /* HAT storage */
    reg [`ADDR_WIDTH-1:0] heap_base_reg;
    reg [`ADDR_WIDTH-1:0] stack_boundary_reg;
    reg [`HAT_ENTRY_WIDTH-1:0] hat_table       [0:HAT_ENTRIES-1];
    reg [7:0]                  ptr_magic_table [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_alloc_count [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_free_count  [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       global_alloc_counter;
    /* Quarantine FIFO (depth=8) storing BOTH addr AND exact HAT slot index (O(1) eviction!) */
    reg [`ADDR_WIDTH-1:0] quarantine_queue [0:`QUARANTINE_DEPTH-1];
    reg [HAT_IDX_W-1:0]   quarantine_slot  [0:`QUARANTINE_DEPTH-1];
    reg [2:0]             quarantine_head;
    reg [2:0]             quarantine_tail;
    reg [3:0]             quarantine_count;
    /* Recent-free cache (depth=4) */
    reg [`ADDR_WIDTH-1:0] last_freed_addrs [0:`DF_CACHE_DEPTH-1];
    reg [1:0]             last_freed_ptr;
    /* FSM & search registers */
    localparam [3:0]
        ST_IDLE       = 4'd0,
        ST_SEARCH     = 4'd1,
        ST_SEARCH_P2  = 4'd2,
        ST_ALLOCATE   = 4'd3,
        ST_FREE       = 4'd4,
        ST_STACK_CHK  = 4'd5,
        ST_ERROR      = 4'd6,
        ST_VALIDATE   = 4'd7,
        ST_INIT       = 4'd8;
    reg [3:0]            state;
    reg [HAT_IDX_W-1:0]  search_index;
    reg [HAT_IDX_W-1:0]  free_index;
    reg [9:0]            group_cursor;
    reg [LIVE_CNT_W-1:0] live_count;
    reg                  saw_df_in_scan;
    /* Latched request inputs (safe against single-cycle enable_i pulse) */
    reg [`ADDR_WIDTH-1:0] req_addr;
    reg [`SIZE_WIDTH-1:0] req_size;
    reg [`TAG_WIDTH-1:0]  req_tag;
    reg                   req_oid_valid;
    reg [HAT_IDX_W-1:0]   req_oid;
    assign quarantine_count_o = quarantine_count;
    /* ========================================================================
     * Helper functions: checksum & double-free check
     * ======================================================================== */
    function check_double_free;
        input [`ADDR_WIDTH-1:0] a;
        integer k;
        begin
            check_double_free = 1'b0;
            if (a != 32'h0) begin
                for (k = 0; k < `DF_CACHE_DEPTH; k = k + 1)
                    if (last_freed_addrs[k] == a) check_double_free = 1'b1;
                for (k = 0; k < `QUARANTINE_DEPTH; k = k + 1)
                    if (quarantine_queue[k] == a) check_double_free = 1'b1;
            end
        end
    endfunction
    function [3:0] calc_checksum;
        input [`ADDR_WIDTH-1:0] a;
        input [`SIZE_WIDTH-1:0] sz;
        input [`TAG_WIDTH-1:0]  tg;
        input [`GEN_WIDTH-1:0]  cnt;
        begin
            calc_checksum = (a[3:0] ^ a[11:8]) ^ (sz[3:0] ^ sz[11:8]) ^ tg ^ cnt[3:0];
        end
    endfunction
    function verify_checksum_idx;
        input [HAT_IDX_W-1:0] idx;
        begin
            verify_checksum_idx = (calc_checksum(
                hat_table[idx][57:26], hat_table[idx][25:10],
                hat_table[idx][7:4], ptr_alloc_count[idx]
            ) == hat_table[idx][3:0]);
        end
    endfunction
    /* --- V6/V7 Parallel Address Matcher (MATCH_WIDTH lanes per cycle) --- */
    reg                 pm_free_alloc_hit;
    reg [HAT_IDX_W-1:0] pm_free_alloc_idx;
    reg                 pm_free_nonalloc_hit;
    reg                 pm_val_hit;
    reg [HAT_IDX_W-1:0] pm_val_idx;
    integer             pm_j, pm_c;
    always @(*) begin
        pm_free_alloc_hit    = 1'b0;
        pm_free_alloc_idx    = {HAT_IDX_W{1'b0}};
        pm_free_nonalloc_hit = 1'b0;
        pm_val_hit           = 1'b0;
        pm_val_idx           = {HAT_IDX_W{1'b0}};
        for (pm_j = 0; pm_j < MATCH_WIDTH; pm_j = pm_j + 1) begin
            pm_c = group_cursor * MATCH_WIDTH + pm_j;
            if (pm_c < HAT_ENTRIES) begin
                if (!pm_free_alloc_hit &&
                    hat_table[pm_c][57:26] == req_addr &&
                    hat_table[pm_c][9:8] == `MEM_ALLOC) begin
                    pm_free_alloc_hit = 1'b1;
                    pm_free_alloc_idx = pm_c[HAT_IDX_W-1:0];
                end else if (hat_table[pm_c][57:26] == req_addr &&
                             hat_table[pm_c][9:8] != `MEM_FREE &&
                             hat_table[pm_c][9:8] != `MEM_ALLOC) begin
                    pm_free_nonalloc_hit = 1'b1;
                end
                if (!pm_val_hit &&
                    hat_table[pm_c][25:10] != 16'h0 &&
                    hat_table[pm_c][57:26] <= req_addr &&
                    req_addr < (hat_table[pm_c][57:26] + {16'h0, hat_table[pm_c][25:10]})) begin
                    pm_val_hit = 1'b1;
                    pm_val_idx = pm_c[HAT_IDX_W-1:0];
                end
            end
        end
    end
    /* ========================================================================
     * Metadata Query Port (Direct OID when ptr_query_oid_en_i=1, else optional CAM)
     * ======================================================================== */
    // Equivalent priority: highest matching slot, OR freed over all matching slots.
    wire [HAT_ENTRIES-1:0] ranges, dead;
    genvar qj;
    generate for(qj=0;qj<HAT_ENTRIES;qj=qj+1) begin : range_decode
      wire [31:0] lo = hat_table[qj][57:26];
      wire [15:0] len = hat_table[qj][25:10];
      if (HAT_ENTRIES==256 && POOL_SHIFT==6) begin
        // All populated addresses are 0x20000000 + (block << 6).
        // Max exclusive end offset is 16320 + 65535 < 2^17.
        wire [16:0] delta = ptr_query_addr_i[16:0] - {3'b0,lo[13:6],6'b0};
        assign ranges[qj] = ptr_query_addr_i[31:17]==15'h1000 &&
          lo[31:14]==18'h08000 && lo[5:0]==0 && delta < {1'b0,len};
      end else begin
        assign ranges[qj] = len!=0 && lo<=ptr_query_addr_i && ptr_query_addr_i<lo+{16'h0,len};
      end
      assign dead[qj] = hat_table[qj][9:8]==`MEM_FREED || hat_table[qj][9:8]==`MEM_QUARANTINE || ptr_magic_table[qj]==`PTR_FREED_MAGIC;
    end endgenerate
    wire direct_q = ptr_query_oid_en_i && (ptr_query_oid_i < HAT_ENTRIES);
    // Balanced binary tree: right (higher numbered) subtree wins.
    wire valid_tree[1:2*HAT_ENTRIES-1];
    wire [HAT_IDX_W-1:0] index_tree[1:2*HAT_ENTRIES-1];
    genvar node;
    generate for(node=1;node<2*HAT_ENTRIES;node=node+1) begin : priority_tree
      if(node>=HAT_ENTRIES) begin
        assign valid_tree[node]=ranges[node-HAT_ENTRIES];
        assign index_tree[node]=node-HAT_ENTRIES;
      end else begin
        assign valid_tree[node]=valid_tree[2*node] | valid_tree[2*node+1];
        assign index_tree[node]=valid_tree[2*node+1] ? index_tree[2*node+1] : index_tree[2*node];
      end
    end endgenerate
    wire [HAT_IDX_W-1:0] chosen_q=direct_q ? ptr_query_oid_i[HAT_IDX_W-1:0] : index_tree[1];
    wire [HAT_IDX_W-1:0] rslot=ptr_query_en_i ? chosen_q : ahead[POOL_SHIFT+:HAT_IDX_W];
 reg [HAT_IDX_W-1:0] slot_r;
 reg [`HAT_ENTRY_WIDTH-1:0] row_r;
 reg [15:0] gen_r,free_r;
 reg [7:0] magic_r;
 reg valid_r;
 always @(posedge clk) begin
   valid_r<=rst_n && state==ST_IDLE && !enable_i;
   slot_r<=rslot;row_r<=hat_table[rslot];gen_r<=ptr_alloc_count[rslot];free_r<=ptr_free_count[rslot];magic_r<=ptr_magic_table[rslot];
 end
 assign q_ok=valid_r && state==ST_IDLE && !enable_i && slot_r==chosen_q;
 always @(*) begin
   life=0;ptr_freed_o=0;ptr_gen_o=0;hat_q_found_o=0;qtag=0;hat_q_base_o=0;hat_q_size_o=0;
   if(ptr_query_en_i && q_ok && (direct_q || (ENABLE_COMB_QUERY!=0 && valid_tree[1])) &&
      ptr_query_addr_i>=row_r[57:26] && ptr_query_addr_i-row_r[57:26]<{16'b0,row_r[25:10]})begin
     hat_q_found_o=1;qtag=row_r[7:4];hat_q_base_o=row_r[57:26];hat_q_size_o=row_r[25:10];ptr_gen_o=gen_r;
     ptr_freed_o=row_r[9:8]==`MEM_FREED || row_r[9:8]==`MEM_QUARANTINE || magic_r==`PTR_FREED_MAGIC;
     life=row_r[9:8]==`MEM_ALLOC && magic_r==`PTR_MAGIC && gen_r>free_r;
   end
 end
 /* ========================================================================
     * Main Sequential FSM
     * ======================================================================== */
    integer k;
    reg [HAT_IDX_W-1:0]  ev_slot_tmp;
    reg [`ADDR_WIDTH-1:0] ev_addr_tmp;
    reg [HAT_IDX_W-1:0]  ev_blk_tmp;
    reg [HAT_IDX_W-1:0]  chosen_blk;
    reg                  chosen_blk_ok;
    reg [`ADDR_WIDTH-1:0] alloc_addr_tmp;
    reg [HAT_IDX_W-1:0]  hit_free_idx;
    reg                  hit_free_found;
    reg                  hit_free_df;
    reg [HAT_IDX_W-1:0]  hit_val_idx;
    reg                  hit_val_found;
integer recent;
// Synchronous array port. Reset controls the sequencer, INIT scrubs every entry.
wire direct_slot = (MATCH_MODE==2 && req_oid_valid);
wire [HAT_IDX_W-1:0] wr_slot = direct_slot ? req_oid : (MATCH_MODE==0 ? search_index : pm_free_alloc_idx);
wire wr_found = (direct_slot || MATCH_MODE==0) ?
    (hat_table[wr_slot][57:26]==req_addr && hat_table[wr_slot][9:8]==`MEM_ALLOC) : pm_free_alloc_hit;

wire [HAT_IDX_W-1:0] slot_head, block_head;
wire [LIVE_CNT_W-1:0] slots_left, blocks_left;
wire init_node = state==ST_INIT;
wire can_pop = slots_left!=0 && blocks_left!=0;
wire commit_alloc = state==ST_ALLOCATE && can_pop && free_index==slot_head &&
   (hat_table[slot_head][9:8]==`MEM_FREE || hat_table[slot_head][9:8]==`MEM_FREED);
wire recycle = state==ST_FREE && wr_found && ptr_magic_table[wr_slot]==`PTR_MAGIC &&
  verify_checksum_idx(wr_slot) && quarantine_count==`QUARANTINE_DEPTH;
wire [HAT_IDX_W-1:0] old_slot = quarantine_slot[quarantine_head];
wire [HAT_IDX_W-1:0] old_block = (quarantine_queue[quarantine_head]-heap_base_reg)>>POOL_SHIFT;
index_chain #(HAT_ENTRIES,HAT_IDX_W,LIVE_CNT_W) slots(
 .clk(clk),.rst_n(rst_n),.init(init_node),.idx(search_index),.pop(commit_alloc),
 .push(recycle),.returned(old_slot),.head(slot_head),.count(slots_left));
index_chain #(HAT_ENTRIES,HAT_IDX_W,LIVE_CNT_W) blocks(
 .clk(clk),.rst_n(rst_n),.init(init_node),.idx(search_index),.pop(commit_alloc),
 .push(recycle),.returned(old_block),.head(block_head),.count(blocks_left));
wire [HAT_IDX_W-1:0] wr_blk=block_head;
wire [31:0] wr_addr = heap_base_reg + ({{(32-HAT_IDX_W){1'b0}},wr_blk} << POOL_SHIFT);
always @(posedge clk) if (rst_n) begin
 if (state==ST_INIT) begin
                    hat_table[search_index]       <= {`HAT_ENTRY_WIDTH{1'b0}};
                    ptr_magic_table[search_index] <= 8'h00;
                    ptr_alloc_count[search_index] <= 16'h0000;
 if(search_index<8) begin
 quarantine_queue[search_index[2:0]] <= 0;
 quarantine_slot[search_index[2:0]] <= 0;
 end
 if(search_index<4) last_freed_addrs[search_index[1:0]]<=0;
                    ptr_free_count[search_index]  <= 16'h0000;
 end else if (commit_alloc) begin
                        hat_table[free_index]          <= {
                            wr_addr,
                            req_size,
                            `MEM_ALLOC,
                            req_tag,
                            calc_checksum(wr_addr, req_size, req_tag, ptr_alloc_count[free_index] + 16'd1)
                        };
                        ptr_magic_table[free_index] <= `PTR_MAGIC;
                        ptr_alloc_count[free_index] <= ptr_alloc_count[free_index] + 16'd1;
                        ptr_free_count[free_index]  <= 16'h0000;
 for (recent=0; recent<4; recent=recent+1)
   if(last_freed_addrs[recent]==wr_addr) last_freed_addrs[recent]<=0;
 end else if(state==ST_FREE && wr_found && ptr_magic_table[wr_slot]==`PTR_MAGIC && verify_checksum_idx(wr_slot)) begin
                            hat_table[wr_slot][9:8]  <= `MEM_QUARANTINE;
                            ptr_magic_table[wr_slot] <= `PTR_FREED_MAGIC;
                            ptr_free_count[wr_slot]  <= ptr_free_count[wr_slot] + 16'd1;
 quarantine_queue[quarantine_tail]<=hat_table[wr_slot][57:26];
 quarantine_slot[quarantine_tail]<=wr_slot;
 last_freed_addrs[last_freed_ptr]<=hat_table[wr_slot][57:26];
 if(quarantine_count>=`QUARANTINE_DEPTH) hat_table[quarantine_slot[quarantine_head]][9:8] <= `MEM_FREED;
 end
end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state                <= ST_INIT;
            valid_o              <= 1'b0;
            error_o              <= 1'b0;
            error_type_o         <= `ERR_NONE;
            stack_overflow_o     <= 1'b0;
            alloc_addr_o         <= 32'h0;
            issued               <= 16'h0;
            last_slot_o          <= 10'd0;
            search_groups_o      <= 16'd0;
            live_count           <= {LIVE_CNT_W{1'b0}};
            live_count_o         <= 11'd0;
            search_index         <= {HAT_IDX_W{1'b0}};
            free_index           <= {HAT_IDX_W{1'b0}};
            group_cursor         <= 10'd0;
            heap_base_reg        <= 32'h20000000;
            stack_boundary_reg   <= 32'h20008000;
            global_alloc_counter <= 16'h0;
            quarantine_head      <= 3'd0;
            quarantine_tail      <= 3'd0;
            quarantine_count     <= 4'd0;
            last_freed_ptr       <= 2'd0;
            req_addr             <= 32'h0;
            req_size             <= 16'h0;
            req_tag              <= 4'h0;
            req_oid_valid        <= 1'b0;
            req_oid              <= {HAT_IDX_W{1'b0}};
            saw_df_in_scan       <= 1'b0;
        end else begin
            live_count_o    <= {{(11-LIVE_CNT_W){1'b0}}, live_count};
            case (state)
                ST_INIT: begin
                    if (search_index == (HAT_ENTRIES - 1)) begin
                        state           <= ST_IDLE;
                        search_index    <= {HAT_IDX_W{1'b0}};
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end
                ST_IDLE: begin
                    valid_o          <= 1'b0;
                    error_o          <= 1'b0;
                    stack_overflow_o <= 1'b0;
                    if (enable_i) begin
                        req_addr      <= addr_i;
                        req_size      <= size_i;
                        req_tag       <= tag_i;
                        req_oid_valid <= oid_valid_i;
                        req_oid       <= oid_i[HAT_IDX_W-1:0];
                        search_groups_o <= 16'd0;
                        group_cursor    <= 10'd0;
                        search_index    <= {HAT_IDX_W{1'b0}};
                        saw_df_in_scan  <= 1'b0;
                        case (operation_i)
                            `OP_HALLOC: begin
 if(size_i==0 || size_i>POOL_BLOCK_SIZE) begin
 state<=ST_ERROR; error_type_o<=`ERR_INVALID_OP; error_o<=1;
 end else if(!can_pop) begin
 state<=ST_ERROR; error_type_o<=`ERR_HAT_FULL; error_o<=1;
 end else begin
 search_groups_o<=0; free_index<=slot_head; state<=ST_ALLOCATE;
 end
                            end
                            `OP_HFREE: begin
                                if (check_double_free(addr_i)) begin
                                    state        <= ST_ERROR;
                                    error_type_o <= `ERR_DOUBLE_FREE;
                                    error_o      <= 1'b1;
                                end else begin
                                    state <= ST_FREE;
                                end
                            end
                            `OP_VALIDATE_PTR: begin
                                state <= ST_VALIDATE;
                            end
                            `OP_STACK_CHECK: begin
                                state <= ST_STACK_CHK;
                            end
                            default: begin
                                state        <= ST_ERROR;
                                error_type_o <= `ERR_INVALID_OP;
                                error_o      <= 1'b1;
                            end
                        endcase
                    end
                end
                ST_ALLOCATE: begin
 chosen_blk=block_head; if(commit_alloc) begin
                        alloc_addr_tmp = heap_base_reg + ({{(32-HAT_IDX_W){1'b0}}, chosen_blk} << POOL_SHIFT);
                        alloc_addr_o                   <= alloc_addr_tmp;
                        last_slot_o                    <= {{(10-HAT_IDX_W){1'b0}}, free_index};
                        global_alloc_counter           <= global_alloc_counter + 16'd1;
                        issued                      <= ptr_alloc_count[free_index] + 16'd1;
                        /* REV3: Clear stale recent-free cache entries matching newly allocated address */
                        live_count <= live_count + 1'b1;
                        valid_o    <= 1'b1;
                        state      <= ST_IDLE;
                    end else begin
                        state        <= ST_ERROR;
                        error_type_o <= `ERR_POOL_EXHAUSTED;
                        error_o      <= 1'b1;
                    end
                end
                ST_FREE: begin
                    search_groups_o <= search_groups_o + 16'd1;
                    hit_free_found  = 1'b0;
                    hit_free_idx    = {HAT_IDX_W{1'b0}};
                    hit_free_df     = 1'b0;
                    if (MATCH_MODE == 2 && req_oid_valid) begin
                        /* V7 Direct OID Indexing */
                        if (hat_table[req_oid][57:26] == req_addr && hat_table[req_oid][9:8] == `MEM_ALLOC) begin
                            hit_free_found = 1'b1;
                            hit_free_idx   = req_oid;
                        end else if (hat_table[req_oid][57:26] == req_addr &&
                                     hat_table[req_oid][9:8] != `MEM_FREE) begin
                            hit_free_df = 1'b1;
                        end
                    end else if (MATCH_MODE == 0) begin
                        /* Serial 1 slot/cyc */
                        if (hat_table[search_index][57:26] == req_addr && hat_table[search_index][9:8] == `MEM_ALLOC) begin
                            hit_free_found = 1'b1;
                            hit_free_idx   = search_index;
                        end else if (hat_table[search_index][57:26] == req_addr &&
                                     hat_table[search_index][9:8] != `MEM_FREE) begin
                            saw_df_in_scan <= 1'b1;
                            if (search_index == (HAT_ENTRIES - 1)) hit_free_df = 1'b1;
                        end else if (saw_df_in_scan && search_index == (HAT_ENTRIES - 1)) begin
                            hit_free_df = 1'b1;
                        end
                    end else begin
                        /* V6 Grouped Parallel Match (MATCH_WIDTH lanes/cyc) */
                        if (pm_free_alloc_hit) begin
                            hit_free_found = 1'b1;
                            hit_free_idx   = pm_free_alloc_idx;
                        end else if (pm_free_nonalloc_hit) begin
                            saw_df_in_scan <= 1'b1;
                            if (group_cursor == (NUM_MGROUPS - 1)) hit_free_df = 1'b1;
                        end else if (saw_df_in_scan && group_cursor == (NUM_MGROUPS - 1)) begin
                            hit_free_df = 1'b1;
                        end
                    end
                    if (hit_free_found) begin
                        if (ptr_magic_table[hit_free_idx] != `PTR_MAGIC) begin
                            state        <= ST_ERROR;
                            error_type_o <= `ERR_MAGIC_MISMATCH;
                            error_o      <= 1'b1;
                        end else if (!verify_checksum_idx(hit_free_idx)) begin
                            state        <= ST_ERROR;
                            error_type_o <= `ERR_CHECKSUM;
                            error_o      <= 1'b1;
                        end else begin
                            last_slot_o                   <= {{(10-HAT_IDX_W){1'b0}}, hit_free_idx};
                            if (quarantine_count < `QUARANTINE_DEPTH) begin
                                quarantine_tail  <= quarantine_tail + 3'd1;
                                quarantine_count <= quarantine_count + 4'd1;
                            end else begin
                                /* O(1) FIFO eviction using stored quarantine_slot[head]! */
                                quarantine_tail <= quarantine_tail + 3'd1;
                                quarantine_head <= quarantine_head + 3'd1;
                            end
                            last_freed_ptr <= last_freed_ptr + 2'd1;
                            live_count     <= live_count - 1'b1;
                            valid_o        <= 1'b1;
                            state          <= ST_IDLE;
                        end
                    end else if (hit_free_df) begin
                        state        <= ST_ERROR;
                        error_type_o <= `ERR_DOUBLE_FREE;
                        error_o      <= 1'b1;
                    end else if ((MATCH_MODE == 2 && req_oid_valid) ||
                                 (MATCH_MODE == 0 && search_index == (HAT_ENTRIES - 1)) ||
                                 (MATCH_MODE != 0 && group_cursor == (NUM_MGROUPS - 1))) begin
                        state        <= ST_ERROR;
                        error_type_o <= `ERR_ADDR_NOT_FOUND;
                        error_o      <= 1'b1;
                    end else begin
                        if (MATCH_MODE == 0) search_index <= search_index + 1'b1;
                        else                 group_cursor <= group_cursor + 10'd1;
                    end
                end
                ST_VALIDATE: begin
                    search_groups_o <= search_groups_o + 16'd1;
                    hit_val_found   = 1'b0;
                    hit_val_idx     = {HAT_IDX_W{1'b0}};
                    if (MATCH_MODE == 2 && req_oid_valid) begin
                        if (hat_table[req_oid][25:10] != 16'h0 &&
                            hat_table[req_oid][57:26] <= req_addr &&
                            req_addr < (hat_table[req_oid][57:26] + {16'h0, hat_table[req_oid][25:10]})) begin
                            hit_val_found = 1'b1;
                            hit_val_idx   = req_oid;
                        end
                    end else if (MATCH_MODE == 0) begin
                        if (hat_table[search_index][25:10] != 16'h0 &&
                            hat_table[search_index][57:26] <= req_addr &&
                            req_addr < (hat_table[search_index][57:26] + {16'h0, hat_table[search_index][25:10]})) begin
                            hit_val_found = 1'b1;
                            hit_val_idx   = search_index;
                        end
                    end else begin
                        if (pm_val_hit) begin
                            hit_val_found = 1'b1;
                            hit_val_idx   = pm_val_idx;
                        end
                    end
                    if (hit_val_found) begin
                        last_slot_o <= {{(10-HAT_IDX_W){1'b0}}, hit_val_idx};
                        if (ptr_magic_table[hit_val_idx] == `PTR_FREED_MAGIC ||
                            hat_table[hit_val_idx][9:8] == `MEM_FREED ||
                            hat_table[hit_val_idx][9:8] == `MEM_QUARANTINE) begin
                            error_o      <= 1'b1;
                            error_type_o <= `ERR_USE_AFTER_FREE;
                        end else if (hat_table[hit_val_idx][9:8] == `MEM_ALLOC &&
                                     ptr_magic_table[hit_val_idx] == `PTR_MAGIC) begin
                            valid_o <= 1'b1;
                        end else begin
                            error_o      <= 1'b1;
                            error_type_o <= `ERR_INVALID_PTR;
                        end
                        state <= ST_IDLE;
                    end else if ((MATCH_MODE == 2 && req_oid_valid) ||
                                 (MATCH_MODE == 0 && search_index == (HAT_ENTRIES - 1)) ||
                                 (MATCH_MODE != 0 && group_cursor == (NUM_MGROUPS - 1))) begin
                        error_o      <= 1'b1;
                        error_type_o <= `ERR_INVALID_PTR;
                        state        <= ST_IDLE;
                    end else begin
                        if (MATCH_MODE == 0) search_index <= search_index + 1'b1;
                        else                 group_cursor <= group_cursor + 10'd1;
                    end
                end
                ST_STACK_CHK: begin
                    if (stack_ptr_i < stack_boundary_reg) begin
                        stack_overflow_o <= 1'b1;
                        error_o          <= 1'b1;
                        error_type_o     <= `ERR_STACK_OVERFLOW;
                    end else begin
                        valid_o <= 1'b1;
                    end
                    state <= ST_IDLE;
                end
                ST_ERROR: begin
                    error_o <= 1'b1;
                    state   <= ST_IDLE;
                end
                default: state <= ST_IDLE;
            endcase
        end
    end
endmodule

module index_chain #(parameter N=64, W=6, CW=7)(
 input wire clk,rst_n,init,pop,push,
 input wire [W-1:0] idx,returned,
 output reg [W-1:0] head,
 output reg [CW-1:0] count
);
 // Recycled prefix in FIFO order, followed by never-used nodes.
 // Only the first count links are accessible. Pop and push are exclusive.
 reg [W-1:0] link [0:N-1];
 reg [W-1:0] tail;
 reg [CW-1:0] recycled;
 always @(posedge clk) begin
   if(!rst_n) begin head<=0; count<=0; recycled<=0; tail<=0; end
   else if(init) begin
     link[idx]<=idx+1'b1;
     if(idx==N-1) count<=N;
   end else if(pop) begin
     head<=link[head]; count<=count-1'b1;
     if(recycled!=0) recycled<=recycled-1'b1;
   end else if(push) begin
     if(recycled==0) begin link[returned]<=head; head<=returned; end
     else begin link[returned]<=link[tail]; link[tail]<=returned; end
     tail<=returned; count<=count+1'b1; recycled<=recycled+1'b1;
   end
 end
endmodule

