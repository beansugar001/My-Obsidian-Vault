#!/usr/bin/env python3
"""Phase 2: Build the complete Table IV Full-CPU RTL (tinyriscv + real rib.v + 64KB ram.v +
256-entry/256-pool-block HAT + Rev4 handler + real 8-entry LRU hardware MetaCache + LDMeta +
real hardware security/non-security stall counters + optional mtvec trap handler).
Generates unified patch.diff against read-only Repo_Fanglongrui/rtl/core/.
Zero modifications to Repo_Fanglongrui or any historical archive!
"""
import difflib
import os
import subprocess
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency")
REPO = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui")
RTL_CORE = REPO / "rtl" / "core"
RTL_PERIPHS = REPO / "rtl" / "perips"
RTL_UTILS = REPO / "rtl" / "utils"
TX_FULL = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableX_隔离队列与内存重用复现\整核HAT接入复测_20261213")
OUT_RTL = ROOT / "06_完整CPU集成" / "rtl"

METACACHE_T4_V = r'''`include "defines.v"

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
'''

CONNECT_T4_VH = r'''
// =========================================================================
// Table IV Full-CPU Integration (BASE_MODE vs SEHTAG with 256-entry HAT,
// Rev4 handler / DIRECT option, 8-entry LRU MetaCache, LDMeta, real stall
// counters, and optional mtvec hardware trap handler)
// =========================================================================
`ifdef BASE_MODE
 assign hat_enable    = 1'b0;
 assign hat_operation = 3'b000;
 assign hat_addr      = 32'h0;
 assign hat_size      = 16'h0;
 assign hat_tag       = 4'h0;
 assign hat_query_en  = 1'b0;
 assign freeze        = 1'b0;
 assign reject        = 1'b0;
 assign lifecycle     = 1'b0;
 assign finish_op     = 1'b0;
 assign alloc_ex      = 1'b0;
 assign ldmeta_ex     = 1'b0;
 assign hfailed       = 1'b0;
 assign hresult       = 32'h0;
 wire [31:0] mc_base  = 32'h0;
 assign mc_stall      = 1'b0;
 assign mc_hit        = 1'b0;
 wire   trap_take     = 1'b0;
 wire [31:0] trap_pc_target = 32'h0;
 reg  [31:0] sec_stall_cnt, non_sec_stall_cnt, fault_cnt_r, commit_ls_cnt, ldmeta_cnt;
 wire [31:0] mc_hit_cnt  = 32'h0;
 wire [31:0] mc_miss_cnt = 32'h0;
 wire [15:0] issued = 16'h0;
 wire        life   = 1'b0;
 wire        hat_q_found = 1'b0;
 wire [31:0] hat_q_base  = 32'h0;
 wire [15:0] hat_q_size  = 16'h0;
 wire [31:0] query_target = 32'h0;
 wire        is_ls  = (ie_inst_o[6:0]==7'h03 || ie_inst_o[6:0]==7'h23);
 always @(posedge clk) begin
   if (!rst) begin
     fault_o <= 0; fault_code_o <= 0; fault_pc_o <= 0;
     sec_stall_cnt <= 0; non_sec_stall_cnt <= 0; fault_cnt_r <= 0;
     commit_ls_cnt <= 0; ldmeta_cnt <= 0;
   end else begin
     if (ex_jump_flag_o || rib_hold_flag_i) non_sec_stall_cnt <= non_sec_stall_cnt + 32'd1;
     if (is_ls) commit_ls_cnt <= commit_ls_cnt + 32'd1;
   end
 end
`else
 assign alloc_ex  = (ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==3'd1);
 wire   free_ex   = (ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==3'd2);
 assign ldmeta_ex = (ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==3'd3);
 assign lifecycle = alloc_ex || free_ex;

 reg        pending;
 wire       hdone, life;
 wire [15:0] issued;
 reg  [8:0] init_count;
 wire       ready = (init_count == 9'd256);
 wire       start = rst && ready && lifecycle && !pending;
 assign     finish_op = lifecycle && pending && hdone;

 `ifdef DIRECT
 assign hat_enable    = start;
 assign hat_operation = alloc_ex ? `OP_HALLOC : `OP_HFREE;
 assign hat_addr      = free_ex  ? ie_reg1_rdata_o : 32'h0;
 assign hat_size      = alloc_ex ? ie_reg1_rdata_o[15:0] : 16'h0;
 assign hat_tag       = alloc_ex ? ie_reg2_rdata_o[3:0]  : 4'h0;
 assign hdone         = hat_valid || hat_error;
 assign hfailed       = hat_error;
 assign hresult       = hat_alloc_addr;
 `else
 memory_security_instruction_handler bridge(
   .clk(clk), .rst_n(rst),
   .instruction_i(ie_inst_o), .instruction_valid_i(start),
   .rs1_data_i(ie_reg1_rdata_o), .rs2_data_i(ie_reg2_rdata_o),
   .rs1_tag_i(4'h0), .rs2_tag_i(4'h0),
   .security_enable_o(hat_enable), .security_operation_o(hat_operation),
   .security_addr_o(hat_addr), .security_size_o(hat_size), .security_tag_o(hat_tag),
   .security_valid_i(hat_valid), .security_error_i(hat_error), .security_alloc_addr_i(hat_alloc_addr),
   .result_o(hresult), .result_valid_o(hdone), .exception_o(hfailed)
 );
 `endif

 // Per-register shadow metadata (origin, extent, generation snapshot)
 reg [31:0] has_pid;
 reg [15:0] version [0:31];
 reg [31:0] origin  [0:31];
 reg [15:0] extent  [0:31];
 wire [4:0] source_reg = ie_inst_o[19:15];
 wire [15:0] snap      = version[source_reg];
 wire copy_pid = (ie_inst_o[6:0]==7'h13 && ie_inst_o[14:12]==3'd0 && has_pid[source_reg]);

 // Real 8-entry LRU Hardware MetaCache
 wire        hat_q_found;
 wire [31:0] hat_q_base;
 wire [15:0] hat_q_size;
 wire        mc_refill_done, mc_freed, mc_life;
 wire [31:0] mc_base, mc_hit_cnt, mc_miss_cnt;
 wire [15:0] mc_size, mc_gen;

 wire is_ls = (ie_inst_o[6:0]==7'h03 || ie_inst_o[6:0]==7'h23);
 wire heap_address = (check_addr >= 32'h20000000 && check_addr < 32'h20004000);
 wire checked_access = is_ls && (has_pid[source_reg] || heap_address);
 wire [31:0] query_target = ldmeta_ex ? ie_reg1_rdata_o : check_addr;
 wire mc_access_en = (ldmeta_ex || checked_access) && ready;

 assign hat_query_en = ldmeta_ex || checked_access ||
                       (safety_check_en && (ie_inst_o[6:0]==`INST_WRTAG || ie_inst_o[6:0]==`INST_LDPTR));

 metacache_t4 u_mc_t4 (
   .clk(clk), .rst(rst),
   .en_i(mc_access_en),
   .is_ldmeta_i(ldmeta_ex),
   .query_addr_i(query_target),
   .inv_en_i(finish_op && free_ex && !hfailed),
   .inv_addr_i(ie_reg1_rdata_o),
   .realloc_inv_en_i(finish_op && alloc_ex && !hfailed),
   .realloc_inv_addr_i(hresult),
   .hat_found_i(hat_q_found),
   .hat_base_i(hat_q_base),
   .hat_size_i(hat_q_size),
   .hat_gen_i(hat_ptr_gen),
   .hat_freed_i(hat_ptr_freed),
   .hat_life_i(life),
   .mc_hit_o(mc_hit),
   .mc_stall_o(mc_stall),
   .mc_refill_done_o(mc_refill_done),
   .mc_base_o(mc_base),
   .mc_size_o(mc_size),
   .mc_gen_o(mc_gen),
   .mc_freed_o(mc_freed),
   .mc_life_o(mc_life),
   .mc_hit_cnt_o(mc_hit_cnt),
   .mc_miss_cnt_o(mc_miss_cnt)
 );

 // Freeze pipeline during HAT lifecycle ops OR real 3-cycle MetaCache miss refill
 // Note: on LDMeta, also assert RIB_REQ via rib_ex_req_o (matching seu.v:272 LDBNB 2-cycle bus op)
 assign freeze = (lifecycle && !finish_op) || mc_stall;

 // Effective bounds/UAF/generation validation using real MetaCache + HAT state (Paper Eq. 9)
 wire        eff_freed = mc_hit ? mc_freed : hat_ptr_freed;
 wire        eff_life  = mc_hit ? mc_life  : life;
 wire [15:0] eff_gen   = mc_hit ? mc_gen   : hat_ptr_gen;
 wire        mismatch  = (snap != eff_gen);
 wire [32:0] last_exclusive = {1'b0, check_addr} + (33'd1 << ie_inst_o[13:12]);
 wire        bounds_ok = has_pid[source_reg] &&
                         (check_addr >= origin[source_reg]) &&
                         (last_exclusive <= ({1'b0, origin[source_reg]} + extent[source_reg]));
 wire [3:0]  reason    = !bounds_ok ? `ERR_INVALID_PTR :
                         (eff_freed || !eff_life) ? `ERR_USE_AFTER_FREE :
                         mismatch ? `ERR_GEN_MISMATCH : 4'h0;
 // Only reject once MetaCache refill (if any) has resolved!
 assign reject = checked_access && !mc_stall && (reason != 4'h0);

 // Optional hardware trap entry (mtvec) for Exp 10 (Bounds/UAF) & Exp 5 (double-free)
 // When trap_take fires, hardware writes faulting PC into x30 (t5) so minimal trap handler
 // can execute real RV32I recovery (addi x30, x30, 4; jalr x0, 0(x30)) and return cleanly!
 `ifdef TRAP_HANDLER
 wire fault_now = reject || (finish_op && hfailed);
 wire trap_take = fault_now && (csr_mtvec_val != 32'h0);
 wire [31:0] trap_pc_target = csr_mtvec_val;
 `else
 wire fault_now = reject || (finish_op && hfailed);
 wire trap_take = 1'b0;
 wire [31:0] trap_pc_target = 32'h0;
 `endif

 // Real hardware stall & event counters (strictly separated security vs non-security!)
 reg [31:0] sec_stall_cnt, non_sec_stall_cnt, fault_cnt_r, commit_ls_cnt, ldmeta_cnt;
 reg [1:0]  trap_flush_rem;
 integer jpid;
 always @(posedge clk) begin
   if (!rst) begin
     pending <= 0; init_count <= 0;
     has_pid <= 0;
     for (jpid = 0; jpid < 32; jpid = jpid + 1) begin
       version[jpid] <= 0; origin[jpid] <= 0; extent[jpid] <= 0;
     end
     fault_o <= 0; fault_code_o <= 0; fault_pc_o <= 0;
     sec_stall_cnt <= 0; non_sec_stall_cnt <= 0; fault_cnt_r <= 0;
     commit_ls_cnt <= 0; ldmeta_cnt <= 0; trap_flush_rem <= 0;
   end else begin
     if (!ready) init_count <= init_count + 9'd1;
     if (start) pending <= 1'b1;
     if (finish_op) pending <= 1'b0;

     if (final_reg_we && final_reg_waddr != 5'd0) begin
       if (alloc_ex && finish_op && !hfailed) begin
         has_pid[final_reg_waddr] <= 1'b1;
         version[final_reg_waddr] <= issued;
         origin[final_reg_waddr]  <= hresult;
         extent[final_reg_waddr]  <= ie_reg1_rdata_o[15:0];
       end else if (ldmeta_ex && !mc_stall) begin
         has_pid[final_reg_waddr] <= hat_q_found || mc_hit;
         version[final_reg_waddr] <= mc_gen;
         origin[final_reg_waddr]  <= mc_base;
         extent[final_reg_waddr]  <= mc_size;
       end else if (copy_pid) begin
         has_pid[final_reg_waddr] <= 1'b1;
         version[final_reg_waddr] <= snap;
         origin[final_reg_waddr]  <= origin[source_reg];
         extent[final_reg_waddr]  <= extent[source_reg];
       end else begin
         has_pid[final_reg_waddr] <= 1'b0;
         version[final_reg_waddr] <= 16'h0;
         origin[final_reg_waddr]  <= 32'h0;
         extent[final_reg_waddr]  <= 16'h0;
       end
     end

     fault_o <= fault_now;
     fault_code_o <= reject ? reason : (finish_op && hfailed) ? hat_error_type : 4'h0;
     if (fault_now) begin
       fault_pc_o  <= ie_inst_addr_o;
       fault_cnt_r <= fault_cnt_r + 32'd1;
     end

     // Security pipeline stall counter: counts EVERY real frozen cycle (HAT FSM / MetaCache refill)
     // plus 2 pipeline flush cycles on hardware trap entry (if TRAP_HANDLER enabled)
     if (freeze) begin
       sec_stall_cnt <= sec_stall_cnt + 32'd1;
     end else if (trap_take) begin
       sec_stall_cnt <= sec_stall_cnt + 32'd1;
       trap_flush_rem <= 2'd2;
     end else if (trap_flush_rem != 2'd0) begin
       sec_stall_cnt <= sec_stall_cnt + 32'd1;
       trap_flush_rem <= trap_flush_rem - 2'd1;
     end else if (ex_jump_flag_o || rib_hold_flag_i) begin
       non_sec_stall_cnt <= non_sec_stall_cnt + 32'd1;
     end

     if (is_ls && !freeze && !reject) commit_ls_cnt <= commit_ls_cnt + 32'd1;
     if (ldmeta_ex && !freeze) ldmeta_cnt <= ldmeta_cnt + 32'd1;
   end
 end
`endif
'''


def build_hat_t4():
    """Upgrade verified Table X hat6.v cleanly to 256-bit pool bitmap (POOL_BLOCK_SIZE=64 B -> 16 KB heap)
    and add combinational hat_q_found_o / hat_q_base_o / hat_q_size_o outputs for MetaCache refill!
    """
    src = (TX_FULL / "hat6.v").read_text(encoding="utf-8")
    # 1. Add query outputs for MetaCache refill
    s = src.replace(
        "    output reg life, output reg [15:0] issued, output reg ptr_freed_o,",
        "    output reg life, output reg [15:0] issued, output reg ptr_freed_o,\n"
        "    output reg hat_q_found_o, output reg [`ADDR_WIDTH-1:0] hat_q_base_o, output reg [`SIZE_WIDTH-1:0] hat_q_size_o,",
        1,
    )
    # 2. Expand memory_pool_bitmap 32 -> 256 bits, POOL_BLOCK_SIZE 256 -> 64 B (256*64B = 16KB heap in 0x20000000..0x20003FFF)
    s = s.replace("reg [31:0] memory_pool_bitmap;", "reg [255:0] memory_pool_bitmap;", 1)
    s = s.replace("parameter POOL_BLOCK_SIZE = 16'd256;", "parameter POOL_BLOCK_SIZE = 16'd64;", 1)
    s = s.replace("memory_pool_bitmap = 32'h00000000;", "memory_pool_bitmap = 256'h0;", 1)
    s = s.replace("memory_pool_bitmap <= 32'h00000000;", "memory_pool_bitmap <= 256'h0;", 1)
    s = s.replace("for (i = 0; i < 32; i = i + 1) begin", "for (i = 0; i < 256; i = i + 1) begin", 1)
    s = s.replace("i = 32;", "i = 256;", 1)

    # 3. Export hat_q_found_o / hat_q_base_o / hat_q_size_o in combinational ptr_query_en_i block
    s = s.replace(
        "        ptr_gen_o = 16'h0000;",
        "        ptr_gen_o = 16'h0000;\n"
        "        hat_q_found_o = 1'b0;\n        hat_q_base_o = 32'h0;\n        hat_q_size_o = 16'h0;",
        1,
    )
    s = s.replace(
        "                    ptr_gen_o = ptr_alloc_count[i];",
        "                    ptr_gen_o = ptr_alloc_count[i];\n"
        "                    hat_q_found_o = 1'b1;\n"
        "                    hat_q_base_o  = hat_table[i][57:26];\n"
        "                    hat_q_size_o  = hat_table[i][25:10];",
        1,
    )
    assert "reg [255:0] memory_pool_bitmap;" in s and "hat_q_found_o = 1'b0;" in s and "hat_q_found_o = 1'b1;" in s, "hat_t4 patching failed!"
    return s


def main():
    OUT_RTL.mkdir(parents=True, exist_ok=True)
    delta = []

    # Write new metacache_t4.v
    (OUT_RTL / "metacache_t4.v").write_text(METACACHE_T4_V, encoding="utf-8")

    # Copy & patch base RTL files from read-only Repo_Fanglongrui
    base_files = list(sorted(RTL_CORE.glob("*.v"))) + [RTL_UTILS / "gen_dff.v", RTL_PERIPHS / "ram.v"]
    for src_p in base_files:
        orig = src_p.read_text(encoding="utf-8", errors="ignore")
        s = orig
        name = src_p.name

        if name == "mcu_memory_security.v":
            s = build_hat_t4()
        elif name == "memory_security_instruction_handler.v":
            s = (TX_FULL / "rev4.v").read_text(encoding="utf-8")
        elif name == "ram.v":
            # Expand RAM depth to 16,384 words (64 KB matching CY63300 SRAM)
            s = s.replace("reg[`MemBus] _ram[0:`MemNum - 1];", "reg[`MemBus] _ram[0:16383];")
            s = s.replace("reg[`ExtTagBus] _ram_tag[0:`MemNum - 1];", "reg[`ExtTagBus] _ram_tag[0:16383];")
            s = s.replace("addr_i[31:2]", "addr_i[15:2]")
            s = s.replace("for (i = 0; i < `MemNum; i = i + 1)", "for (i = 0; i < 16384; i = i + 1)")
        elif name == "gen_dff.v":
            s += (
                "\nmodule held_dff #(parameter DW=32)(input clk,rst,freeze,flush,input [DW-1:0] def_val,din,output reg [DW-1:0] qout);\n"
                " always @(posedge clk)\n"
                "  if(!rst) qout <= def_val;\n"
                "  else if(!freeze) qout <= flush ? def_val : din;\n"
                "endmodule\n"
            )
        elif name in ("if_id.v", "id_ex.v"):
            s = s.replace("input wire clk,", "input wire clk, input wire freeze,")
            s = s.replace("gen_pipe_dff #", "held_dff #")
            s = s.replace("(clk, rst, hold_en,", "(clk, rst, freeze, hold_en,")
        elif name == "id.v":
            s = s.replace(
                "        case (opcode)",
                "        case (opcode)\n"
                "            7'h0b: begin\n"
                "                reg1_raddr_o = rs1; reg2_raddr_o = rs2;\n"
                "                reg_we_o = 1'b0; reg_waddr_o = rd;\n"
                "            end",
                1,
            )
        elif name == "tinyriscv.v":
            # Expose fault outputs and wire full-CPU Table IV integration cleanly
            s = s.replace(
                "module tinyriscv(",
                "module tinyriscv(\n    output reg fault_o, output reg [3:0] fault_code_o, output reg [31:0] fault_pc_o,",
                1,
            )
            s = s.replace(".mem_rdata_i(rib_ex_data_i)", ".mem_rdata_i(reject ? 32'h0 : rib_ex_data_i)")
            s = s.replace(
                "wire hat_enable;",
                "wire freeze, reject, lifecycle, finish_op, alloc_ex, ldmeta_ex, hfailed, mc_stall, mc_hit;\n"
                "    wire [31:0] hresult;\n"
                "    wire [31:0] csr_mtvec_val = csr_clint_csr_mtvec;\n"
                "    wire hat_enable;",
                1,
            )
            for inst in ("u_if_id", "u_id_ex"):
                s = s.replace(inst + "(", inst + "(.freeze(freeze),")
            # Hold PC during freeze OR trap jump
            s = s.replace(".hold_flag_i(ctrl_hold_flag_o)", ".hold_flag_i(freeze ? `Hold_Pc : ctrl_hold_flag_o)", 1)
            # Wire trap_take into ctrl jump override (when TRAP_HANDLER is defined)
            s = s.replace(
                ".jump_flag_i(ex_jump_flag_o),",
                ".jump_flag_i(ex_jump_flag_o || trap_take),",
                1,
            )
            s = s.replace(
                ".jump_addr_i(ex_jump_addr_o),",
                ".jump_addr_i(trap_take ? trap_pc_target : ex_jump_addr_o),",
                1,
            )
            # Gate memory requests: suppress on reject/lifecycle/mc_stall; assert RIB_REQ on LDMeta (matching seu.v:272!)
            s = s.replace(
                "assign rib_ex_req_o = ",
                "assign rib_ex_req_o = (reject || lifecycle || mc_stall) ? 1'b0 : ldmeta_ex ? 1'b1 : ",
                1,
            )
            for sig in ("rib_ex_we_o", "rib_ex_tag_we_o", "tag_we_o"):
                s = s.replace(
                    "assign " + sig + " = ",
                    "assign " + sig + " = (reject || lifecycle || mc_stall || ldmeta_ex) ? 1'b0 : ",
                    1,
                )
            # Gate register writeback for halloc, LDMeta, trap_take (saves fault PC to x30), and reject
            s = s.replace(
                "assign final_reg_we = ",
                "assign final_reg_we = trap_take ? 1'b1 : (reject || mc_stall) ? 1'b0 : lifecycle ? (finish_op && alloc_ex && !hfailed) : ldmeta_ex ? 1'b1 : ",
                1,
            )
            s = s.replace(
                "assign final_reg_waddr = ",
                "assign final_reg_waddr = trap_take ? 5'd30 : (lifecycle || ldmeta_ex) ? ie_inst_o[11:7] : ",
                1,
            )
            s = s.replace(
                "assign final_reg_wdata = ",
                "assign final_reg_wdata = trap_take ? ie_inst_addr_o : lifecycle ? hresult : ldmeta_ex ? mc_base : ",
                1,
            )
            # Insert CONNECT_T4_VH and hook up u_hat
            s = s.replace(
                "    mcu_memory_security u_hat(",
                CONNECT_T4_VH + "\n    mcu_memory_security u_hat(\n"
                "        .issued(issued), .life(life),\n"
                "        .hat_q_found_o(hat_q_found), .hat_q_base_o(hat_q_base), .hat_q_size_o(hat_q_size),",
                1,
            )
            s = s.replace(".ptr_query_addr_i(check_addr),", ".ptr_query_addr_i(query_target),", 1)
            # Remove the old hardcoded hat_enable=0 tail
            s = s[: s.index("    assign hat_query_en =")] + "endmodule\n"

        (OUT_RTL / name).write_text(s, encoding="utf-8")
        if s != orig:
            delta.extend(difflib.unified_diff(orig.splitlines(True), s.splitlines(True), f"orig/{name}", f"table_iv/{name}"))

    (ROOT / "06_完整CPU集成" / "table_iv_cpu.patch.diff").write_text("".join(delta), encoding="utf-8")
    print(f"Built Table IV Full-CPU RTL in {OUT_RTL} ({len(list(OUT_RTL.glob('*.v')))} Verilog files + patch.diff).")


if __name__ == "__main__":
    main()
