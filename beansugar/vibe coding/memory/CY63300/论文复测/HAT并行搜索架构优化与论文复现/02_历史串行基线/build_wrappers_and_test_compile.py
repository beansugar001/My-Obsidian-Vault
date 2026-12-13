#!/usr/bin/env python3
"""Create dedicated parameterized RTL wrappers for V0-V8 in their respective archive directories
and verify zero-error compilation across HAT_ENTRIES = 64 / 128 / 256 / 512.
"""
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\hat_parallel_search_repro")
REPO_CORE = Path(r"D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core")
IVERILOG = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin\iverilog.exe"
BUILD = ROOT / "build"

WRAPPER_TEMPLATE = """`include "defines.v"

/* {desc} */
module {mod_name} #(
    parameter integer HAT_ENTRIES       = 256,
    parameter integer POOL_BLOCK_SIZE   = 256,
    parameter integer POOL_SHIFT        = 8,
    parameter integer PARALLEL_WIDTH    = {pw},
    parameter integer GROUP_SIZE        = {gs},
    parameter integer PIPE_STAGE        = {ps},
    parameter integer MATCH_WIDTH       = {mw},
    parameter integer ENABLE_COMB_QUERY = {ecq}
)(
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
    output wire [`ADDR_WIDTH-1:0] alloc_addr_o,
    output wire                   valid_o,
    output wire                   error_o,
    output wire [3:0]             error_type_o,
    output wire                   stack_overflow_o,
    output wire                   life,
    output wire [15:0]            issued,
    output wire                   ptr_freed_o,
    output wire                   hat_q_found_o,
    output wire [`ADDR_WIDTH-1:0] hat_q_base_o,
    output wire [`SIZE_WIDTH-1:0] hat_q_size_o,
    output wire [`GEN_WIDTH-1:0]  ptr_gen_o,
    input  wire [`ADDR_WIDTH-1:0] ptr_query_addr_i,
    input  wire                   ptr_query_en_i,
    input  wire                   ptr_query_oid_en_i,
    input  wire [9:0]             ptr_query_oid_i,
    output wire [9:0]             last_slot_o,
    output wire [15:0]            search_groups_o,
    output wire [10:0]            live_count_o,
    output wire [3:0]             quarantine_count_o,
    output wire                   bitmap_consistent_o
);
    hat_core_param #(
        .HAT_ENTRIES(HAT_ENTRIES),
        .POOL_BLOCK_SIZE(POOL_BLOCK_SIZE),
        .POOL_SHIFT(POOL_SHIFT),
        .ALLOC_MODE({am}),
        .PARALLEL_WIDTH(PARALLEL_WIDTH),
        .GROUP_SIZE(GROUP_SIZE),
        .PIPE_STAGE(PIPE_STAGE),
        .MATCH_MODE({mm}),
        .MATCH_WIDTH(MATCH_WIDTH),
        .ENABLE_COMB_QUERY(ENABLE_COMB_QUERY)
    ) u_core (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i), .stack_ptr_i(stack_ptr_i),
        .oid_valid_i(oid_valid_i), .oid_i(oid_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o), .error_o(error_o),
        .error_type_o(error_type_o), .stack_overflow_o(stack_overflow_o),
        .life(life), .issued(issued), .ptr_freed_o(ptr_freed_o),
        .hat_q_found_o(hat_q_found_o), .hat_q_base_o(hat_q_base_o), .hat_q_size_o(hat_q_size_o),
        .ptr_gen_o(ptr_gen_o), .ptr_query_addr_i(ptr_query_addr_i), .ptr_query_en_i(ptr_query_en_i),
        .ptr_query_oid_en_i(ptr_query_oid_en_i), .ptr_query_oid_i(ptr_query_oid_i),
        .last_slot_o(last_slot_o), .search_groups_o(search_groups_o),
        .live_count_o(live_count_o), .quarantine_count_o(quarantine_count_o),
        .bitmap_consistent_o(bitmap_consistent_o)
    );
endmodule
"""

SPECS = [
    ("02_历史串行基线", "hat_v1_serial",           0, 1,  16, 0, 0, 1,  0, "V1: Revised Parameterized Serial HAT Baseline"),
    ("04_分组并行搜索", "hat_v2_grouped_parallel", 1, 16, 16, 0, 0, 1,  0, "V2: Grouped Parallel Search (W=2,4,8,16,32,64)"),
    ("05_全并行搜索",   "hat_v3_full_parallel",    2, 16, 16, 0, 0, 1,  0, "V3: Full-Parallel Tree Priority Encoder (PIPE=0/1)"),
    ("06_分层位图",     "hat_v4_hier_bitmap",      3, 16, 16, 0, 0, 1,  0, "V4: Two-Level Hierarchical Bitmap (G=4,8,16,32,64; PIPE=0/1)"),
    ("07_空闲链表",     "hat_v5_freelist",         4, 16, 16, 0, 0, 1,  0, "V5: Synthesizable Hardware FIFO Free List"),
    ("08_并行地址匹配", "hat_v6_parallel_match",   0, 16, 16, 0, 1, 16, 0, "V6: Parallel Grouped Address Match for hfree/Lookup (MW=4..N)"),
    ("09_对象ID直接索引","hat_v7_direct_oid",      0, 16, 16, 0, 2, 16, 0, "V7: Direct Object-ID (MetaIndex) Indexing + Parallel Fallback"),
    ("10_完整CPU集成",  "hat_v8_combined",         3, 16, 16, 0, 2, 16, 1, "V8: Combined Optimized (V4 HierBitmap + V6 Match16 + V7 OID)"),
]


def main():
    # Copy read-only V0 & defines.v
    v0_dir = ROOT / "02_历史串行基线" / "v0_orig_serial"
    v0_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_CORE / "defines.v", ROOT / "02_历史串行基线" / "defines.v")
    shutil.copy2(REPO_CORE / "defines.v", v0_dir / "defines.v")
    shutil.copy2(REPO_CORE / "mcu_memory_security.v", v0_dir / "mcu_memory_security.v")

    env = os.environ.copy()
    env["PATH"] = r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin;" + env.get("PATH", "")

    core = ROOT / "02_历史串行基线" / "hat_core_param.v"
    inc = ROOT / "02_历史串行基线"

    for folder, mod, am, pw, gs, ps, mm, mw, ecq, desc in SPECS:
        out_v = ROOT / folder / f"{mod}.v"
        out_v.write_text(WRAPPER_TEMPLATE.format(
            desc=desc, mod_name=mod, am=am, pw=pw, gs=gs, ps=ps, mm=mm, mw=mw, ecq=ecq
        ), encoding="utf-8")
        # Quick compile check across all 4 capacities!
        for cap in (64, 128, 256, 512):
            cmd = [
                IVERILOG, "-g2012", "-I", str(inc),
                f"-P{mod}.HAT_ENTRIES={cap}",
                "-o", str(BUILD / f"chk_{mod}_{cap}.vvp"),
                str(core), str(out_v),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, env=env)
            assert r.returncode == 0, f"Compile failed {mod} cap={cap}:\n{r.stderr}"
        print(f"[OK] {mod:26s} compiled cleanly for HAT_ENTRIES = 64 / 128 / 256 / 512")

    # Also compile V0 original untouched RTL
    r0 = subprocess.run([
        IVERILOG, "-g2012", "-I", str(v0_dir),
        "-o", str(BUILD / "chk_v0_orig.vvp"),
        str(v0_dir / "mcu_memory_security.v"),
    ], capture_output=True, text=True, env=env)
    assert r0.returncode == 0, r0.stderr
    print("[OK] v0_orig_serial             compiled cleanly")


if __name__ == "__main__":
    main()
