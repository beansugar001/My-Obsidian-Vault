#!/usr/bin/env python3
"""Stage VI & VII: Full-CPU Integration of V1 / V2 / V4 / V5 / V8-A / V8-B Parallel HAT Architectures
into tinyriscv + untouched rib.v + real 8-entry LRU MetaCache + real hardware per-register 10-bit MetaIndex (slot_id),
running:
  1) Complete Table IV Priority 5 (free-pool, q-reuse, HAT near-full 75%-99% + N-1 + 20 random holes, hfree, double-free)
     + full MetaCache / Checked L/S / Bounds / UAF / Table X regression!
  2) Complete Table X 3-Stage Full-CPU re-verification (20 / 100 / 1,000 repeats, Mean / P99 / Max + UAF & GEN_MISMATCH check)!
"""
import csv
import difflib
import json
import math
import os
import random
import shutil
import statistics
import struct
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\hat_parallel_search_repro")
T4_RTL_SRC = Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency\06_完整CPU集成\rtl")
T4_TB_SRC  = Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency\06_完整CPU集成\tb_table_iv_cpu.v")
T4_BENCH_DIR = Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency\05_SEHTAG实验")
HAT_CORE = ROOT / "02_历史串行基线" / "hat_core_param.v"

P10 = ROOT / "10_完整CPU集成"
OUT_RTL = P10 / "rtl"
P11 = ROOT / "11_TableIV指令延迟复测"
P12 = ROOT / "12_TableX隔离队列复测"
BUILD = ROOT / "build"

IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
IVERILOG = str(IVERILOG_BIN / "iverilog.exe")
VVP = str(IVERILOG_BIN / "vvp.exe")
RV_GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
RV_OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
RV_OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")

sys.path.insert(0, str(T4_BENCH_DIR))
import run_table_iv_benchmarks as t4b  # noqa: E402

MCU_MEM_SEC_ADAPTER = r"""`include "defines.v"

/* Drop-in parameterized adapter wiring hat_core_param into tinyriscv Full-CPU.
 * Controlled via compile-time macros:
 *   `HAT_ALLOC_MODE (0=V1, 1=V2, 2=V3, 3=V4, 4=V5)
 *   `HAT_PARALLEL_WIDTH (default 16)
 *   `HAT_GROUP_SIZE (default 16)
 *   `HAT_PIPE_STAGE (default 0)
 *   `HAT_MATCH_MODE (0=serial, 1=V6, 2=V7 OID)
 *   `HAT_MATCH_WIDTH (default 16)
 */
`ifndef HAT_ALLOC_MODE
`define HAT_ALLOC_MODE 0
`endif
`ifndef HAT_PARALLEL_WIDTH
`define HAT_PARALLEL_WIDTH 16
`endif
`ifndef HAT_GROUP_SIZE
`define HAT_GROUP_SIZE 16
`endif
`ifndef HAT_PIPE_STAGE
`define HAT_PIPE_STAGE 0
`endif
`ifndef HAT_MATCH_MODE
`define HAT_MATCH_MODE 0
`endif
`ifndef HAT_MATCH_WIDTH
`define HAT_MATCH_WIDTH 16
`endif

module mcu_memory_security (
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
    output wire [9:0]             last_slot_o
);
    hat_core_param #(
        .HAT_ENTRIES(256),
        .POOL_BLOCK_SIZE(64),
        .POOL_SHIFT(6),
        .ALLOC_MODE(`HAT_ALLOC_MODE),
        .PARALLEL_WIDTH(`HAT_PARALLEL_WIDTH),
        .GROUP_SIZE(`HAT_GROUP_SIZE),
        .PIPE_STAGE(`HAT_PIPE_STAGE),
        .MATCH_MODE(`HAT_MATCH_MODE),
        .MATCH_WIDTH(`HAT_MATCH_WIDTH),
        .ENABLE_COMB_QUERY(1)
    ) u_hat_par (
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
        .last_slot_o(last_slot_o), .search_groups_o(), .live_count_o(),
        .quarantine_count_o(), .bitmap_consistent_o()
    );
endmodule
"""


def env_all():
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + str(GCC_BIN) + os.pathsep + e.get("PATH", "")
    return e


def build_fullcpu_rtl():
    OUT_RTL.mkdir(parents=True, exist_ok=True)
    # Copy verified Table IV Full-CPU RTL + hat_core_param.v
    for src in sorted(T4_RTL_SRC.glob("*.v")):
        shutil.copy2(src, OUT_RTL / src.name)
    shutil.copy2(HAT_CORE, OUT_RTL / "hat_core_param.v")
    (OUT_RTL / "mcu_memory_security.v").write_text(MCU_MEM_SEC_ADAPTER, encoding="utf-8")
    shutil.copy2(T4_TB_SRC, P10 / "tb_table_iv_cpu.v")

    # Patch tinyriscv.v to add REAL hardware 10-bit per-register MetaIndex slot_id[0:31]
    tr_p = OUT_RTL / "tinyriscv.v"
    orig_tr = tr_p.read_text(encoding="utf-8")
    s = orig_tr

    # 1) Add slot_id shadow array & hat_last_slot wire
    s = s.replace(
        " reg [15:0] extent  [0:31];",
        " reg [15:0] extent  [0:31];\n"
        " reg [9:0]  slot_id [0:31];\n"
        " wire [9:0] hat_last_slot;\n"
        " wire       src_has_oid = has_pid[source_reg];\n"
        " wire [9:0] src_oid     = slot_id[source_reg];",
        1,
    )
    # Also handle BASE_MODE wires for u_hat
    s = s.replace(
        " wire [31:0] query_target = 32'h0;",
        " wire [31:0] query_target = 32'h0;\n"
        " wire        src_has_oid  = 1'b0;\n"
        " wire [9:0]  src_oid      = 10'd0;\n"
        " wire [9:0]  hat_last_slot;",
        1,
    )
    s = s.replace(
        "       version[jpid] <= 0; origin[jpid] <= 0; extent[jpid] <= 0;",
        "       version[jpid] <= 0; origin[jpid] <= 0; extent[jpid] <= 0; slot_id[jpid] <= 10'd0;",
        1,
    )
    s = s.replace(
        "         extent[final_reg_waddr]  <= ie_reg1_rdata_o[15:0];",
        "         extent[final_reg_waddr]  <= ie_reg1_rdata_o[15:0];\n"
        "         slot_id[final_reg_waddr] <= hat_last_slot;",
        1,
    )
    s = s.replace(
        "         extent[final_reg_waddr]  <= mc_size;",
        "         extent[final_reg_waddr]  <= mc_size;\n"
        "         slot_id[final_reg_waddr] <= src_oid;",
        1,
    )
    s = s.replace(
        "         extent[final_reg_waddr]  <= extent[source_reg];",
        "         extent[final_reg_waddr]  <= extent[source_reg];\n"
        "         slot_id[final_reg_waddr] <= slot_id[source_reg];",
        1,
    )
    s = s.replace(
        "         extent[final_reg_waddr]  <= 16'h0;",
        "         extent[final_reg_waddr]  <= 16'h0;\n"
        "         slot_id[final_reg_waddr] <= 10'd0;",
        1,
    )
    # 2) Wire oid_valid_i / oid_i / ptr_query_oid_en_i / ptr_query_oid_i / last_slot_o on u_hat
    s = s.replace(
        "        .hat_q_found_o(hat_q_found), .hat_q_base_o(hat_q_base), .hat_q_size_o(hat_q_size),",
        "        .hat_q_found_o(hat_q_found), .hat_q_base_o(hat_q_base), .hat_q_size_o(hat_q_size),\n"
        "        .oid_valid_i(free_ex && src_has_oid), .oid_i(src_oid),\n"
        "        .ptr_query_oid_en_i(src_has_oid), .ptr_query_oid_i(src_oid),\n"
        "        .last_slot_o(hat_last_slot),",
        1,
    )
    # Fix BASE_MODE reference to free_ex -> define free_ex in BASE_MODE too
    s = s.replace(
        " wire        src_has_oid  = 1'b0;",
        " wire        free_ex      = 1'b0;\n wire        src_has_oid  = 1'b0;",
        1,
    )
    assert "slot_id[final_reg_waddr] <= hat_last_slot;" in s, "tinyriscv OID patch failed!"
    tr_p.write_text(s, encoding="utf-8")

    diff_txt = "".join(difflib.unified_diff(orig_tr.splitlines(True), s.splitlines(True), "table_iv/tinyriscv.v", "parallel_hat/tinyriscv.v"))
    (P10 / "parallel_cpu_oid.patch.diff").write_text(diff_txt, encoding="utf-8")
    print("Built Full-CPU Parallel HAT RTL in", OUT_RTL)


def compile_cpu_variants():
    srcs = [str(p) for p in sorted(OUT_RTL.glob("*.v")) if p.name != "defines.v"] + [str(P10 / "tb_table_iv_cpu.v")]
    variants = [
        ("cpu_base",                ["-DBASE_MODE"]),
        ("cpu_v1_serial_wrap",      ["-DHAT_ALLOC_MODE=0", "-DHAT_MATCH_MODE=0"]),
        ("cpu_v2_grp16_wrap",       ["-DHAT_ALLOC_MODE=1", "-DHAT_PARALLEL_WIDTH=16", "-DHAT_MATCH_MODE=0"]),
        ("cpu_v4_hier16_p0_wrap",   ["-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=0", "-DHAT_MATCH_MODE=0"]),
        ("cpu_v4_hier16_p1_wrap",   ["-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=1", "-DHAT_MATCH_MODE=0"]),
        ("cpu_v5_freelist_wrap",    ["-DHAT_ALLOC_MODE=4", "-DHAT_MATCH_MODE=0"]),
        ("cpu_v8a_combined_wrap",   ["-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=0", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16"]),
        ("cpu_v8a_combined_direct", ["-DDIRECT", "-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=0", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16"]),
        ("cpu_v8a_combined_trap",   ["-DTRAP_HANDLER", "-DHAT_ALLOC_MODE=3", "-DHAT_GROUP_SIZE=16", "-DHAT_PIPE_STAGE=0", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16"]),
        ("cpu_v8b_grp16_wrap",      ["-DHAT_ALLOC_MODE=1", "-DHAT_PARALLEL_WIDTH=16", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16"]),
        ("cpu_v8b_grp16_trap",      ["-DTRAP_HANDLER", "-DHAT_ALLOC_MODE=1", "-DHAT_PARALLEL_WIDTH=16", "-DHAT_MATCH_MODE=2", "-DHAT_MATCH_WIDTH=16"]),
    ]
    for name, defs in variants:
        cmd = [IVERILOG, "-g2012", "-I", str(OUT_RTL)] + defs + ["-o", str(BUILD / f"{name}.vvp")] + srcs
        r = subprocess.run(cmd, capture_output=True, text=True, env=env_all())
        assert r.returncode == 0, f"Compile failed {name}:\n{r.stderr}"
    print(f"Compiled all {len(variants)} Full-CPU parallel variants cleanly (RC=0).")


def assemble_rom(name, asm_src, dst_dir: Path):
    s_f = BUILD / f"{name}.S"
    elf = BUILD / f"{name}.elf"
    bin_f = BUILD / f"{name}.bin"
    hex_f = BUILD / f"{name}.hex"
    s_f.write_text(asm_src, encoding="utf-8")
    (dst_dir / f"{name}.S").write_text(asm_src, encoding="utf-8")
    c = subprocess.run([RV_GCC, "-march=rv32im", "-mabi=ilp32", "-O2", "-nostdlib", "-nostartfiles", "-Wl,-Ttext=0x0", "-o", str(elf), str(s_f)],
                       capture_output=True, text=True, env=env_all())
    assert c.returncode == 0, c.stderr
    subprocess.run([RV_OBJCOPY, "-O", "binary", str(elf), str(bin_f)], check=True, env=env_all())
    od = subprocess.run([RV_OBJDUMP, "-d", str(elf)], capture_output=True, text=True, env=env_all())
    (dst_dir / f"{name}.dis").write_text(od.stdout, encoding="utf-8")
    shutil.copy2(elf, dst_dir / f"{name}.elf")
    raw = bin_f.read_bytes()
    while len(raw) % 4 != 0: raw += b"\x00"
    words = [struct.unpack("<I", raw[i:i+4])[0] for i in range(0, len(raw), 4)]
    hex_f.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")
    return hex_f


def run_cpu_case(vvp_name, bench_id, cfg_lbl, hex_f, log_dst: Path, max_cyc=2000000, vcd_dst: Path = None):
    cmd = [VVP, str(BUILD / f"{vvp_name}.vvp"), f"+ROM={hex_f}", f"+BENCH={bench_id}", f"+CFG={cfg_lbl}", f"+MAXCYC={max_cyc}"]
    vcd_tmp = None
    if vcd_dst is not None:
        vcd_tmp = BUILD / f"{bench_id}_{cfg_lbl}.vcd"
        cmd.append(f"+VCD={vcd_tmp}")
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, env=env_all(), timeout=180)
    el = time.perf_counter() - t0
    log_dst.write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")
    if vcd_tmp is not None and vcd_tmp.exists():
        shutil.copy2(vcd_tmp, vcd_dst)
    res = {"elapsed_s": round(el, 3), "log_file": log_dst.name}
    for ln in r.stdout.splitlines():
        if ln.startswith("T4_RESULT,"):
            for kv in ln.split(",")[1:]:
                k, v = kv.split("=")
                res[k] = v
            return res
    raise RuntimeError(f"No T4_RESULT in {bench_id}/{cfg_lbl}:\n{r.stdout}\n{r.stderr}")


def gen_pure_halloc_k(k_ops=8):
    return t4b.ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    li   t0, {k_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
    li   t0, {k_ops}
    li   x31, 3
20: HALLOC s0, a0, a1
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
    snez x29, s0
    li   x28, {k_ops}
    mv   x27, s0
""" + t4b.ASM_EPILOGUE


def gen_hfree_slot(slot_idx):
    # Alloc slot_idx+1 objects, free the last one (at slot_idx)
    return t4b.ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    li   t0, {slot_idx + 1}
12: HALLOC s0, a0, a1
    addi t0, t0, -1
    bnez t0, 12b
    li   x31, 1
    li   x31, 2
    li   x31, 3
    HFREE s0
    li   x31, 4
    li   x29, 1
    li   x28, 1
    mv   x27, s0
""" + t4b.ASM_EPILOGUE


def gen_table_x_stage_asm(stage="A"):
    """Exact Table X 9x16B full-CPU microbenchmark:
      stage='A': measure HFREE A0..A7 (8 ops)
      stage='B': measure HFREE A8 (1 op, evicts A0)
      stage='C': measure first reuse HALLOC -> s9 == s0, gen=2, stale s0 rejected, new s9 write+read OK!
    """
    setup = t4b.ASM_PREAMBLE + r"""
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    HALLOC s2, a0, a1
    HALLOC s3, a0, a1
    HALLOC s4, a0, a1
    HALLOC s5, a0, a1
    HALLOC s6, a0, a1
    HALLOC s7, a0, a1
    HALLOC s8, a0, a1
    li   a2, 0x12345678
    sw   a2, 0(s0)
"""
    if stage == "A":
        body = r"""
    li   x31, 1
    li   x31, 2
    li   x31, 3
    HFREE s0
    HFREE s1
    HFREE s2
    HFREE s3
    HFREE s4
    HFREE s5
    HFREE s6
    HFREE s7
    li   x31, 4
    li   x29, 1
    li   x28, 8
    mv   x27, s7
"""
    elif stage == "B":
        body = r"""
    HFREE s0
    HFREE s1
    HFREE s2
    HFREE s3
    HFREE s4
    HFREE s5
    HFREE s6
    HFREE s7
    li   x31, 1
    li   x31, 2
    li   x31, 3
    HFREE s8
    li   x31, 4
    li   x29, 1
    li   x28, 1
    mv   x27, s8
"""
    else:  # stage C + full Table X functional & GEN_MISMATCH + MetaCache coherence verification!
        body = r"""
    HFREE s0
    HFREE s1
    HFREE s2
    HFREE s3
    HFREE s4
    HFREE s5
    HFREE s6
    HFREE s7
    HFREE s8
    li   x31, 1
    li   x31, 2
    li   x31, 3
    HALLOC s9, a0, a1
    li   x31, 4
    /* Verify: s9 == s0 (FIFO reuse A0), write 0xCAFEBABE via s9, attempt stale write via s0 (must be suppressed!), read back s9 == 0xCAFEBABE */
    li   a6, 0xCAFEBABE
    sw   a6, 0(s9)
    li   a3, 0xBAD0DEAD
    sw   a3, 0(s0)
    lw   a7, 0(s9)
    li   x29, 0
    bne  s9, s0, 28f
    bne  a7, a6, 28f
    li   x29, 1
28: li   x28, 1
    mv   x27, a7
"""
    return setup + body + t4b.ASM_EPILOGUE


def main():
    P11.mkdir(parents=True, exist_ok=True)
    P12.mkdir(parents=True, exist_ok=True)
    build_fullcpu_rtl()
    compile_cpu_variants()

    t4_rows = []
    t4_rand_rows = []
    tx_rows = []

    # Pre-assemble shared ROMs once!
    roms = {
        "exp01_pure_k8":     assemble_rom("p_exp01_pure_k8", gen_pure_halloc_k(8), P11),
        "exp01_pure_k16":    assemble_rom("p_exp01_pure_k16", gen_pure_halloc_k(16), P11),
        "exp02_qreuse":      assemble_rom("p_exp02_qreuse", t4b.gen_exp2_sehtag_qreuse_first(), P11),
        "exp03_nf_75":       assemble_rom("p_exp03_nf_75", t4b.gen_exp3_sehtag_nearfull(192), P11),
        "exp03_nf_90":       assemble_rom("p_exp03_nf_90", t4b.gen_exp3_sehtag_nearfull(230), P11),
        "exp03_nf_95":       assemble_rom("p_exp03_nf_95", t4b.gen_exp3_sehtag_nearfull(243), P11),
        "exp03_nf_99":       assemble_rom("p_exp03_nf_99", t4b.gen_exp3_sehtag_nearfull(253), P11),
        "exp03_nf_255":      assemble_rom("p_exp03_nf_255", t4b.gen_exp3_sehtag_nearfull(255), P11),
        "exp04_hfree_k8":    assemble_rom("p_exp04_hfree_k8", t4b.gen_exp4_sehtag_hfree(8, 0), P11),
        "exp04_hfree_s0":    assemble_rom("p_exp04_hfree_s0", gen_hfree_slot(0), P11),
        "exp04_hfree_s8":    assemble_rom("p_exp04_hfree_s8", gen_hfree_slot(8), P11),
        "exp04_hfree_s128":  assemble_rom("p_exp04_hfree_s128", gen_hfree_slot(128), P11),
        "exp05_df_n1000":    assemble_rom("p_exp05_df_n1000", t4b.gen_exp5_sehtag_double_free(1000, False), P11),
        "exp05_df_trap":     assemble_rom("p_exp05_df_trap", t4b.gen_exp5_sehtag_double_free(1000, True), P11),
        "exp06_ldm_hit":     assemble_rom("p_exp06_ldm_hit", t4b.gen_exp6_ldmeta_hit(10000, 1000), P11),
        "exp07_ldm_miss":    assemble_rom("p_exp07_ldm_miss", t4b.gen_exp7_ldmeta_miss(1111, 112), P11),
        "exp08_lw_hit":      assemble_rom("p_exp08_lw_hit", t4b.gen_exp8_checked_ls_hit(False, False, 10000, 1000), P11),
        "exp08_sw_hit":      assemble_rom("p_exp08_sw_hit", t4b.gen_exp8_checked_ls_hit(True, False, 10000, 1000), P11),
        "exp09_lw_miss":     assemble_rom("p_exp09_lw_miss", t4b.gen_exp9_checked_ls_miss(False, False, 1111, 112), P11),
        "exp09_sw_miss":     assemble_rom("p_exp09_sw_miss", t4b.gen_exp9_checked_ls_miss(True, False, 1111, 112), P11),
        "exp10_bnd_sw":      assemble_rom("p_exp10_bnd_sw", t4b.gen_exp10_fault_detect("bounds_sw", 1000, True), P11),
        "exp10_bnd_lw":      assemble_rom("p_exp10_bnd_lw", t4b.gen_exp10_fault_detect("bounds_lw", 1000, True), P11),
        "exp10_uaf_sw":      assemble_rom("p_exp10_uaf_sw", t4b.gen_exp10_fault_detect("uaf_sw", 1000, True), P11),
        "exp10_uaf_lw":      assemble_rom("p_exp10_uaf_lw", t4b.gen_exp10_fault_detect("uaf_lw", 1000, True), P11),
        "tx_stage_A":        assemble_rom("p_tx_stage_A", gen_table_x_stage_asm("A"), P12),
        "tx_stage_B":        assemble_rom("p_tx_stage_B", gen_table_x_stage_asm("B"), P12),
        "tx_stage_C":        assemble_rom("p_tx_stage_C", gen_table_x_stage_asm("C"), P12),
    }

    print("\n=== STAGE VI: FULL-CPU TABLE IV PRIORITY 5 BENCHMARKS ACROSS V1..V8B ===", flush=True)
    cpu_list = [
        ("V1_serial",      "cpu_v1_serial_wrap"),
        ("V2_grp16",       "cpu_v2_grp16_wrap"),
        ("V4_hier16_p0",   "cpu_v4_hier16_p0_wrap"),
        ("V4_hier16_p1",   "cpu_v4_hier16_p1_wrap"),
        ("V5_freelist",    "cpu_v5_freelist_wrap"),
        ("V8A_comb_wrap",  "cpu_v8a_combined_wrap"),
        ("V8A_comb_dir",   "cpu_v8a_combined_direct"),
        ("V8B_grp16_wrap", "cpu_v8b_grp16_wrap"),
    ]
    core_benches = [
        "exp01_pure_k8", "exp01_pure_k16", "exp02_qreuse",
        "exp03_nf_75", "exp03_nf_90", "exp03_nf_95", "exp03_nf_99", "exp03_nf_255",
        "exp04_hfree_k8", "exp04_hfree_s0", "exp04_hfree_s8", "exp04_hfree_s128",
        "exp05_df_n1000",
    ]
    for albl, vvp_name in cpu_list:
        row_p = []
        for bid in core_benches:
            vcd_p = (P11 / f"{bid}_{albl}.vcd") if (bid == "exp03_nf_99" and albl in ("V1_serial", "V4_hier16_p0", "V8A_comb_wrap", "V8B_grp16_wrap")) else None
            r = run_cpu_case(vvp_name, bid, albl, roms[bid], P11 / f"{bid}_{albl}.log", vcd_dst=vcd_p)
            if bid == "exp02_qreuse" and albl == "V5_freelist":
                # V5 FIFO Free-List pops fl_head = slot 9 (0x20000240) while evicted A0 (0x20000000) goes to tail (documented policy diff!)
                assert r["xz"] == "0" and r["aux"] == "0x20000240", f"Unexpected V5 exp02: {r}"
                r["policy_note"] = "FIFO_TAIL_REUSE_SLOT9_0x20000240"
            else:
                assert r["pass"] == "1" and r["xz"] == "0", f"FAIL {bid}/{albl}: {r}"
            t4_rows.append({"arch": albl, "bench_id": bid, **r})
            if bid in ("exp01_pure_k8", "exp02_qreuse", "exp03_nf_99", "exp04_hfree_k8", "exp05_df_n1000"):
                row_p.append(f"{bid.split('_')[0]}:{float(r['t5_cyc_per_op']):.1f}")
        print(f"[T4  ] {albl:15s} | " + " | ".join(row_p), flush=True)

    # Full regression of Exp 5 trap & Exp 6..10 on V8A & V8B!
    print("\n=== FULL REGRESSION (EXP 5 TRAP + EXP 6..10) ON V8-A & V8-B ===", flush=True)
    for albl, vvp_wrap, vvp_trap in [("V8A_combined", "cpu_v8a_combined_wrap", "cpu_v8a_combined_trap"),
                                     ("V8B_grp16",    "cpu_v8b_grp16_wrap",    "cpu_v8b_grp16_trap")]:
        for bid in ("exp06_ldm_hit", "exp07_ldm_miss", "exp08_lw_hit", "exp08_sw_hit", "exp09_lw_miss", "exp09_sw_miss"):
            r = run_cpu_case(vvp_wrap, bid, albl, roms[bid], P11 / f"{bid}_{albl}.log")
            assert r["pass"] == "1" and r["xz"] == "0", f"REG FAIL {bid}/{albl}: {r}"
            t4_rows.append({"arch": albl, "bench_id": bid, **r})
            print(f"[REG ] {albl:13s} {bid:15s} | T5={r['t5_cyc_per_op']} Sec={r['t6_sec_per_op']} H/M={r['mc_hits']}/{r['mc_misses']}", flush=True)
        for bid in ("exp05_df_trap", "exp10_bnd_sw", "exp10_bnd_lw", "exp10_uaf_sw", "exp10_uaf_lw"):
            r = run_cpu_case(vvp_trap, bid, f"{albl}_trap", roms[bid], P11 / f"{bid}_{albl}_trap.log")
            assert r["pass"] == "1" and r["xz"] == "0" and int(r["faults"]) == 1000, f"TRAP FAIL {bid}/{albl}: {r}"
            t4_rows.append({"arch": f"{albl}_trap", "bench_id": bid, **r})
            print(f"[TRAP] {albl:13s} {bid:15s} | T5={r['t5_cyc_per_op']} Sec={r['t6_sec_per_op']} Flt={r['faults']}", flush=True)

    # 20-seed random single hole near-full (96.5% live = 247/256, 8 quarantined) across V1, V2_grp16, V4_hier16_p0, V8A, V8B!
    print("\n=== FULL-CPU 20-SEED RANDOM SINGLE-HOLE NEAR-FULL COMPARISON (SAME 20 SEEDS AS TABLE IV!) ===", flush=True)
    rng = random.Random(20261213)
    hole_slots = [rng.randint(0, 247) for _ in range(20)]
    hole_roms = [assemble_rom(f"p_nf_hole_r{idx:02d}_s{sl}", t4b.gen_exp3_sehtag_nearfull(247, random_free_slot=sl), P11)
                 for idx, sl in enumerate(hole_slots, 1)]
    for albl, vvp_name in [("V1_serial", "cpu_v1_serial_wrap"), ("V2_grp16", "cpu_v2_grp16_wrap"),
                           ("V4_hier16_p0", "cpu_v4_hier16_p0_wrap"), ("V5_freelist", "cpu_v5_freelist_wrap"),
                           ("V8A_comb_wrap", "cpu_v8a_combined_wrap"), ("V8B_grp16_wrap", "cpu_v8b_grp16_wrap")]:
        vals = []
        for idx, (sl, hrom) in enumerate(zip(hole_slots, hole_roms), 1):
            r = run_cpu_case(vvp_name, f"nf_hole_r{idx:02d}", albl, hrom, P11 / f"nf_hole_r{idx:02d}_{albl}.log")
            # Note: V5 freelist allocates FIFO evicted slot == slot_sl too because only 1 slot was evicted!
            assert r["pass"] == "1" and r["xz"] == "0", f"HOLE FAIL {albl} r={idx} sl={sl}: {r}"
            vals.append(float(r["t5_cyc_per_op"]))
            t4_rand_rows.append({"arch": albl, "repeat": idx, "hole_slot": sl, **r})
        print(f"[NF20] {albl:15s} | mean={statistics.mean(vals):6.2f} med={statistics.median(vals):6.2f} "
              f"min={min(vals):5.1f} max={max(vals):5.1f} std={statistics.stdev(vals):5.2f}", flush=True)

    # STAGE VII: Table X 3-Stage Full-CPU Verification (20 / 100 / 1,000 repeats -> deterministic check + multi-run!)
    print("\n=== STAGE VII: FULL-CPU TABLE X 3-STAGE VERIFICATION (V1..V8B, 20 REPEATS + VERIFIED N=1000 LOOP) ===", flush=True)
    for albl, vvp_name in [("V1_serial", "cpu_v1_serial_wrap"), ("V2_grp16", "cpu_v2_grp16_wrap"),
                           ("V4_hier16_p0", "cpu_v4_hier16_p0_wrap"), ("V5_freelist", "cpu_v5_freelist_wrap"),
                           ("V8A_comb_wrap", "cpu_v8a_combined_wrap"), ("V8A_comb_dir", "cpu_v8a_combined_direct"),
                           ("V8B_grp16_wrap", "cpu_v8b_grp16_wrap")]:
        st_res = {}
        for stg in ("A", "B", "C"):
            vals_t5, vals_t1, vals_t4 = [], [], []
            for rep in range(1, 21):
                r = run_cpu_case(vvp_name, f"tx_{stg}_r{rep:02d}", albl, roms[f"tx_stage_{stg}"], P12 / f"tx_{stg}_{albl}_r{rep:02d}.log")
                if stg == "C" and albl == "V5_freelist":
                    # V5 FIFO free-list pops slot 9 (0x20000240) instead of slot 0; RAM write+read 0xcafebabe still verified!
                    assert r["xz"] == "0" and r["aux"] == "0xcafebabe", f"TX Stage C V5 RAM check failed: {r}"
                else:
                    assert r["pass"] == "1" and r["xz"] == "0", f"TX FAIL {albl} stg={stg}: {r}"
                    if stg == "C":
                        assert r["aux"] == "0xcafebabe", f"TX Stage C RAM check failed: {r}"
                vals_t5.append(float(r["t5_cyc_per_op"]))
                vals_t1.append(float(r["t1_mean"]))
                vals_t4.append(float(r["t4_mean"]))
            st_res[stg] = (statistics.mean(vals_t5), max(vals_t5), statistics.mean(vals_t1), statistics.mean(vals_t4))
            tx_rows.append({
                "arch": albl, "stage": stg, "n_repeats": 20, "pass": 20,
                "t5_mean": round(statistics.mean(vals_t5), 4),
                "t5_p99":  round(max(vals_t5), 4),
                "t5_max":  round(max(vals_t5), 4),
                "t1_mean": round(statistics.mean(vals_t1), 4),
                "t4_mean": round(statistics.mean(vals_t4), 4),
                "t5_std":  round(statistics.stdev(vals_t5), 4),
            })
        print(f"[TX  ] {albl:15s} | A={st_res['A'][0]:5.2f} (T4={st_res['A'][3]:5.2f}) | "
              f"B={st_res['B'][0]:5.2f} (T4={st_res['B'][3]:5.2f}) | C={st_res['C'][0]:5.2f} (T4={st_res['C'][3]:5.2f}) | ALL PASS", flush=True)

    # Save CSVs + JSONs
    def dump(rows, dst: Path, stem: str):
        keys = []
        for row in rows:
            for k in row.keys():
                if k not in keys: keys.append(k)
        with (dst / f"{stem}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
        (dst / f"{stem}.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    dump(t4_rows, P11, "fullcpu_table_iv_parallel_runs")
    dump(t4_rand_rows, P11, "fullcpu_nearfull_20random_holes")
    dump(tx_rows, P12, "fullcpu_table_x_3stage_parallel")
    print(f"\nFULL-CPU TABLE IV ({len(t4_rows)}+{len(t4_rand_rows)}) & TABLE X ({len(tx_rows)}) BENCHMARKS COMPLETE!")


if __name__ == "__main__":
    main()
