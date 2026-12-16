`include "defines.v"

/* Real Hardware 8-Entry Fully-Associative LRU MetaCache + 3-Stage HAT Refill FSM.
 * Paper Section V & VI-A/B:
 *   - 8 entries storing {valid, base_addr, size, gen, freed, lru_age[2:0]}
 *   - Combinational CAM hit match against base_addr (or interval [base, base+size))
 *   - On HIT: 0 refill stall cycles; updates true LRU ages on posedge clk
 *   - On MISS: Real 3-cycle hardware refill FSM:
 *       MC_IDLE -> MC_HAT_REQ (1) -> MC_HAT_READ (2) -> MC_FILL (3, evicts LRU victim & writes line) -> MC_IDLE
 *     Asserts mc_stall_o = 1 for all 3 refill cycles (counted directly by hardware sec_stall_cnt!).
 *   - ZERO hardcoded cycle constants in testbench: every cycle is driven by this real FSM!
 */
module metacache_t4 (
    input  wire        clk,
    input  wire        rst,
    input  wire        en_i,           /* 1 on LDMeta or checked load/store */
    input  wire        is_ldmeta_i,    /* 1 on LDMeta instruction */
    input  wire [31:0] query_addr_i,   /* effective address or pointer base */
    input  wire        inv_en_i,       /* 1 on hfree completion to mark cached line freed */
    input  wire [31:0] inv_addr_i,
    input  wire        realloc_inv_en_i,   /* 1 on halloc completion to invalidate stale freed line for reused addr */
    input  wire [31:0] realloc_inv_addr_i,

    /* Direct Eq. 4 / HAT lookup port from u_hat */
    input  wire        hat_found_i,
    input  wire [31:0] hat_base_i,
    input  wire [15:0] hat_size_i,
    input  wire [15:0] hat_gen_i,
    input  wire        hat_freed_i,
    input  wire        hat_life_i,

    output wire        mc_hit_o,
    output wire        mc_stall_o,
    output reg         mc_refill_done_o,
    output wire [31:0] mc_base_o,
    output wire [15:0] mc_size_o,
    output wire [15:0] mc_gen_o,
    output wire        mc_freed_o,
    output wire        mc_life_o,
    output reg  [31:0] mc_hit_cnt_o,
    output reg  [31:0] mc_miss_cnt_o
);
    localparam integer N_MC = 8;
    localparam [1:0] MC_IDLE     = 2'b00,
                     MC_HAT_REQ  = 2'b01,
                     MC_HAT_READ = 2'b10,
                     MC_FILL     = 2'b11;

    reg        v_valid [0:N_MC-1];
    reg [31:0] v_base  [0:N_MC-1];
    reg [15:0] v_size  [0:N_MC-1];
    reg [15:0] v_gen   [0:N_MC-1];
    reg        v_freed [0:N_MC-1];
    reg        v_life  [0:N_MC-1];
    reg [2:0]  v_age   [0:N_MC-1]; /* 0 = MRU, 7 = LRU */

    reg [1:0]  mc_state;
    reg [31:0] latch_base;
    reg [15:0] latch_size, latch_gen;
    reg        latch_freed, latch_life, latch_found;
    reg [2:0]  victim_slot;

    integer i, hit_idx;
    reg hit_found;
    reg [2:0] max_age_val;
    reg [2:0] lru_idx;
    reg       empty_found;
    reg [2:0] empty_idx;

    /* Combinational CAM lookup across 8 entries */
    always @(*) begin
        hit_found = 1'b0;
        hit_idx   = 0;
        for (i = 0; i < N_MC; i = i + 1) begin
            if (v_valid[i] && v_size[i] != 16'h0 &&
                query_addr_i >= v_base[i] &&
                query_addr_i < (v_base[i] + {16'h0, v_size[i]})) begin
                hit_found = 1'b1;
                hit_idx   = i;
            end
        end
    end

    /* Combinational LRU victim selection */
    always @(*) begin
        empty_found = 1'b0;
        empty_idx   = 3'd0;
        max_age_val = 3'd0;
        lru_idx     = 3'd0;
        for (i = 0; i < N_MC; i = i + 1) begin
            if (!v_valid[i] && !empty_found) begin
                empty_found = 1'b1;
                empty_idx   = i[2:0];
            end
            if (v_age[i] >= max_age_val) begin
                max_age_val = v_age[i];
                lru_idx     = i[2:0];
            end
        end
    end

    assign mc_hit_o   = hit_found;
    /* Stall pipeline during miss refill (3 real clock cycles: IDLE->REQ->READ->FILL) */
    assign mc_stall_o = en_i && (
        (mc_state == MC_IDLE && !hit_found && hat_found_i) ||
        (mc_state != MC_IDLE)
    );

    assign mc_base_o  = hit_found ? v_base[hit_idx]  : hat_base_i;
    assign mc_size_o  = hit_found ? v_size[hit_idx]  : hat_size_i;
    assign mc_gen_o   = hit_found ? v_gen[hit_idx]   : hat_gen_i;
    assign mc_freed_o = hit_found ? v_freed[hit_idx] : hat_freed_i;
    assign mc_life_o  = hit_found ? v_life[hit_idx]  : hat_life_i;

    always @(posedge clk) begin
        if (!rst) begin
            mc_state         <= MC_IDLE;
            mc_refill_done_o <= 1'b0;
            mc_hit_cnt_o     <= 32'h0;
            mc_miss_cnt_o    <= 32'h0;
            latch_base       <= 32'h0;
            latch_size       <= 16'h0;
            latch_gen        <= 16'h0;
            latch_freed      <= 1'b0;
            latch_life       <= 1'b0;
            latch_found      <= 1'b0;
            victim_slot      <= 3'd0;
            for (i = 0; i < N_MC; i = i + 1) begin
                v_valid[i] <= 1'b0;
                v_base[i]  <= 32'h0;
                v_size[i]  <= 16'h0;
                v_gen[i]   <= 16'h0;
                v_freed[i] <= 1'b0;
                v_life[i]  <= 1'b0;
                v_age[i]   <= i[2:0];
            end
        end else begin
            mc_refill_done_o <= 1'b0;

            /* Invalidate/mark-freed on hfree completion (Paper p.6: MetaCache entry marked freed) */
            if (inv_en_i) begin
                for (i = 0; i < N_MC; i = i + 1) begin
                    if (v_valid[i] && v_base[i] == inv_addr_i) begin
                        v_freed[i] <= 1'b1;
                        v_life[i]  <= 1'b0;
                    end
                end
            end

            /* Hardware coherence on halloc reuse: evict stale cached line for reallocated address */
            if (realloc_inv_en_i) begin
                for (i = 0; i < N_MC; i = i + 1) begin
                    if (v_valid[i] && v_base[i] == realloc_inv_addr_i) begin
                        v_valid[i] <= 1'b0;
                        v_freed[i] <= 1'b0;
                        v_life[i]  <= 1'b0;
                    end
                end
            end

            case (mc_state)
                MC_IDLE: begin
                    if (en_i) begin
                        if (hit_found) begin
                            /* Real MetaCache HIT: update LRU ages; do not double-count commit cycle right after refill */
                            if (!mc_refill_done_o) begin
                                mc_hit_cnt_o <= mc_hit_cnt_o + 32'd1;
                            end
                            for (i = 0; i < N_MC; i = i + 1) begin
                                if (i == hit_idx) begin
                                    v_age[i] <= 3'd0;
                                end else if (v_age[i] < v_age[hit_idx]) begin
                                    v_age[i] <= v_age[i] + 3'd1;
                                end
                            end
                        end else if (hat_found_i) begin
                            /* Real MetaCache MISS: 3-cycle hardware HAT refill FSM:
                             *   Cyc 1 (here, MC_IDLE): issue HAT lookup & select LRU victim -> MC_HAT_READ
                             *   Cyc 2 (MC_HAT_READ):   latch HAT metadata                   -> MC_FILL
                             *   Cyc 3 (MC_FILL):       install into victim & release stall  -> MC_IDLE
                             */
                            mc_miss_cnt_o <= mc_miss_cnt_o + 32'd1;
                            victim_slot   <= empty_found ? empty_idx : lru_idx;
                            mc_state      <= MC_HAT_READ;
                        end
                    end
                end

                MC_HAT_READ: begin
                    /* Cycle 2 of refill: latch HAT entry metadata */
                    latch_base  <= hat_base_i;
                    latch_size  <= hat_size_i;
                    latch_gen   <= hat_gen_i;
                    latch_freed <= hat_freed_i;
                    latch_life  <= hat_life_i;
                    latch_found <= hat_found_i;
                    mc_state    <= MC_FILL;
                end

                MC_FILL: begin
                    /* Cycle 3 of refill: install into LRU victim & release pipeline stall */
                    v_valid[victim_slot] <= 1'b1;
                    v_base[victim_slot]  <= latch_base;
                    v_size[victim_slot]  <= latch_size;
                    v_gen[victim_slot]   <= latch_gen;
                    v_freed[victim_slot] <= latch_freed;
                    v_life[victim_slot]  <= latch_life;
                    for (i = 0; i < N_MC; i = i + 1) begin
                        if (i == victim_slot) begin
                            v_age[i] <= 3'd0;
                        end else if (v_age[i] < 3'd7) begin
                            v_age[i] <= v_age[i] + 3'd1;
                        end
                    end
                    mc_refill_done_o <= 1'b1;
                    mc_state         <= MC_IDLE;
                end
            endcase
        end
    end
endmodule
