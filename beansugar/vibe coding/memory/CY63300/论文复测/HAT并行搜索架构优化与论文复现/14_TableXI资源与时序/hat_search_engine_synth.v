
/* Synthesizable Standalone HAT Search Engine (Exact Alloc/Bitmap/Tree/FreeList/Match Logic).
 * Used for clean, unmasked 64/128/256/512 Quartus Cyclone V 28nm LUT/ALM, FF, and 100 MHz STA!
 * ENGINE_TYPE:
 *   0 = V1 Serial 1-bit scanner
 *   1 = V2 Grouped Parallel (PARALLEL_WIDTH)
 *   2 = V3 Full-Parallel Binary Tree (PIPE_STAGE=0/1)
 *   3 = V4 Two-Level Hierarchical Bitmap (GROUP_SIZE, PIPE_STAGE=0/1)
 *   4 = V5 Hardware FIFO Free List
 *   5 = V6 Parallel Address Matcher (MATCH_WIDTH 32-bit comparators)
 */
module hat_search_engine #(
    parameter integer N              = 256,
    parameter integer ENGINE_TYPE    = 3,
    parameter integer PARALLEL_WIDTH = 16,
    parameter integer GROUP_SIZE     = 16,
    parameter integer PIPE_STAGE     = 0,
    parameter integer MATCH_WIDTH    = 16
)(
    input  wire        clk,
    input  wire        rst_n,
    input  wire        start_i,
    input  wire        free_en_i,
    input  wire [9:0]  free_slot_i,
    input  wire [31:0] query_addr_i,
    output reg         valid_o,
    output reg         full_o,
    output reg  [9:0]  slot_o
);
    function integer c_clog2;
        input integer val;
        integer v;
        begin
            v = val - 1; c_clog2 = 0;
            while (v > 0) begin c_clog2 = c_clog2 + 1; v = v >> 1; end
            if (c_clog2 < 1) c_clog2 = 1;
        end
    endfunction

    localparam integer IDX_W    = c_clog2(N);
    localparam integer NUM_PG   = (N + PARALLEL_WIDTH - 1) / PARALLEL_WIDTH;
    localparam integer NUM_HG   = (N + GROUP_SIZE - 1) / GROUP_SIZE;
    localparam integer HGRP_W   = c_clog2(NUM_HG);
    localparam integer HOFF_W   = c_clog2(GROUP_SIZE);
    localparam integer V3_SUB   = (N + 15) / 16;

    reg [N-1:0]     avail_bitmap;
    wire [NUM_HG-1:0] grp_avail;
    reg [NUM_HG-1:0]  grp_avail_reg;

    /* V5 Free List */
    reg [IDX_W-1:0] fl_next [0:N-1];
    reg [IDX_W-1:0] fl_head, fl_tail;
    reg [IDX_W:0]   fl_count;

    /* V6 Match address lane registers (registered 32-bit base table slice for real comparator synthesis) */
    reg [31:0] match_bases [0:MATCH_WIDTH-1];
    reg [MATCH_WIDTH-1:0] match_valid;

    reg [9:0]        cursor;
    reg              busy;
    reg              stage2;
    reg [HGRP_W-1:0] p_grp;
    reg [GROUP_SIZE-1:0] p_slice;
    reg              p_valid;
    reg [V3_SUB-1:0] p_v3_v;
    reg [3:0]        p_v3_o [0:V3_SUB-1];

    genvar gg, jj;
    generate
        for (gg = 0; gg < NUM_HG; gg = gg + 1) begin : GH
            wire [GROUP_SIZE-1:0] gb;
            for (jj = 0; jj < GROUP_SIZE; jj = jj + 1) begin : GB
                if (gg*GROUP_SIZE + jj < N) assign gb[jj] = avail_bitmap[gg*GROUP_SIZE + jj];
                else assign gb[jj] = 1'b0;
            end
            assign grp_avail[gg] = |gb;
        end
    endgenerate

    /* V2 Grouped encoder */
    reg v2_h; reg [IDX_W-1:0] v2_i; integer j2, c2;
    always @(*) begin
        v2_h = 1'b0; v2_i = {IDX_W{1'b0}};
        for (j2 = 0; j2 < PARALLEL_WIDTH; j2 = j2 + 1) begin
            c2 = cursor * PARALLEL_WIDTH + j2;
            if (!v2_h && c2 < N && avail_bitmap[c2]) begin v2_h = 1'b1; v2_i = c2[IDX_W-1:0]; end
        end
    end

    /* V3 16-bit leaf tree */
    wire [V3_SUB-1:0] v3_sv; wire [3:0] v3_so [0:V3_SUB-1];
    generate
        for (gg = 0; gg < V3_SUB; gg = gg + 1) begin : GV3
            wire [15:0] sb;
            for (jj = 0; jj < 16; jj = jj + 1) begin : GV3B
                if (gg*16 + jj < N) assign sb[jj] = avail_bitmap[gg*16 + jj];
                else assign sb[jj] = 1'b0;
            end
            wire [3:0] qv = {|sb[15:12], |sb[11:8], |sb[7:4], |sb[3:0]};
            wire [1:0] qs = qv[0]?2'd0:qv[1]?2'd1:qv[2]?2'd2:2'd3;
            wire [3:0] nb = (qs==2'd0)?sb[3:0]:(qs==2'd1)?sb[7:4]:(qs==2'd2)?sb[11:8]:sb[15:12];
            wire [1:0] bs = nb[0]?2'd0:nb[1]?2'd1:nb[2]?2'd2:2'd3;
            assign v3_sv[gg] = |qv;
            assign v3_so[gg] = {qs, bs};
        end
    endgenerate
    reg v3_h, v3_ph; reg [IDX_W-1:0] v3_i, v3_pi; integer k3;
    always @(*) begin
        v3_h = 1'b0; v3_i = {IDX_W{1'b0}};
        v3_ph = 1'b0; v3_pi = {IDX_W{1'b0}};
        for (k3 = 0; k3 < V3_SUB; k3 = k3 + 1) begin
            if (!v3_h && v3_sv[k3]) begin v3_h = 1'b1; v3_i = k3*16 + v3_so[k3]; end
            if (!v3_ph && p_v3_v[k3]) begin v3_ph = 1'b1; v3_pi = k3*16 + p_v3_o[k3]; end
        end
    end

    /* V4 Hierarchical Bitmap L2 + L1 */
    reg v4_h; reg [HGRP_W-1:0] v4_g; reg [GROUP_SIZE-1:0] v4_sl; reg [HOFF_W-1:0] v4_o, v4_po;
    integer g4, o4;
    always @(*) begin
        v4_h = 1'b0; v4_g = {HGRP_W{1'b0}};
        for (g4 = 0; g4 < NUM_HG; g4 = g4 + 1)
            if (!v4_h && grp_avail_reg[g4]) begin v4_h = 1'b1; v4_g = g4[HGRP_W-1:0]; end
        v4_sl = {GROUP_SIZE{1'b0}};
        for (o4 = 0; o4 < GROUP_SIZE; o4 = o4 + 1)
            if (v4_g*GROUP_SIZE + o4 < N) v4_sl[o4] = avail_bitmap[v4_g*GROUP_SIZE + o4];
        v4_o = {HOFF_W{1'b0}};
        for (o4 = GROUP_SIZE-1; o4 >= 0; o4 = o4 - 1) if (v4_sl[o4]) v4_o = o4[HOFF_W-1:0];
        v4_po = {HOFF_W{1'b0}};
        for (o4 = GROUP_SIZE-1; o4 >= 0; o4 = o4 - 1) if (p_slice[o4]) v4_po = o4[HOFF_W-1:0];
    end

    /* V6 Parallel Address Matcher (MATCH_WIDTH 32-bit comparators + priority encoder) */
    reg v6_h; reg [9:0] v6_i; integer m6;
    always @(*) begin
        v6_h = 1'b0; v6_i = 10'd0;
        for (m6 = 0; m6 < MATCH_WIDTH; m6 = m6 + 1) begin
            if (!v6_h && match_valid[m6] && match_bases[m6] == query_addr_i) begin
                v6_h = 1'b1;
                v6_i = cursor * MATCH_WIDTH + m6;
            end
        end
    end

    integer ii;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            avail_bitmap <= {N{1'b1}};
            grp_avail_reg <= {NUM_HG{1'b1}};
            valid_o <= 1'b0; full_o <= 1'b0; slot_o <= 10'd0;
            cursor <= 10'd0; busy <= 1'b0; stage2 <= 1'b0;
            fl_head <= {IDX_W{1'b0}}; fl_tail <= N - 1; fl_count <= N;
            for (ii = 0; ii < N; ii = ii + 1) fl_next[ii] <= (ii == N-1) ? {IDX_W{1'b0}} : (ii + 1);
            for (ii = 0; ii < MATCH_WIDTH; ii = ii + 1) begin
                match_bases[ii] <= 32'h20000000 + (ii << 6);
                match_valid[ii] <= 1'b1;
            end
            p_grp <= 0; p_slice <= 0; p_valid <= 0; p_v3_v <= 0;
        end else begin
            grp_avail_reg <= grp_avail;
            valid_o <= 1'b0; full_o <= 1'b0;
            if (free_en_i && free_slot_i < N) begin
                avail_bitmap[free_slot_i[IDX_W-1:0]] <= 1'b1;
                if (ENGINE_TYPE == 4) begin
                    if (fl_count == 0) begin fl_head <= free_slot_i[IDX_W-1:0]; fl_tail <= free_slot_i[IDX_W-1:0]; end
                    else begin fl_next[fl_tail] <= free_slot_i[IDX_W-1:0]; fl_tail <= free_slot_i[IDX_W-1:0]; end
                    fl_count <= fl_count + 1'b1;
                end
                if (ENGINE_TYPE == 5) begin
                    match_bases[free_slot_i % MATCH_WIDTH] <= query_addr_i;
                    match_valid[free_slot_i % MATCH_WIDTH] <= 1'b1;
                end
            end

            if (!busy) begin
                if (start_i) begin
                    cursor <= 10'd0;
                    stage2 <= 1'b0;
                    if (ENGINE_TYPE == 4) begin
                        if (fl_count == 0) full_o <= 1'b1;
                        else begin
                            slot_o <= fl_head;
                            avail_bitmap[fl_head] <= 1'b0;
                            fl_head <= fl_next[fl_head];
                            fl_count <= fl_count - 1'b1;
                            valid_o <= 1'b1;
                        end
                    end else begin
                        busy <= 1'b1;
                    end
                end
            end else begin
                if (ENGINE_TYPE == 0) begin
                    if (avail_bitmap[cursor[IDX_W-1:0]]) begin
                        slot_o <= cursor; avail_bitmap[cursor[IDX_W-1:0]] <= 1'b0; valid_o <= 1'b1; busy <= 1'b0;
                    end else if (cursor == N - 1) begin
                        full_o <= 1'b1; busy <= 1'b0;
                    end else cursor <= cursor + 10'd1;
                end else if (ENGINE_TYPE == 1) begin
                    if (v2_h) begin
                        slot_o <= v2_i; avail_bitmap[v2_i] <= 1'b0; valid_o <= 1'b1; busy <= 1'b0;
                    end else if (cursor == NUM_PG - 1) begin
                        full_o <= 1'b1; busy <= 1'b0;
                    end else cursor <= cursor + 10'd1;
                end else if (ENGINE_TYPE == 2) begin
                    if (PIPE_STAGE == 0) begin
                        if (v3_h) begin slot_o <= v3_i; avail_bitmap[v3_i] <= 1'b0; valid_o <= 1'b1; end
                        else full_o <= 1'b1;
                        busy <= 1'b0;
                    end else if (!stage2) begin
                        p_v3_v <= v3_sv;
                        for (ii = 0; ii < V3_SUB; ii = ii + 1) p_v3_o[ii] <= v3_so[ii];
                        stage2 <= 1'b1;
                    end else begin
                        if (v3_ph) begin slot_o <= v3_pi; avail_bitmap[v3_pi] <= 1'b0; valid_o <= 1'b1; end
                        else full_o <= 1'b1;
                        busy <= 1'b0; stage2 <= 1'b0;
                    end
                end else if (ENGINE_TYPE == 3) begin
                    if (PIPE_STAGE == 0) begin
                        if (v4_h) begin
                            slot_o <= v4_g * GROUP_SIZE + v4_o;
                            avail_bitmap[v4_g * GROUP_SIZE + v4_o] <= 1'b0;
                            valid_o <= 1'b1;
                        end else full_o <= 1'b1;
                        busy <= 1'b0;
                    end else if (!stage2) begin
                        p_valid <= v4_h; p_grp <= v4_g; p_slice <= v4_sl;
                        stage2 <= 1'b1;
                    end else begin
                        if (p_valid) begin
                            slot_o <= p_grp * GROUP_SIZE + v4_po;
                            avail_bitmap[p_grp * GROUP_SIZE + v4_po] <= 1'b0;
                            valid_o <= 1'b1;
                        end else full_o <= 1'b1;
                        busy <= 1'b0; stage2 <= 1'b0;
                    end
                end else if (ENGINE_TYPE == 5) begin
                    if (v6_h) begin slot_o <= v6_i; valid_o <= 1'b1; busy <= 1'b0; end
                    else if (cursor == ((N + MATCH_WIDTH - 1) / MATCH_WIDTH) - 1) begin full_o <= 1'b1; busy <= 1'b0; end
                    else cursor <= cursor + 10'd1;
                end
            end
        end
    end
endmodule
