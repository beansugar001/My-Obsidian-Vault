`include "defines.v"

/* ============================================================================
 * Parameterized Multi-Architecture HAT Core (V1..V8 Unified Synthesizable RTL)
 * ============================================================================
 * Supports HAT_ENTRIES = 64, 128, 256, 512 (default 256).
 * Compatible with BOTH Icarus Verilog v12 AND Intel/Altera Quartus II 13.1!
 *
 * Architectural Parameters:
 *   ALLOC_MODE:
 *     0 = V1 Revised Serial (1 slot/cycle, Table X Rev1-Rev3 verified baseline)
 *     1 = V2 Grouped Parallel Search (PARALLEL_WIDTH = 2, 4, 8, 16, 32, 64)
 *     2 = V3 Full-Parallel Binary Tree Priority Encoder (PIPE_STAGE = 0 or 1)
 *     3 = V4 Two-Level Hierarchical Bitmap (GROUP_SIZE = 4, 8, 16, 32, 64; PIPE_STAGE = 0 or 1)
 *     4 = V5 Synthesizable Hardware FIFO Free List (O(1) pop/push)
 *   MATCH_MODE (for hfree & VALIDATE/Lookup):
 *     0 = Serial 1 slot/cycle
 *     1 = V6 Grouped Parallel Address Match (MATCH_WIDTH = 4, 8, 16, 32, 64, or HAT_ENTRIES)
 *     2 = V7 Direct Object-ID (MetaIndex) Indexing when oid_valid_i=1, else MATCH_WIDTH parallel
 *   ENABLE_COMB_QUERY:
 *     1 = Expose combinational query port (for Full-CPU MetaCache refill integration)
 *     0 = Registered/direct OID-only query (eliminates N-way debug CAM for clean FPGA synthesis)
 *
 * ZERO hardcoded latency waits; every cycle comes from real hardware FSM transitions!
 * ============================================================================ */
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
    input  wire                   clk,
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
    output wire [3:0]             quarantine_count_o,
    output wire                   bitmap_consistent_o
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

    /* Availability bitmaps (Level 1: 1=MEM_FREE/MEM_FREED; Level 2: per-group OR for V4) */
    reg [HAT_ENTRIES-1:0] avail_bitmap;
    reg [HAT_ENTRIES-1:0] memory_pool_bitmap;
    wire [NUM_HGROUPS-1:0] group_avail_comb;
    reg  [NUM_HGROUPS-1:0] group_avail_reg;

    /* Quarantine FIFO (depth=8) storing BOTH addr AND exact HAT slot index (O(1) eviction!) */
    reg [`ADDR_WIDTH-1:0] quarantine_queue [0:`QUARANTINE_DEPTH-1];
    reg [HAT_IDX_W-1:0]   quarantine_slot  [0:`QUARANTINE_DEPTH-1];
    reg [2:0]             quarantine_head;
    reg [2:0]             quarantine_tail;
    reg [3:0]             quarantine_count;

    /* Recent-free cache (depth=4) */
    reg [`ADDR_WIDTH-1:0] last_freed_addrs [0:`DF_CACHE_DEPTH-1];
    reg [1:0]             last_freed_ptr;

    /* V5 Hardware FIFO Free List storage */
    reg [HAT_IDX_W-1:0]   fl_next  [0:HAT_ENTRIES-1];
    reg [HAT_IDX_W-1:0]   fl_head;
    localparam integer USE_QUEUE=1;
    reg [HAT_IDX_W-1:0] fs[0:7],fb[0:7];
    reg [2:0] fh,ft;reg [3:0] fc;
    wire take8=USE_QUEUE && fc!=0 && avail_bitmap[fs[fh]] && !memory_pool_bitmap[fb[fh]] &&
        hat_table[fs[fh]][9:8]==`MEM_FREED && hat_table[fs[fh]][57:26]==heap_base_reg+({24'd0,fb[fh]}<<POOL_SHIFT);
 
    reg [HAT_IDX_W-1:0]   fl_tail;
    reg [LIVE_CNT_W-1:0]  fl_count;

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

    /* Pipeline registers for V3/V4 PIPE_STAGE==1 */
    reg [HGRP_IDX_W-1:0] pipe_win_grp;
    reg [GROUP_SIZE-1:0] pipe_grp_slice;
    reg                  pipe_grp_valid;
    reg [V3_NUM_SUB-1:0] pipe_v3_valid;
    reg [3:0]            pipe_v3_off [0:V3_NUM_SUB-1];

    /* Latched request inputs (safe against single-cycle enable_i pulse) */
    reg [`ADDR_WIDTH-1:0] req_addr;
    reg [`SIZE_WIDTH-1:0] req_size;
    reg [`TAG_WIDTH-1:0]  req_tag;
    reg                   req_oid_valid;
    reg [HAT_IDX_W-1:0]   req_oid;

    assign quarantine_count_o = quarantine_count;

    /* ========================================================================
     * Level-2 Group Availability Vector (combinational OR per group + consistency check)
     * ======================================================================== */
    genvar gg, jj;
    generate
        for (gg = 0; gg < NUM_HGROUPS; gg = gg + 1) begin : GEN_HGRP
            wire [GROUP_SIZE-1:0] g_bits;
            for (jj = 0; jj < GROUP_SIZE; jj = jj + 1) begin : GEN_HBIT
                if (gg * GROUP_SIZE + jj < HAT_ENTRIES) begin : IN_RNG
                    assign g_bits[jj] = avail_bitmap[gg * GROUP_SIZE + jj];
                end else begin : PAD_ZERO
                    assign g_bits[jj] = 1'b0;
                end
            end
            assign group_avail_comb[gg] = |g_bits;
        end
    endgenerate

    /* Consistency check: in V4 ST_SEARCH, registered group_avail_reg MUST match combinational Level-2 OR */
    assign bitmap_consistent_o = (ALLOC_MODE == 3 && state == ST_SEARCH) ? (group_avail_reg === group_avail_comb) : 1'b1;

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
     * Combinational Parallel Priority Encoders for V2 / V3 / V4 + Pool Block
     * ======================================================================== */

    /* --- V2 Grouped Parallel slice selector --- */
    reg                 v2_hit;
    reg [HAT_IDX_W-1:0] v2_idx;
    integer             v2_j, v2_cand;
    always @(*) begin
        v2_hit = 1'b0;
        v2_idx = {HAT_IDX_W{1'b0}};
        for (v2_j = 0; v2_j < PARALLEL_WIDTH; v2_j = v2_j + 1) begin
            v2_cand = group_cursor * PARALLEL_WIDTH + v2_j;
            if (!v2_hit && v2_cand < HAT_ENTRIES) begin
                if (avail_bitmap[v2_cand]) begin
                    v2_hit = 1'b1;
                    v2_idx = v2_cand[HAT_IDX_W-1:0];
                end
            end
        end
    end

    /* --- V3 Full-Parallel 2-Level Binary Reduction Tree (16-bit leaves -> top tree) --- */
    wire [V3_NUM_SUB-1:0] v3_sub_valid;
    wire [3:0]            v3_sub_off [0:V3_NUM_SUB-1];
    generate
        for (gg = 0; gg < V3_NUM_SUB; gg = gg + 1) begin : GEN_V3_SUB
            wire [15:0] sb;
            for (jj = 0; jj < 16; jj = jj + 1) begin : GEN_V3_B
                if (gg * 16 + jj < HAT_ENTRIES) begin : V3_IN
                    assign sb[jj] = avail_bitmap[gg * 16 + jj];
                end else begin : V3_PAD
                    assign sb[jj] = 1'b0;
                end
            end
            /* 16-to-4 tree priority encoder */
            wire [3:0] qv = {|sb[15:12], |sb[11:8], |sb[7:4], |sb[3:0]};
            wire [1:0] q_sel = qv[0] ? 2'd0 : qv[1] ? 2'd1 : qv[2] ? 2'd2 : 2'd3;
            wire [3:0] nib   = (q_sel == 2'd0) ? sb[3:0] :
                               (q_sel == 2'd1) ? sb[7:4] :
                               (q_sel == 2'd2) ? sb[11:8] : sb[15:12];
            wire [1:0] b_sel = nib[0] ? 2'd0 : nib[1] ? 2'd1 : nib[2] ? 2'd2 : 2'd3;
            assign v3_sub_valid[gg] = |qv;
            assign v3_sub_off[gg]   = {q_sel, b_sel};
        end
    endgenerate

    reg                 v3_comb_hit;
    reg [HAT_IDX_W-1:0] v3_comb_idx;
    integer             v3_k;
    always @(*) begin
        v3_comb_hit = 1'b0;
        v3_comb_idx = {HAT_IDX_W{1'b0}};
        for (v3_k = 0; v3_k < V3_NUM_SUB; v3_k = v3_k + 1) begin
            if (!v3_comb_hit && v3_sub_valid[v3_k]) begin
                v3_comb_hit = 1'b1;
                v3_comb_idx = (v3_k * 16) + v3_sub_off[v3_k];
            end
        end
    end

    reg                 v3_p2_hit;
    reg [HAT_IDX_W-1:0] v3_p2_idx;
    integer             v3_pk;
    always @(*) begin
        v3_p2_hit = 1'b0;
        v3_p2_idx = {HAT_IDX_W{1'b0}};
        for (v3_pk = 0; v3_pk < V3_NUM_SUB; v3_pk = v3_pk + 1) begin
            if (!v3_p2_hit && pipe_v3_valid[v3_pk]) begin
                v3_p2_hit = 1'b1;
                v3_p2_idx = (v3_pk * 16) + pipe_v3_off[v3_pk];
            end
        end
    end

    /* --- V4 Two-Level Hierarchical Bitmap (Level-2 Group Select + Level-1 Intra-Group Select) --- */
    reg                   v4_l2_hit;
    reg [HGRP_IDX_W-1:0]  v4_l2_grp;
    reg [GROUP_SIZE-1:0]  v4_l1_slice;
    reg [HOFF_W-1:0]      v4_l1_off;
    reg [HOFF_W-1:0]      v4_p2_off;
    integer               v4_g, v4_o;
    always @(*) begin
        v4_l2_hit = 1'b0;
        v4_l2_grp = {HGRP_IDX_W{1'b0}};
        for (v4_g = 0; v4_g < NUM_HGROUPS; v4_g = v4_g + 1) begin
            if (!v4_l2_hit && group_avail_comb[v4_g]) begin
                v4_l2_hit = 1'b1;
                v4_l2_grp = v4_g[HGRP_IDX_W-1:0];
            end
        end
        v4_l1_slice = {GROUP_SIZE{1'b0}};
        for (v4_o = 0; v4_o < GROUP_SIZE; v4_o = v4_o + 1) begin
            if ((v4_l2_grp * GROUP_SIZE + v4_o) < HAT_ENTRIES)
                v4_l1_slice[v4_o] = avail_bitmap[v4_l2_grp * GROUP_SIZE + v4_o];
        end
        v4_l1_off = {HOFF_W{1'b0}};
        for (v4_o = GROUP_SIZE - 1; v4_o >= 0; v4_o = v4_o - 1) begin
            if (v4_l1_slice[v4_o]) v4_l1_off = v4_o[HOFF_W-1:0];
        end
        v4_p2_off = {HOFF_W{1'b0}};
        for (v4_o = GROUP_SIZE - 1; v4_o >= 0; v4_o = v4_o - 1) begin
            if (pipe_grp_slice[v4_o]) v4_p2_off = v4_o[HOFF_W-1:0];
        end
    end

    /* --- Hierarchical Pool Block Selector (fast 2-level tree, matches lowest free block) --- */
    wire [HAT_ENTRIES-1:0] pool_free_vec = ~memory_pool_bitmap;
    wire [V3_NUM_SUB-1:0]  pool_sub_valid;
    wire [3:0]             pool_sub_off [0:V3_NUM_SUB-1];
    generate
        for (gg = 0; gg < V3_NUM_SUB; gg = gg + 1) begin : GEN_POOL_SUB
            wire [15:0] pb;
            for (jj = 0; jj < 16; jj = jj + 1) begin : GEN_POOL_B
                if (gg * 16 + jj < HAT_ENTRIES) begin : P_IN
                    assign pb[jj] = pool_free_vec[gg * 16 + jj];
                end else begin : P_PAD
                    assign pb[jj] = 1'b0;
                end
            end
            wire [3:0] qv    = {|pb[15:12], |pb[11:8], |pb[7:4], |pb[3:0]};
            wire [1:0] q_sel = qv[0] ? 2'd0 : qv[1] ? 2'd1 : qv[2] ? 2'd2 : 2'd3;
            wire [3:0] nib   = (q_sel == 2'd0) ? pb[3:0] :
                               (q_sel == 2'd1) ? pb[7:4] :
                               (q_sel == 2'd2) ? pb[11:8] : pb[15:12];
            wire [1:0] b_sel = nib[0] ? 2'd0 : nib[1] ? 2'd1 : nib[2] ? 2'd2 : 2'd3;
            assign pool_sub_valid[gg] = |qv;
            assign pool_sub_off[gg]   = {q_sel, b_sel};
        end
    endgenerate

    reg                 pool_found_comb;
    reg [HAT_IDX_W-1:0] pool_idx_comb;
    integer             pk;
    always @(*) begin
        pool_found_comb = 1'b0;
        pool_idx_comb   = {HAT_IDX_W{1'b0}};
        for (pk = 0; pk < V3_NUM_SUB; pk = pk + 1) begin
            if (!pool_found_comb && pool_sub_valid[pk]) begin
                pool_found_comb = 1'b1;
                pool_idx_comb   = (pk * 16) + pool_sub_off[pk];
            end
        end
    end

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
    integer qi;
    wire [HAT_IDX_W-1:0] q_oid_tr = ptr_query_oid_i[HAT_IDX_W-1:0];
    always @(*) begin
        life          = 1'b0;
        ptr_freed_o   = 1'b0;
        ptr_gen_o     = 16'h0000;
        hat_q_found_o = 1'b0;
        qtag=0;hat_q_base_o  = 32'h0;
        hat_q_size_o  = 16'h0;

        if (ptr_query_en_i) begin
            if (ptr_query_oid_en_i && (ptr_query_oid_i < HAT_ENTRIES)) begin
                /* V7 O(1) Direct OID lookup: single mux + single range check (prevents OOB MetaCache refill loop!) */
                if (hat_table[q_oid_tr][25:10] != 16'h0 &&
                    hat_table[q_oid_tr][57:26] <= ptr_query_addr_i &&
                    ptr_query_addr_i < (hat_table[q_oid_tr][57:26] + {16'h0, hat_table[q_oid_tr][25:10]})) begin
                    hat_q_found_o = 1'b1;
                    qtag=hat_table[q_oid_tr][7:4];hat_q_base_o  = hat_table[q_oid_tr][57:26];
                    hat_q_size_o  = hat_table[q_oid_tr][25:10];
                    ptr_gen_o     = ptr_alloc_count[q_oid_tr];
                    if (hat_table[q_oid_tr][9:8] == `MEM_FREED ||
                        hat_table[q_oid_tr][9:8] == `MEM_QUARANTINE ||
                        ptr_magic_table[q_oid_tr] == `PTR_FREED_MAGIC)
                        ptr_freed_o = 1'b1;
                    life = (hat_table[q_oid_tr][9:8] == `MEM_ALLOC) &&
                           (ptr_magic_table[q_oid_tr] == `PTR_MAGIC) &&
                           (ptr_alloc_count[q_oid_tr] > ptr_free_count[q_oid_tr]);
                end
            end else if (ENABLE_COMB_QUERY != 0) begin
                for (qi = 0; qi < HAT_ENTRIES; qi = qi + 1) begin
                    if (hat_table[qi][25:10] != 16'h0 &&
                        hat_table[qi][57:26] <= ptr_query_addr_i &&
                        ptr_query_addr_i < (hat_table[qi][57:26] + {16'h0, hat_table[qi][25:10]})) begin
                        hat_q_found_o = 1'b1;
                        qtag=hat_table[qi][7:4];hat_q_base_o  = hat_table[qi][57:26];
                        hat_q_size_o  = hat_table[qi][25:10];
                        ptr_gen_o     = ptr_alloc_count[qi];
                        if (hat_table[qi][9:8] == `MEM_FREED ||
                            hat_table[qi][9:8] == `MEM_QUARANTINE ||
                            ptr_magic_table[qi] == `PTR_FREED_MAGIC)
                            ptr_freed_o = 1'b1;
                        life = (hat_table[qi][9:8] == `MEM_ALLOC) &&
                               (ptr_magic_table[qi] == `PTR_MAGIC) &&
                               (ptr_alloc_count[qi] > ptr_free_count[qi]);
                    end
                end
            end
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
            avail_bitmap         <= {HAT_ENTRIES{1'b1}};
            group_avail_reg      <= {NUM_HGROUPS{1'b1}};
            memory_pool_bitmap   <= {HAT_ENTRIES{1'b0}};
            global_alloc_counter <= 16'h0;
            quarantine_head      <= 3'd0;
            quarantine_tail      <= 3'd0;
            quarantine_count     <= 4'd0;
            last_freed_ptr       <= 2'd0;
            fh<=0;ft<=0;fc<=0;fl_head              <= {HAT_IDX_W{1'b0}};
            fl_tail              <= HAT_ENTRIES - 1;
            fl_count             <= HAT_ENTRIES;
            req_addr             <= 32'h0;
            req_size             <= 16'h0;
            req_tag              <= 4'h0;
            req_oid_valid        <= 1'b0;
            req_oid              <= {HAT_IDX_W{1'b0}};
            pipe_win_grp         <= {HGRP_IDX_W{1'b0}};
            pipe_grp_slice       <= {GROUP_SIZE{1'b0}};
            pipe_grp_valid       <= 1'b0;
            pipe_v3_valid        <= {V3_NUM_SUB{1'b0}};
            saw_df_in_scan       <= 1'b0;
        end else begin
            /* Keep group_avail_reg synchronized with Level-1 avail_bitmap */
            group_avail_reg <= group_avail_comb;
            live_count_o    <= {{(11-LIVE_CNT_W){1'b0}}, live_count};

            case (state)
                ST_INIT: begin
                    hat_table[search_index]       <= {`HAT_ENTRY_WIDTH{1'b0}};
                    ptr_magic_table[search_index] <= 8'h00;
                    ptr_alloc_count[search_index] <= 16'h0000;
                    ptr_free_count[search_index]  <= 16'h0000;
                    avail_bitmap[search_index]    <= 1'b1;
                    memory_pool_bitmap[search_index] <= 1'b0;
                    fl_next[search_index]         <= (search_index == (HAT_ENTRIES - 1)) ?
                                                     {HAT_IDX_W{1'b0}} : (search_index + 1'b1);
                    if (search_index < `QUARANTINE_DEPTH) begin
                        quarantine_queue[search_index[2:0]] <= 32'h0;
                        quarantine_slot[search_index[2:0]]  <= {HAT_IDX_W{1'b0}};
                    end
                    if (search_index < `DF_CACHE_DEPTH) begin
                        last_freed_addrs[search_index[1:0]] <= 32'h0;
                    end

                    if (search_index == (HAT_ENTRIES - 1)) begin
                        state           <= ST_IDLE;
                        search_index    <= {HAT_IDX_W{1'b0}};
                        fl_head         <= {HAT_IDX_W{1'b0}};
                        fl_tail         <= HAT_ENTRIES - 1;
                        fl_count        <= HAT_ENTRIES;
                        group_avail_reg <= {NUM_HGROUPS{1'b1}};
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
                                if (ALLOC_MODE == 4) begin
                                    /* V5 Hardware FIFO Free List: O(1) pop directly from IDLE -> ALLOCATE */
                                    search_groups_o <= 16'd1;
                                    if (fl_count == 0) begin
                                        state        <= ST_ERROR;
                                        error_type_o <= `ERR_HAT_FULL;
                                        error_o      <= 1'b1;
                                    end else begin
                                        free_index <= fl_head;
                                        state      <= ST_ALLOCATE;
                                    end
                                end else begin
                                    state <= ST_SEARCH;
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

                ST_SEARCH: begin
                    search_groups_o <= search_groups_o + 16'd1;

                    if(take8)begin free_index<=fs[fh];state<=ST_ALLOCATE;end else if (ALLOC_MODE == 0) begin
                        /* V1 Revised Serial: 1 slot per clock */
                        if (hat_table[search_index][9:8] == `MEM_FREE ||
                            hat_table[search_index][9:8] == `MEM_FREED) begin
                            free_index <= search_index;
                            state      <= ST_ALLOCATE;
                        end else if (search_index == (HAT_ENTRIES - 1)) begin
                            state        <= ST_ERROR;
                            error_type_o <= `ERR_HAT_FULL;
                            error_o      <= 1'b1;
                        end else begin
                            search_index <= search_index + 1'b1;
                        end
                    end else if (ALLOC_MODE == 1) begin
                        /* V2 Grouped Parallel: PARALLEL_WIDTH slots per clock */
                        if (v2_hit) begin
                            free_index <= v2_idx;
                            state      <= ST_ALLOCATE;
                        end else if (group_cursor == (NUM_PGROUPS - 1)) begin
                            state        <= ST_ERROR;
                            error_type_o <= `ERR_HAT_FULL;
                            error_o      <= 1'b1;
                        end else begin
                            group_cursor <= group_cursor + 10'd1;
                        end
                    end else if (ALLOC_MODE == 2) begin
                        /* V3 Full-Parallel Tree Priority Encoder */
                        if (PIPE_STAGE == 0) begin
                            if (v3_comb_hit) begin
                                free_index <= v3_comb_idx;
                                state      <= ST_ALLOCATE;
                            end else begin
                                state        <= ST_ERROR;
                                error_type_o <= `ERR_HAT_FULL;
                                error_o      <= 1'b1;
                            end
                        end else begin
                            /* Stage 1: register 16-bit leaf winners */
                            pipe_v3_valid <= v3_sub_valid;
                            for (k = 0; k < V3_NUM_SUB; k = k + 1)
                                pipe_v3_off[k] <= v3_sub_off[k];
                            state <= ST_SEARCH_P2;
                        end
                    end else begin
                        /* V4 Two-Level Hierarchical Bitmap (ALLOC_MODE == 3) */
                        if (PIPE_STAGE == 0) begin
                            if (v4_l2_hit) begin
                                free_index <= (v4_l2_grp * GROUP_SIZE) + v4_l1_off;
                                state      <= ST_ALLOCATE;
                            end else begin
                                state        <= ST_ERROR;
                                error_type_o <= `ERR_HAT_FULL;
                                error_o      <= 1'b1;
                            end
                        end else begin
                            /* Stage 1: select winning group & register its bit slice */
                            pipe_grp_valid <= v4_l2_hit;
                            pipe_win_grp   <= v4_l2_grp;
                            pipe_grp_slice <= v4_l1_slice;
                            state          <= ST_SEARCH_P2;
                        end
                    end
                end

                ST_SEARCH_P2: begin
                    /* Pipeline Stage 2 for V3/V4 PIPE_STAGE==1 */
                    if (ALLOC_MODE == 2) begin
                        if (v3_p2_hit) begin
                            free_index <= v3_p2_idx;
                            state      <= ST_ALLOCATE;
                        end else begin
                            state        <= ST_ERROR;
                            error_type_o <= `ERR_HAT_FULL;
                            error_o      <= 1'b1;
                        end
                    end else begin
                        if (pipe_grp_valid) begin
                            free_index <= (pipe_win_grp * GROUP_SIZE) + v4_p2_off;
                            state      <= ST_ALLOCATE;
                        end else begin
                            state        <= ST_ERROR;
                            error_type_o <= `ERR_HAT_FULL;
                            error_o      <= 1'b1;
                        end
                    end
                end

                ST_ALLOCATE: begin
                    if (ALLOC_MODE == 4) begin
                        chosen_blk    = free_index;
                        chosen_blk_ok = !memory_pool_bitmap[free_index];
                    end else begin
                        chosen_blk    = take8 ? fb[fh] : pool_idx_comb;
                        chosen_blk_ok = take8 ? (free_index==fs[fh]) : pool_found_comb;
                    end

                    if (chosen_blk_ok) begin if(take8)begin fh<=fh+1;fc<=fc-1;end
                        alloc_addr_tmp = heap_base_reg + ({{(32-HAT_IDX_W){1'b0}}, chosen_blk} << POOL_SHIFT);
                        memory_pool_bitmap[chosen_blk] <= 1'b1;
                        avail_bitmap[free_index]       <= 1'b0;
                        alloc_addr_o                   <= alloc_addr_tmp;
                        last_slot_o                    <= {{(10-HAT_IDX_W){1'b0}}, free_index};
                        global_alloc_counter           <= global_alloc_counter + 16'd1;
                        hat_table[free_index]          <= {
                            alloc_addr_tmp,
                            req_size,
                            `MEM_ALLOC,
                            req_tag,
                            calc_checksum(alloc_addr_tmp, req_size, req_tag, ptr_alloc_count[free_index] + 16'd1)
                        };
                        ptr_magic_table[free_index] <= `PTR_MAGIC;
                        ptr_alloc_count[free_index] <= ptr_alloc_count[free_index] + 16'd1;
                        ptr_free_count[free_index]  <= 16'h0000;
                        issued                      <= ptr_alloc_count[free_index] + 16'd1;

                        /* REV3: Clear stale recent-free cache entries matching newly allocated address */
                        for (k = 0; k < `DF_CACHE_DEPTH; k = k + 1) begin
                            if (last_freed_addrs[k] == alloc_addr_tmp)
                                last_freed_addrs[k] <= 32'h0;
                        end

                        if (ALLOC_MODE == 4) begin
                            fl_head  <= fl_next[free_index];
                            fl_count <= fl_count - 1'b1;
                        end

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
                            /* REV2: Quarantine keeps pool_bitmap=1 & avail_bitmap=0 */
                            hat_table[hit_free_idx][9:8]  <= `MEM_QUARANTINE;
                            ptr_magic_table[hit_free_idx] <= `PTR_FREED_MAGIC;
                            ptr_free_count[hit_free_idx]  <= ptr_free_count[hit_free_idx] + 16'd1;
                            last_slot_o                   <= {{(10-HAT_IDX_W){1'b0}}, hit_free_idx};

                            if (quarantine_count < `QUARANTINE_DEPTH) begin
                                quarantine_queue[quarantine_tail] <= hat_table[hit_free_idx][57:26];
                                quarantine_slot[quarantine_tail]  <= hit_free_idx;
                                quarantine_tail  <= quarantine_tail + 3'd1;
                                quarantine_count <= quarantine_count + 4'd1;
                            end else begin
                                /* O(1) FIFO eviction using stored quarantine_slot[head]! */
                                ev_addr_tmp = quarantine_queue[quarantine_head];
                                ev_slot_tmp = quarantine_slot[quarantine_head];
                                ev_blk_tmp  = (ev_addr_tmp - heap_base_reg) >> POOL_SHIFT;

                                hat_table[ev_slot_tmp][9:8]   <= `MEM_FREED;
                                avail_bitmap[ev_slot_tmp]     <= 1'b1;
                                memory_pool_bitmap[ev_blk_tmp] <= 1'b0;
 if(USE_QUEUE && fc<8)begin fs[ft]<=ev_slot_tmp;fb[ft]<=ev_blk_tmp;ft<=ft+1;fc<=fc+1;end

                                if (ALLOC_MODE == 4) begin
                                    /* Push evicted slot onto tail of hardware FIFO Free List */
                                    if (fl_count == 0) begin
                                        fl_head <= ev_slot_tmp;
                                        fl_tail <= ev_slot_tmp;
                                    end else begin
                                        fl_next[fl_tail] <= ev_slot_tmp;
                                        fl_tail          <= ev_slot_tmp;
                                    end
                                    fl_count <= fl_count + 1'b1;
                                end

                                quarantine_queue[quarantine_tail] <= hat_table[hit_free_idx][57:26];
                                quarantine_slot[quarantine_tail]  <= hit_free_idx;
                                quarantine_tail <= quarantine_tail + 3'd1;
                                quarantine_head <= quarantine_head + 3'd1;
                            end

                            last_freed_addrs[last_freed_ptr] <= hat_table[hit_free_idx][57:26];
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
