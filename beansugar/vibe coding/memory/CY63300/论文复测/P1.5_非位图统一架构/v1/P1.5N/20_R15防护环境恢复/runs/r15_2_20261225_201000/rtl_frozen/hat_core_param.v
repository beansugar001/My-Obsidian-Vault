`include "defines.v"
// ============================================================================
// P1.5j Unified Non-Bitmap HAT Core (ZERO bitmaps!)
// Supports:
//   ALLOC_ARCH = 0 : B16_REF (address-first on reuse, index_chain)
//   ALLOC_ARCH = 1 : J03_SLOT_FIRST (slot-first grouped search, index_chain, per-block gen)
//   ALLOC_ARCH = 2 : J04_PARALLEL (parallel IDLE g0 check + SEARCH-commit merge, atomic rollback)
//   ALLOC_ARCH = 3 : J05_SPLIT_REUSE (explicit fresh_ptr + non-bitmap reuse_ring, SPLIT_POLICY 0/1/2)
//   FREE_TX_MODE = 0 : Single-cycle ST_FREE (MATCH_MODE 0/1/2, MATCH_WIDTH 16/32)
//   FREE_TX_MODE = 1 : J06 FREE_FULL_TRANSACTION (LOCATE -> VERIFY -> COMMIT -> [EVICT])
// ============================================================================
module hat_core_param #(
    parameter integer HAT_ENTRIES       = 256,
    parameter integer POOL_BLOCK_SIZE   = 64,
    parameter integer POOL_SHIFT        = 6,
    parameter integer ALLOC_MODE        = 5,
    parameter integer PARALLEL_WIDTH    = 16,
    parameter integer GROUP_SIZE        = 16,
    parameter integer PIPE_STAGE        = 0,
    parameter integer MATCH_MODE        = 1,      /* 0=serial, 1=grouped parallel, 2=OID direct */
    parameter integer MATCH_WIDTH       = 32,     /* 16 or 32 */
    parameter integer ENABLE_COMB_QUERY = 1,
    parameter integer ALLOC_ARCH        = 0,      /* 0=B16_REF, 1=J03, 2=J04, 3=J05 */
    parameter integer SPLIT_POLICY      = 2,      /* J05: 0=reuse_first, 1=fresh_first, 2=auto_queue */
    parameter integer FREE_TX_MODE      = 0       /* 0=single-stage ST_FREE, 1=full staged transaction */
)(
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
    output reg  [`ADDR_WIDTH-1:0] alloc_addr_o,
    output reg                    valid_o,
    output reg                    error_o,
    output reg  [3:0]             error_type_o,
    output reg                    stack_overflow_o,
    output reg                    life,
    output reg  [15:0]            issued,
    output reg                    ptr_freed_o,
    output reg                    hat_q_found_o,
    output reg  [3:0]             qtag,
    output reg  [`ADDR_WIDTH-1:0] hat_q_base_o,
    output reg  [`SIZE_WIDTH-1:0] hat_q_size_o,
    output reg  [`GEN_WIDTH-1:0]  ptr_gen_o,
    input  wire [`ADDR_WIDTH-1:0] ptr_query_addr_i,
    input  wire                   ptr_query_en_i,
    input  wire                   ptr_query_oid_en_i,
    input  wire [9:0]             ptr_query_oid_i,
    output reg  [9:0]             last_slot_o,
    output reg  [15:0]            search_groups_o,
    output reg  [10:0]            live_count_o,
    output wire [3:0]             quarantine_count_o
);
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
    localparam integer NUM_MGROUPS = (HAT_ENTRIES + MATCH_WIDTH - 1) / MATCH_WIDTH;

    /* HAT storage (strictly non-bitmap!) */
    reg [`ADDR_WIDTH-1:0]      heap_base_reg;
    reg [`ADDR_WIDTH-1:0]      stack_boundary_reg;
    reg [`HAT_ENTRY_WIDTH-1:0] hat_table       [0:HAT_ENTRIES-1];
    reg [7:0]                  ptr_magic_table [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_alloc_count [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       ptr_free_count  [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       block_gen       [0:HAT_ENTRIES-1];
    reg [`GEN_WIDTH-1:0]       global_alloc_counter;

    /* Quarantine FIFO (depth=8) storing BOTH addr AND exact HAT slot index */
    reg [`ADDR_WIDTH-1:0] quarantine_queue [0:`QUARANTINE_DEPTH-1];
    reg [HAT_IDX_W-1:0]   quarantine_slot  [0:`QUARANTINE_DEPTH-1];
    reg [2:0]             quarantine_head;
    reg [2:0]             quarantine_tail;
    reg [3:0]             quarantine_count;

    /* Recent-free cache (depth=4) */
    reg [`ADDR_WIDTH-1:0] last_freed_addrs [0:`DF_CACHE_DEPTH-1];
    reg [1:0]             last_freed_ptr;

    /* J05 Split-Reuse Non-Bitmap Queues & Telemetry */
    reg [HAT_IDX_W-1:0]   fresh_ptr;
    reg [LIVE_CNT_W-1:0]  fresh_left;
    reg [HAT_IDX_W-1:0]   rq_blk  [0:HAT_ENTRIES-1];
    reg [HAT_IDX_W-1:0]   rq_slot [0:HAT_ENTRIES-1];
    reg [HAT_IDX_W-1:0]   rq_head;
    reg [HAT_IDX_W-1:0]   rq_tail;
    reg [LIVE_CNT_W-1:0]  rq_count;
    reg [31:0]            fresh_path_cnt;
    reg [31:0]            reuse_path_cnt;
    reg                   active_use_reuse;

    /* FSM states */
    localparam [3:0]
        ST_IDLE        = 4'd0,
        ST_SEARCH      = 4'd1,
        ST_FREE_VERIFY = 4'd2,
        ST_ALLOCATE    = 4'd3,
        ST_FREE        = 4'd4,
        ST_STACK_CHK   = 4'd5,
        ST_ERROR       = 4'd6,
        ST_VALIDATE    = 4'd7,
        ST_INIT        = 4'd8,
        ST_FREE_COMMIT = 4'd9,
        ST_FREE_EVICT  = 4'd10;

    reg [3:0]            state;
    reg [HAT_IDX_W-1:0]  search_index;
    reg [HAT_IDX_W-1:0]  free_index;
    reg [HAT_IDX_W-1:0]  free_hit_slot_r;
    reg [HAT_IDX_W-1:0]  evict_slot_r;
    reg [HAT_IDX_W-1:0]  evict_block_r;
    reg [9:0]            group_cursor;
    reg [LIVE_CNT_W-1:0] live_count;
    reg                  saw_df_in_scan;

    /* Latched request inputs */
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

    /* ========================================================================
     * Parallel Address Matcher for Free/Validate (MATCH_WIDTH lanes per cycle)
     * ======================================================================== */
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
     * Metadata Query Port (Direct OID or Balanced Priority Tree)
     * ======================================================================== */
    wire [HAT_ENTRIES-1:0] ranges, dead;
    genvar qj;
    generate for (qj = 0; qj < HAT_ENTRIES; qj = qj + 1) begin : range_decode
        wire [31:0] lo  = hat_table[qj][57:26];
        wire [15:0] len = hat_table[qj][25:10];
        if (HAT_ENTRIES == 256 && POOL_SHIFT == 6) begin
            wire [16:0] delta = ptr_query_addr_i[16:0] - {3'b0, lo[13:6], 6'b0};
            assign ranges[qj] = (len != 16'h0) && (ptr_query_addr_i[31:17] == 15'h1000) &&
                                (lo[31:14] == 18'h08000) && (lo[5:0] == 0) && (delta < {1'b0, len});
        end else begin
            assign ranges[qj] = (len != 16'h0) && (lo <= ptr_query_addr_i) &&
                                (ptr_query_addr_i < lo + {16'h0, len});
        end
        assign dead[qj] = (hat_table[qj][9:8] == `MEM_FREED) ||
                          (hat_table[qj][9:8] == `MEM_QUARANTINE) ||
                          (ptr_magic_table[qj] == `PTR_FREED_MAGIC);
    end endgenerate

    wire direct_q = ptr_query_oid_en_i && (ptr_query_oid_i < HAT_ENTRIES);
    wire                 valid_tree [1:2*HAT_ENTRIES-1];
    wire [HAT_IDX_W-1:0] index_tree [1:2*HAT_ENTRIES-1];
    genvar node;
    generate for (node = 1; node < 2*HAT_ENTRIES; node = node + 1) begin : priority_tree
        if (node >= HAT_ENTRIES) begin
            assign valid_tree[node] = ranges[node - HAT_ENTRIES];
            assign index_tree[node] = node - HAT_ENTRIES;
        end else begin
            assign valid_tree[node] = valid_tree[2*node] | valid_tree[2*node+1];
            assign index_tree[node] = valid_tree[2*node+1] ? index_tree[2*node+1] : index_tree[2*node];
        end
    end endgenerate

    wire [HAT_IDX_W-1:0] chosen_q = direct_q ? ptr_query_oid_i[HAT_IDX_W-1:0] : index_tree[1];
    wire [HAT_IDX_W-1:0] rslot    = ptr_query_en_i ? chosen_q : ahead[POOL_SHIFT+:HAT_IDX_W];
    reg  [HAT_IDX_W-1:0]       slot_r;
    reg  [`HAT_ENTRY_WIDTH-1:0] row_r;
    reg  [15:0]                gen_r, free_r;
    reg  [7:0]                 magic_r;
    reg                        valid_r;
    always @(posedge clk) begin
        valid_r <= rst_n && (state == ST_IDLE) && !enable_i;
        slot_r  <= rslot;
        row_r   <= hat_table[rslot];
        gen_r   <= ptr_alloc_count[rslot];
        free_r  <= ptr_free_count[rslot];
        magic_r <= ptr_magic_table[rslot];
    end
    assign q_ok = valid_r && (state == ST_IDLE) && !enable_i && (slot_r == chosen_q);

    always @(*) begin
        life          = 1'b0;
        ptr_freed_o   = 1'b0;
        ptr_gen_o     = 16'h0;
        hat_q_found_o = 1'b0;
        qtag          = 4'h0;
        hat_q_base_o  = 32'h0;
        hat_q_size_o  = 16'h0;
        if (ptr_query_en_i && q_ok && (direct_q || (ENABLE_COMB_QUERY != 0 && valid_tree[1])) &&
            (row_r[25:10] != 16'h0) &&
            (ptr_query_addr_i >= row_r[57:26]) &&
            ((ptr_query_addr_i - row_r[57:26]) < {16'b0, row_r[25:10]})) begin
            hat_q_found_o = 1'b1;
            qtag          = row_r[7:4];
            hat_q_base_o  = row_r[57:26];
            hat_q_size_o  = row_r[25:10];
            ptr_gen_o     = gen_r;
            ptr_freed_o   = (row_r[9:8] == `MEM_FREED) || (row_r[9:8] == `MEM_QUARANTINE) ||
                            (magic_r == `PTR_FREED_MAGIC);
            life          = (row_r[9:8] == `MEM_ALLOC) && (magic_r == `PTR_MAGIC) && (gen_r > free_r);
        end
    end

    /* ========================================================================
     * Non-Bitmap Block Pool Manager (index_chain for ARCH 0/1/2; split for ARCH 3)
     * ======================================================================== */
    wire [HAT_IDX_W-1:0]  chain_head;
    wire [LIVE_CNT_W-1:0] chain_left;
    wire                  chain_reuse_head;
    wire                  init_node = (state == ST_INIT);

    /* Free/Eviction signals */
    wire direct_slot = (MATCH_MODE == 2 && req_oid_valid);
    wire [HAT_IDX_W-1:0] wr_slot = direct_slot ? req_oid :
                                   (MATCH_MODE == 0 ? search_index : pm_free_alloc_idx);
    wire wr_found = (direct_slot || MATCH_MODE == 0) ?
        (hat_table[wr_slot][57:26] == req_addr && hat_table[wr_slot][9:8] == `MEM_ALLOC) :
        pm_free_alloc_hit;

    wire free_commit_single = (FREE_TX_MODE == 0) && (state == ST_FREE) && wr_found &&
                              (ptr_magic_table[wr_slot] == `PTR_MAGIC) && verify_checksum_idx(wr_slot);
    wire free_commit_staged = (FREE_TX_MODE == 1) && (state == ST_FREE_COMMIT);
    wire free_evict_single  = free_commit_single && (quarantine_count == `QUARANTINE_DEPTH);
    wire free_evict_staged  = (FREE_TX_MODE == 1) && (state == ST_FREE_EVICT);
    wire recycle            = free_evict_single || free_evict_staged;

    wire [HAT_IDX_W-1:0] old_slot  = free_evict_staged ? evict_slot_r  : quarantine_slot[quarantine_head];
    wire [HAT_IDX_W-1:0] old_block = free_evict_staged ? evict_block_r : ((quarantine_queue[quarantine_head] - heap_base_reg) >> POOL_SHIFT);

    /* J05 Split-Reuse Path Selection */
    wire j05_can_fresh = (fresh_left != 0);
    wire j05_can_reuse = (rq_count != 0);
    wire j05_pick_reuse_idle =
        (SPLIT_POLICY == 1) ? (!j05_can_fresh && j05_can_reuse) : j05_can_reuse;
    wire j05_can_pop = j05_can_fresh || j05_can_reuse;

    wire can_pop = (ALLOC_ARCH == 3) ? j05_can_pop : (chain_left != 0);
    wire [HAT_IDX_W-1:0] wr_blk = (ALLOC_ARCH == 3) ?
        (active_use_reuse ? rq_blk[rq_head] : fresh_ptr) : chain_head;
    wire [31:0] candidate_base = heap_base_reg + ({{(32-HAT_IDX_W){1'b0}}, wr_blk} << POOL_SHIFT);

    /* Eligibility function:
     *   ALLOC_ARCH == 0 (B16_REF): Address-first on reuse
     *   ALLOC_ARCH >= 1 (J03/J04/J05): Pure Slot-first (MEM_FREE or MEM_FREED) */
    function eligible;
        input        recycled;
        input [31:0] base_addr;
        input [57:0] row;
        begin
            if (ALLOC_ARCH == 0) begin
                eligible = (!recycled && row[9:8] == `MEM_FREE) ||
                           (recycled && row[9:8] == `MEM_FREED && row[57:26] == base_addr);
            end else begin
                eligible = (row[9:8] == `MEM_FREE) || (row[9:8] == `MEM_FREED);
            end
        end
    endfunction

    /* Grouped Parallel Slot Scanner (PARALLEL_WIDTH lanes, ZERO bitmaps!) */
    integer lane, pos;
    reg                  found;
    reg [HAT_IDX_W-1:0]  winner;
    always @(*) begin
        found  = 1'b0;
        winner = {HAT_IDX_W{1'b0}};
        for (lane = 0; lane < PARALLEL_WIDTH; lane = lane + 1) begin
            pos = group_cursor * PARALLEL_WIDTH + lane;
            if (!found && (pos < HAT_ENTRIES) && eligible(chain_reuse_head, candidate_base, hat_table[pos])) begin
                found  = 1'b1;
                winner = pos[HAT_IDX_W-1:0];
            end
        end
    end

    /* J04 Parallel Group-0 Scanner (evaluated concurrently in ST_IDLE!) */
    integer g0_lane;
    reg                  g0_found;
    reg [HAT_IDX_W-1:0]  g0_winner;
    always @(*) begin
        g0_found  = 1'b0;
        g0_winner = {HAT_IDX_W{1'b0}};
        for (g0_lane = 0; g0_lane < PARALLEL_WIDTH; g0_lane = g0_lane + 1) begin
            if (!g0_found && (g0_lane < HAT_ENTRIES) &&
                ((hat_table[g0_lane][9:8] == `MEM_FREE) || (hat_table[g0_lane][9:8] == `MEM_FREED))) begin
                g0_found  = 1'b1;
                g0_winner = g0_lane[HAT_IDX_W-1:0];
            end
        end
    end

    /* J05 Auto-Queue O(1) Reuse Slot Hint (valid if rq_slot[rq_head] is still MEM_FREED) */
    wire [HAT_IDX_W-1:0] j05_hint_slot = rq_slot[rq_head];
    wire j05_hint_ok = (ALLOC_ARCH == 3) && (SPLIT_POLICY == 2) && j05_pick_reuse_idle &&
                       ((hat_table[j05_hint_slot][9:8] == `MEM_FREED) || (hat_table[j05_hint_slot][9:8] == `MEM_FREE));

    /* Atomic Commit Signals */
    wire commit_alloc_std    = (state == ST_ALLOCATE) && can_pop &&
                               eligible(chain_reuse_head, candidate_base, hat_table[free_index]);
    wire commit_alloc_j04_g0 = (ALLOC_ARCH == 2) && (state == ST_IDLE) && enable_i &&
                               (operation_i == `OP_HALLOC) && (size_i != 0) && (size_i <= POOL_BLOCK_SIZE) &&
                               can_pop && g0_found;
    wire commit_alloc_j04_s  = (ALLOC_ARCH == 2) && (state == ST_SEARCH) && found && can_pop;
    wire commit_alloc        = commit_alloc_std || commit_alloc_j04_g0 || commit_alloc_j04_s;
    wire [HAT_IDX_W-1:0] commit_slot = commit_alloc_j04_g0 ? g0_winner :
                                       (commit_alloc_j04_s ? winner : free_index);
    wire [`SIZE_WIDTH-1:0] commit_size = commit_alloc_j04_g0 ? size_i : req_size;
    wire [`TAG_WIDTH-1:0]  commit_tag  = commit_alloc_j04_g0 ? tag_i  : req_tag;

    wire [31:0] wr_addr = heap_base_reg + ({{(32-HAT_IDX_W){1'b0}}, wr_blk} << POOL_SHIFT);
    wire [15:0] next_gen = (ALLOC_ARCH == 0) ? (ptr_alloc_count[commit_slot] + 16'd1)
                                             : (block_gen[wr_blk] + 16'd1);

    /* Non-bitmap singly-linked free block chain (used by ARCH 0/1/2) */
    index_chain #(HAT_ENTRIES, HAT_IDX_W, LIVE_CNT_W) blocks (
        .clk        (clk),
        .rst_n      (rst_n),
        .init       (init_node),
        .idx        (search_index),
        .pop        ((ALLOC_ARCH != 3) && commit_alloc),
        .push       ((ALLOC_ARCH != 3) && recycle),
        .returned   (old_block),
        .head       (chain_head),
        .count      (chain_left),
        .reuse_head (chain_reuse_head)
    );

    /* ========================================================================
     * Synchronous HAT Table & Queue Updates
     * ======================================================================== */
    integer recent;
    wire [HAT_IDX_W-1:0] active_free_slot = (FREE_TX_MODE == 1) ? free_hit_slot_r : wr_slot;

    always @(posedge clk) if (rst_n) begin
        if (state == ST_INIT) begin
            hat_table[search_index]       <= {`HAT_ENTRY_WIDTH{1'b0}};
            ptr_magic_table[search_index] <= 8'h00;
            ptr_alloc_count[search_index] <= 16'h0000;
            ptr_free_count[search_index]  <= 16'h0000;
            block_gen[search_index]       <= 16'h0000;
            if (search_index < 8) begin
                quarantine_queue[search_index[2:0]] <= 32'h0;
                quarantine_slot[search_index[2:0]]  <= {HAT_IDX_W{1'b0}};
            end
            if (search_index < 4) last_freed_addrs[search_index[1:0]] <= 32'h0;
        end else if (commit_alloc) begin
            hat_table[commit_slot] <= {
                wr_addr,
                commit_size,
                `MEM_ALLOC,
                commit_tag,
                calc_checksum(wr_addr, commit_size, commit_tag, next_gen)
            };
            ptr_magic_table[commit_slot] <= `PTR_MAGIC;
            ptr_alloc_count[commit_slot] <= next_gen;
            ptr_free_count[commit_slot]  <= 16'h0000;
            block_gen[wr_blk]            <= next_gen;
            for (recent = 0; recent < 4; recent = recent + 1)
                if (last_freed_addrs[recent] == wr_addr) last_freed_addrs[recent] <= 32'h0;
        end else if (free_commit_single || free_commit_staged) begin
            hat_table[active_free_slot][9:8]  <= `MEM_QUARANTINE;
            ptr_magic_table[active_free_slot] <= `PTR_FREED_MAGIC;
            ptr_free_count[active_free_slot]  <= ptr_free_count[active_free_slot] + 16'd1;
            quarantine_queue[quarantine_tail] <= hat_table[active_free_slot][57:26];
            quarantine_slot[quarantine_tail]  <= active_free_slot;
            last_freed_addrs[last_freed_ptr]  <= hat_table[active_free_slot][57:26];
            if (free_evict_single) begin
                hat_table[old_slot][9:8] <= `MEM_FREED;
                if (ALLOC_ARCH != 0) begin
                    hat_table[old_slot][57:26] <= 32'h0;
                    hat_table[old_slot][25:10] <= 16'h0;
                end
            end
        end else if (free_evict_staged) begin
            hat_table[old_slot][9:8] <= `MEM_FREED;
            if (ALLOC_ARCH != 0) begin
                hat_table[old_slot][57:26] <= 32'h0;
                hat_table[old_slot][25:10] <= 16'h0;
            end
        end
    end

    /* ========================================================================
     * Main Sequential Control FSM
     * ======================================================================== */
    reg [HAT_IDX_W-1:0] hit_free_idx;
    reg                 hit_free_found;
    reg                 hit_free_df;
    reg [HAT_IDX_W-1:0] hit_val_idx;
    reg                 hit_val_found;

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
            free_hit_slot_r      <= {HAT_IDX_W{1'b0}};
            evict_slot_r         <= {HAT_IDX_W{1'b0}};
            evict_block_r        <= {HAT_IDX_W{1'b0}};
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
            /* J05 split-reuse state */
            fresh_ptr            <= {HAT_IDX_W{1'b0}};
            fresh_left           <= HAT_ENTRIES[LIVE_CNT_W-1:0];
            rq_head              <= {HAT_IDX_W{1'b0}};
            rq_tail              <= {HAT_IDX_W{1'b0}};
            rq_count             <= {LIVE_CNT_W{1'b0}};
            fresh_path_cnt       <= 32'd0;
            reuse_path_cnt       <= 32'd0;
            active_use_reuse     <= 1'b0;
        end else begin
            live_count_o <= {{(11-LIVE_CNT_W){1'b0}}, live_count};

            /* J05 reuse_ring push on quarantine eviction */
            if ((ALLOC_ARCH == 3) && recycle) begin
                rq_blk[rq_tail]  <= old_block;
                rq_slot[rq_tail] <= old_slot;
                rq_tail          <= (rq_tail == (HAT_ENTRIES - 1)) ? {HAT_IDX_W{1'b0}} : (rq_tail + 1'b1);
                rq_count         <= rq_count + 1'b1;
            end

            case (state)
                ST_INIT: begin
                    if (search_index == (HAT_ENTRIES - 1)) begin
                        state        <= ST_IDLE;
                        search_index <= {HAT_IDX_W{1'b0}};
                    end else begin
                        search_index <= search_index + 1'b1;
                    end
                end

                ST_IDLE: begin
                    valid_o          <= 1'b0;
                    error_o          <= 1'b0;
                    stack_overflow_o <= 1'b0;
                    if (enable_i) begin
                        req_addr        <= addr_i;
                        req_size        <= size_i;
                        req_tag         <= tag_i;
                        req_oid_valid   <= oid_valid_i;
                        req_oid         <= oid_i[HAT_IDX_W-1:0];
                        search_groups_o <= 16'd0;
                        group_cursor    <= 10'd0;
                        search_index    <= {HAT_IDX_W{1'b0}};
                        saw_df_in_scan  <= 1'b0;
                        case (operation_i)
                            `OP_HALLOC: begin
                                if (size_i == 0 || size_i > POOL_BLOCK_SIZE) begin
                                    state        <= ST_ERROR;
                                    error_type_o <= `ERR_INVALID_OP;
                                    error_o      <= 1'b1;
                                end else if (!can_pop) begin
                                    state        <= ST_ERROR;
                                    error_type_o <= `ERR_HAT_FULL;
                                    error_o      <= 1'b1;
                                end else if (ALLOC_ARCH == 2) begin
                                    /* J04_PARALLEL: concurrent group-0 check in IDLE */
                                    search_groups_o <= 16'd1;
                                    if (g0_found) begin
                                        /* M3_HAT_G0_COMMIT: atomic commit directly in ST_IDLE (eliminates 1-cycle ST_ALLOCATE bubble) */
                                        alloc_addr_o         <= wr_addr;
                                        last_slot_o          <= {{(10-HAT_IDX_W){1'b0}}, g0_winner};
                                        global_alloc_counter <= global_alloc_counter + 16'd1;
                                        issued               <= next_gen;
                                        live_count           <= live_count + 1'b1;
                                        valid_o              <= 1'b1;
                                        state                <= ST_IDLE;
                                    end else if (NUM_PGROUPS > 1) begin
                                        group_cursor <= 10'd1;
                                        state        <= ST_SEARCH;
                                    end else begin
                                        state        <= ST_ERROR;
                                        error_o      <= 1'b1;
                                        error_type_o <= `ERR_ADDR_NOT_FOUND;
                                    end
                                end else if (ALLOC_ARCH == 3) begin
                                    /* J05_SPLIT_REUSE */
                                    active_use_reuse <= j05_pick_reuse_idle;
                                    if (j05_hint_ok) begin
                                        free_index      <= j05_hint_slot;
                                        search_groups_o <= 16'd1;
                                        state           <= ST_ALLOCATE;
                                    end else begin
                                        search_groups_o <= 16'd0;
                                        state           <= ST_SEARCH;
                                    end
                                end else begin
                                    /* B16_REF (0) or J03_SLOT_FIRST (1) */
                                    search_groups_o <= 16'd0;
                                    state           <= ST_SEARCH;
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

                            `OP_VALIDATE_PTR: state <= ST_VALIDATE;
                            `OP_STACK_CHECK:  state <= ST_STACK_CHK;
                            default: begin
                                state        <= ST_ERROR;
                                error_type_o <= `ERR_INVALID_OP;
                                error_o      <= 1'b1;
                            end
                        endcase
                    end
                end

                ST_SEARCH: begin
                    search_groups_o <= search_groups_o + 16'd1;
                    if (found) begin
                        if (ALLOC_ARCH == 2 && can_pop) begin
                            /* J04_PARALLEL: atomic commit directly in ST_SEARCH */
                            alloc_addr_o         <= wr_addr;
                            last_slot_o          <= {{(10-HAT_IDX_W){1'b0}}, winner};
                            global_alloc_counter <= global_alloc_counter + 16'd1;
                            issued               <= next_gen;
                            live_count           <= live_count + 1'b1;
                            valid_o              <= 1'b1;
                            state                <= ST_IDLE;
                        end else begin
                            free_index <= winner;
                            state      <= ST_ALLOCATE;
                        end
                    end else if (group_cursor == (NUM_PGROUPS - 1)) begin
                        state        <= ST_ERROR;
                        error_o      <= 1'b1;
                        error_type_o <= `ERR_ADDR_NOT_FOUND;
                    end else begin
                        group_cursor <= group_cursor + 10'd1;
                    end
                end

                ST_ALLOCATE: begin
                    if (commit_alloc_std) begin
                        alloc_addr_o         <= wr_addr;
                        last_slot_o          <= {{(10-HAT_IDX_W){1'b0}}, free_index};
                        global_alloc_counter <= global_alloc_counter + 16'd1;
                        issued               <= next_gen;
                        live_count           <= live_count + 1'b1;
                        valid_o              <= 1'b1;
                        state                <= ST_IDLE;
                        if (ALLOC_ARCH == 3) begin
                            if (active_use_reuse) begin
                                rq_head        <= (rq_head == (HAT_ENTRIES - 1)) ? {HAT_IDX_W{1'b0}} : (rq_head + 1'b1);
                                rq_count       <= rq_count - 1'b1;
                                reuse_path_cnt <= reuse_path_cnt + 32'd1;
                            end else begin
                                fresh_ptr      <= fresh_ptr + 1'b1;
                                fresh_left     <= fresh_left - 1'b1;
                                fresh_path_cnt <= fresh_path_cnt + 32'd1;
                            end
                        end
                    end else begin
                        state        <= ST_ERROR;
                        error_type_o <= `ERR_POOL_EXHAUSTED;
                        error_o      <= 1'b1;
                    end
                end

                ST_FREE: begin
                    search_groups_o <= search_groups_o + 16'd1;
                    hit_free_found   = 1'b0;
                    hit_free_idx     = {HAT_IDX_W{1'b0}};
                    hit_free_df      = 1'b0;
                    if (MATCH_MODE == 2 && req_oid_valid) begin
                        if (hat_table[req_oid][57:26] == req_addr && hat_table[req_oid][9:8] == `MEM_ALLOC) begin
                            hit_free_found = 1'b1;
                            hit_free_idx   = req_oid;
                        end else if (hat_table[req_oid][57:26] == req_addr && hat_table[req_oid][9:8] != `MEM_FREE) begin
                            hit_free_df = 1'b1;
                        end
                    end else if (MATCH_MODE == 0) begin
                        if (hat_table[search_index][57:26] == req_addr && hat_table[search_index][9:8] == `MEM_ALLOC) begin
                            hit_free_found = 1'b1;
                            hit_free_idx   = search_index;
                        end else if (hat_table[search_index][57:26] == req_addr && hat_table[search_index][9:8] != `MEM_FREE) begin
                            saw_df_in_scan <= 1'b1;
                            if (search_index == (HAT_ENTRIES - 1)) hit_free_df = 1'b1;
                        end else if (saw_df_in_scan && search_index == (HAT_ENTRIES - 1)) begin
                            hit_free_df = 1'b1;
                        end
                    end else begin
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
                        if (FREE_TX_MODE == 1) begin
                            /* J06 FREE_FULL_TRANSACTION: Stage 2 Verify */
                            free_hit_slot_r <= hit_free_idx;
                            state           <= ST_FREE_VERIFY;
                        end else begin
                            /* Single-stage free */
                            if (ptr_magic_table[hit_free_idx] != `PTR_MAGIC) begin
                                state        <= ST_ERROR;
                                error_type_o <= `ERR_MAGIC_MISMATCH;
                                error_o      <= 1'b1;
                            end else if (!verify_checksum_idx(hit_free_idx)) begin
                                state        <= ST_ERROR;
                                error_type_o <= `ERR_CHECKSUM;
                                error_o      <= 1'b1;
                            end else begin
                                last_slot_o <= {{(10-HAT_IDX_W){1'b0}}, hit_free_idx};
                                if (quarantine_count < `QUARANTINE_DEPTH) begin
                                    quarantine_tail  <= quarantine_tail + 3'd1;
                                    quarantine_count <= quarantine_count + 4'd1;
                                end else begin
                                    quarantine_tail <= quarantine_tail + 3'd1;
                                    quarantine_head <= quarantine_head + 3'd1;
                                end
                                last_freed_ptr <= last_freed_ptr + 2'd1;
                                live_count     <= live_count - 1'b1;
                                valid_o        <= 1'b1;
                                state          <= ST_IDLE;
                            end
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

                ST_FREE_VERIFY: begin
                    /* J06 Stage 2: Dedicated Magic + Checksum Verification */
                    if (ptr_magic_table[free_hit_slot_r] != `PTR_MAGIC) begin
                        state        <= ST_ERROR;
                        error_type_o <= `ERR_MAGIC_MISMATCH;
                        error_o      <= 1'b1;
                    end else if (!verify_checksum_idx(free_hit_slot_r)) begin
                        state        <= ST_ERROR;
                        error_type_o <= `ERR_CHECKSUM;
                        error_o      <= 1'b1;
                    end else begin
                        state <= ST_FREE_COMMIT;
                    end
                end

                ST_FREE_COMMIT: begin
                    /* J06 Stage 3: HAT Quarantine Update + Enqueue */
                    last_slot_o    <= {{(10-HAT_IDX_W){1'b0}}, free_hit_slot_r};
                    last_freed_ptr <= last_freed_ptr + 2'd1;
                    live_count     <= live_count - 1'b1;
                    if (quarantine_count < `QUARANTINE_DEPTH) begin
                        quarantine_tail  <= quarantine_tail + 3'd1;
                        quarantine_count <= quarantine_count + 4'd1;
                        valid_o          <= 1'b1;
                        state            <= ST_IDLE;
                    end else begin
                        /* Queue saturated: latch head before overwrite and advance to Stage 4 Evict & Recycle */
                        evict_slot_r  <= quarantine_slot[quarantine_head];
                        evict_block_r <= (quarantine_queue[quarantine_head] - heap_base_reg) >> POOL_SHIFT;
                        state         <= ST_FREE_EVICT;
                    end
                end

                ST_FREE_EVICT: begin
                    /* J06 Stage 4: FIFO Saturation Eviction + Block Recycle */
                    quarantine_tail <= quarantine_tail + 3'd1;
                    quarantine_head <= quarantine_head + 3'd1;
                    valid_o         <= 1'b1;
                    state           <= ST_IDLE;
                end

                ST_VALIDATE: begin
                    search_groups_o <= search_groups_o + 16'd1;
                    hit_val_found    = 1'b0;
                    hit_val_idx      = {HAT_IDX_W{1'b0}};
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
    input  wire         clk, rst_n, init, pop, push,
    input  wire [W-1:0] idx, returned,
    output reg  [W-1:0] head,
    output wire         reuse_head,
    output reg  [CW-1:0] count
);
    reg [W-1:0]  link [0:N-1];
    reg [W-1:0]  tail;
    reg [CW-1:0] recycled;
    assign reuse_head = (recycled != 0);
    always @(posedge clk) begin
        if (!rst_n) begin
            head <= 0; count <= 0; recycled <= 0; tail <= 0;
        end else if (init) begin
            link[idx] <= idx + 1'b1;
            if (idx == N - 1) count <= N;
        end else if (pop) begin
            head <= link[head]; count <= count - 1'b1;
            if (recycled != 0) recycled <= recycled - 1'b1;
        end else if (push) begin
            if (recycled == 0) begin
                link[returned] <= head; head <= returned;
            end else begin
                link[returned] <= link[tail]; link[tail] <= returned;
            end
            tail <= returned; count <= count + 1'b1; recycled <= recycled + 1'b1;
        end
    end
endmodule
