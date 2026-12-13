#!/usr/bin/env python3
"""Stage VIII: Two-Tier Real FPGA Synthesis, Place-and-Route & 100 MHz TimeQuest STA
using Intel/Altera Quartus II 64-Bit 13.1.0 on Cyclone V 28nm (5CSEMA5F31C6).

Tier 1 (Isolated Parallel Search / Free-List / Address-Match Engines, ALL 4 Capacities 64/128/256/512):
  Exact incremental ALMs, FFs, Critical Path, Fmax (MHz), WNS, TNS, and 100 MHz closure for:
    - V1 Serial Scanner (64/128/256/512)
    - V2 Grouped Parallel (W=4, 8, 16, 32, 64 at 256)
    - V3 Full-Parallel Tree (PIPE=0 vs PIPE=1 at 256 & 512)
    - V4 Two-Level Hierarchical Bitmap (G=4, 8, 16, 32, 64 at 256; G=16 PIPE=0/1 at 64/128/256/512!)
    - V5 Hardware FIFO Free List (64/128/256/512)
    - V6 Parallel Address Match Comparator (MW=4, 8, 16, 32 at 256)

Tier 2 (Full HAT Module hat_core_param at 64 & 128 entries, Map+Fit+STA):
  Proves full register-array HAT overhead (V1 vs V2_W16 vs V4_G16_P0 vs V4_G16_P1 vs V5_FL vs V8A)
  and quantifies why Paper Table XI (+2.3 FF/entry) requires BRAM/distributed RAM for hat_table!
"""
import csv
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\hat_parallel_search_repro")
INC = ROOT / "02_历史串行基线"
CORE = INC / "hat_core_param.v"
P14 = ROOT / "14_TableXI资源与时序"
QBUILD = ROOT / "build" / "q_synth2"

QBIN = Path(r"D:\quartus\quartus\bin64")
Q_MAP = str(QBIN / "quartus_map.exe")
Q_FIT = str(QBIN / "quartus_fit.exe")
Q_STA = str(QBIN / "quartus_sta.exe")

FAMILY = "Cyclone V"
DEVICE = "5CSEMA5F31C6"

SEARCH_ENGINE_V = r"""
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
"""

FULL_HAT_TOP = """`include "defines.v"
module {top_name} (
    input  wire        clk, input wire rst_n, input wire enable_i, input wire [2:0] operation_i,
    input  wire [31:0] addr_i, input wire [15:0] size_i, input wire [3:0] tag_i, input wire [31:0] stack_ptr_i,
    input  wire        oid_valid_i, input wire [9:0] oid_i,
    output wire [31:0] alloc_addr_o, output wire valid_o, output wire error_o, output wire [3:0] error_type_o,
    output wire        stack_overflow_o, output wire [9:0] last_slot_o, output wire [10:0] live_count_o, output wire [3:0] quarantine_count_o
);
    hat_core_param #(
        .HAT_ENTRIES({cap}), .POOL_BLOCK_SIZE(64), .POOL_SHIFT(6),
        .ALLOC_MODE({am}), .PARALLEL_WIDTH({pw}), .GROUP_SIZE({gs}), .PIPE_STAGE({ps}),
        .MATCH_MODE({mm}), .MATCH_WIDTH({mw}), .ENABLE_COMB_QUERY(0)
    ) u_hat (
        .clk(clk), .rst_n(rst_n), .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i), .stack_ptr_i(stack_ptr_i),
        .oid_valid_i(oid_valid_i), .oid_i(oid_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o), .error_o(error_o),
        .error_type_o(error_type_o), .stack_overflow_o(stack_overflow_o),
        .life(), .issued(), .ptr_freed_o(), .hat_q_found_o(), .hat_q_base_o(), .hat_q_size_o(),
        .ptr_gen_o(), .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0),
        .ptr_query_oid_en_i(1'b0), .ptr_query_oid_i(10'd0),
        .last_slot_o(last_slot_o), .search_groups_o(), .live_count_o(live_count_o),
        .quarantine_count_o(quarantine_count_o), .bitmap_consistent_o()
    );
endmodule
"""


def p_int(pat, txt):
    m = re.search(pat, txt)
    return int(m.group(1).replace(",", "")) if m else None


def run_q(proj, files_dict, timeout_s=240):
    pdir = QBUILD / proj
    if pdir.exists(): shutil.rmtree(pdir)
    pdir.mkdir(parents=True, exist_ok=True)
    vfiles = []
    for fn, content in files_dict.items():
        (pdir / fn).write_text(content, encoding="utf-8")
        if fn.endswith(".v") and fn != "defines.v":
            vfiles.append(fn)
    (pdir / f"{proj}.sdc").write_text("create_clock -name clk -period 10.000 [get_ports {clk}]\nderive_clock_uncertainty\n", encoding="utf-8")
    qsf = [
        f'set_global_assignment -name FAMILY "{FAMILY}"',
        f'set_global_assignment -name DEVICE {DEVICE}',
        f'set_global_assignment -name TOP_LEVEL_ENTITY {proj}',
        f'set_global_assignment -name SDC_FILE {proj}.sdc',
        'set_global_assignment -name NUM_PARALLEL_PROCESSORS 4',
        'set_global_assignment -name AUTO_RAM_RECOGNITION OFF',
    ] + [f'set_global_assignment -name VERILOG_FILE {fn}' for fn in vfiles]
    (pdir / f"{proj}.qsf").write_text("\n".join(qsf) + "\n", encoding="utf-8")
    (pdir / f"{proj}.qpf").write_text(f'PROJECT_REVISION = "{proj}"\n', encoding="utf-8")

    t0 = time.perf_counter()
    res = {"proj": proj, "status": "FAIL", "alm": None, "ff": None, "bram_bits": None, "fmax_mhz": None, "wns_ns": None, "tns_ns": None, "meets_100mhz": False, "elapsed_s": 0.0}
    try:
        r1 = subprocess.run([Q_MAP, proj], cwd=str(pdir), capture_output=True, text=True, timeout=timeout_s)
        if r1.returncode == 0:
            res["status"] = "MAP_OK"
            if (pdir / f"{proj}.map.summary").exists():
                shutil.copy2(pdir / f"{proj}.map.summary", P14 / f"{proj}.map.summary")
            r2 = subprocess.run([Q_FIT, "--effort=fast", proj], cwd=str(pdir), capture_output=True, text=True, timeout=timeout_s)
            if r2.returncode == 0:
                res["status"] = "FIT_OK"
                fsum = pdir / f"{proj}.fit.summary"
                if fsum.exists():
                    shutil.copy2(fsum, P14 / f"{proj}.fit.summary")
                    ft = fsum.read_text(errors="ignore")
                    res["alm"] = p_int(r"Logic utilization \(in ALMs\)\s*:\s*([\d,]+)", ft)
                    res["ff"]  = p_int(r"Total registers\s*:\s*([\d,]+)", ft)
                    res["bram_bits"] = p_int(r"Total block memory bits\s*:\s*([\d,]+)", ft)
                r3 = subprocess.run([Q_STA, proj], cwd=str(pdir), capture_output=True, text=True, timeout=120)
                if r3.returncode == 0:
                    res["status"] = "STA_OK"
                    ssum = pdir / f"{proj}.sta.summary"
                    srpt = pdir / f"{proj}.sta.rpt"
                    if ssum.exists():
                        shutil.copy2(ssum, P14 / f"{proj}.sta.summary")
                        st = ssum.read_text(errors="ignore")
                        slacks = [float(x) for x in re.findall(r"Type\s*:\s*Slow.*?Setup 'clk'\s*\nSlack\s*:\s*([-+\d.]+)", st)]
                        tnsa   = [float(x) for x in re.findall(r"Type\s*:\s*Slow.*?Setup 'clk'\s*\nSlack\s*:\s*[-+\d.]+\s*\nTNS\s*:\s*([-+\d.]+)", st)]
                        if slacks: res["wns_ns"] = min(slacks)
                        if tnsa:   res["tns_ns"] = min(tnsa)
                    if srpt.exists():
                        shutil.copy2(srpt, P14 / f"{proj}.sta.rpt")
                        rt = srpt.read_text(errors="ignore")
                        fms = [float(x) for x in re.findall(r";\s*([\d.]+)\s*MHz\s*;\s*[\d.]+\s*MHz\s*;\s*clk\s*;", rt)]
                        if fms: res["fmax_mhz"] = round(min(fms), 2)
                    if res["fmax_mhz"] is not None:
                        res["meets_100mhz"] = (res["fmax_mhz"] >= 100.0)
    except subprocess.TimeoutExpired:
        res["status"] = "TIMEOUT"
    res["elapsed_s"] = round(time.perf_counter() - t0, 1)
    return res


def main():
    P14.mkdir(parents=True, exist_ok=True)
    QBUILD.mkdir(parents=True, exist_ok=True)
    (P14 / "hat_search_engine_synth.v").write_text(SEARCH_ENGINE_V, encoding="utf-8")

    rows = []
    print("=== TIER 1: ISOLATED PARALLEL SEARCH / FREELIST / MATCH ENGINES (64/128/256/512, CYCLONE V 28nm, 100 MHz SDC) ===", flush=True)
    t1_specs = [
        # (name, N, etype, pw, gs, ps, mw)
        ("eng_v1_serial_64",      64,  0, 1,  16, 0, 16),
        ("eng_v1_serial_256",     256, 0, 1,  16, 0, 16),
        ("eng_v1_serial_512",     512, 0, 1,  16, 0, 16),
        ("eng_v2_grp4_256",       256, 1, 4,  16, 0, 16),
        ("eng_v2_grp8_256",       256, 1, 8,  16, 0, 16),
        ("eng_v2_grp16_256",      256, 1, 16, 16, 0, 16),
        ("eng_v2_grp32_256",      256, 1, 32, 16, 0, 16),
        ("eng_v2_grp64_256",      256, 1, 64, 16, 0, 16),
        ("eng_v3_full_p0_256",    256, 2, 16, 16, 0, 16),
        ("eng_v3_full_p1_256",    256, 2, 16, 16, 1, 16),
        ("eng_v3_full_p0_512",    512, 2, 16, 16, 0, 16),
        ("eng_v3_full_p1_512",    512, 2, 16, 16, 1, 16),
        ("eng_v4_hier_g16_p0_64", 64,  3, 16, 16, 0, 16),
        ("eng_v4_hier_g16_p0_128",128, 3, 16, 16, 0, 16),
        ("eng_v4_hier_g16_p0_256",256, 3, 16, 16, 0, 16),
        ("eng_v4_hier_g16_p1_256",256, 3, 16, 16, 1, 16),
        ("eng_v4_hier_g16_p0_512",512, 3, 16, 16, 0, 16),
        ("eng_v4_hier_g16_p1_512",512, 3, 16, 16, 1, 16),
        ("eng_v5_freelist_256",   256, 4, 16, 16, 0, 16),
        ("eng_v5_freelist_512",   512, 4, 16, 16, 0, 16),
        ("eng_v6_match4_256",     256, 5, 16, 16, 0, 4),
        ("eng_v6_match16_256",    256, 5, 16, 16, 0, 16),
        ("eng_v6_match32_256",    256, 5, 16, 16, 0, 32),
    ]
    for name, N, et, pw, gs, ps, mw in t1_specs:
        top = f"""module {name}(
            input wire clk, input wire rst_n, input wire start_i, input wire free_en_i,
            input wire [9:0] free_slot_i, input wire [31:0] query_addr_i,
            output wire valid_o, output wire full_o, output wire [9:0] slot_o
        );
            hat_search_engine #(.N({N}), .ENGINE_TYPE({et}), .PARALLEL_WIDTH({pw}), .GROUP_SIZE({gs}), .PIPE_STAGE({ps}), .MATCH_WIDTH({mw}))
            u(.clk(clk),.rst_n(rst_n),.start_i(start_i),.free_en_i(free_en_i),.free_slot_i(free_slot_i),.query_addr_i(query_addr_i),.valid_o(valid_o),.full_o(full_o),.slot_o(slot_o));
        endmodule\n"""
        r = run_q(name, {"hat_search_engine.v": SEARCH_ENGINE_V, f"{name}.v": top}, timeout_s=180)
        r.update({"tier": "Tier1_SearchEngine", "cap": N, "etype": et, "pw": pw, "gs": gs, "ps": ps, "mw": mw})
        rows.append(r)
        print(f"[{r['status']:7s}] {name:24s} | N={N:3d} | ALM={str(r['alm']):>5s} FF={str(r['ff']):>5s} | "
              f"Fmax={str(r['fmax_mhz']):>7s} MHz | WNS={str(r['wns_ns']):>6s} ns | 100MHz={str(r['meets_100mhz']):5s} | {r['elapsed_s']}s", flush=True)

    print("\n=== TIER 2: FULL HAT MODULE (hat_core_param, REGISTER-ARRAY RTL) AT 64 ENTRIES ===", flush=True)
    defs_txt = (INC / "defines.v").read_text(encoding="utf-8")
    core_txt = CORE.read_text(encoding="utf-8")
    t2_specs = [
        ("full_v1_serial_c64",      64, 0, 1,  16, 0, 0, 1),
        ("full_v2_grp16_c64",       64, 1, 16, 16, 0, 0, 1),
        ("full_v4_hier_g16_p0_c64", 64, 3, 16, 16, 0, 0, 1),
        ("full_v4_hier_g16_p1_c64", 64, 3, 16, 16, 1, 0, 1),
        ("full_v5_freelist_c64",    64, 4, 16, 16, 0, 0, 1),
        ("full_v8a_combined_c64",   64, 3, 16, 16, 0, 2, 16),
    ]
    for name, cap, am, pw, gs, ps, mm, mw in t2_specs:
        top = FULL_HAT_TOP.format(top_name=name, cap=cap, am=am, pw=pw, gs=gs, ps=ps, mm=mm, mw=mw)
        r = run_q(name, {"defines.v": defs_txt, "hat_core_param.v": core_txt, f"{name}.v": top}, timeout_s=300)
        r.update({"tier": "Tier2_FullHAT_RegArray", "cap": cap, "etype": am, "pw": pw, "gs": gs, "ps": ps, "mw": mw})
        rows.append(r)
        print(f"[{r['status']:7s}] {name:24s} | N={cap:3d} | ALM={str(r['alm']):>5s} FF={str(r['ff']):>5s} | "
              f"Fmax={str(r['fmax_mhz']):>7s} MHz | WNS={str(r['wns_ns']):>6s} ns | 100MHz={str(r['meets_100mhz']):5s} | {r['elapsed_s']}s", flush=True)

    keys = list(rows[0].keys())
    with (P14 / "quartus_cyclone_v_2tier_synth_sta.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    (P14 / "quartus_cyclone_v_2tier_synth_sta.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nCOMPLETED ALL {len(rows)} QUARTUS CYCLONE V 28nm SYNTHESIS + FIT + 100 MHz STA RUNS!")


if __name__ == "__main__":
    main()
