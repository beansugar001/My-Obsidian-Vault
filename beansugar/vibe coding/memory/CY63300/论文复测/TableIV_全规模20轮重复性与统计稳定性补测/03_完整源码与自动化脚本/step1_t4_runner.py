#!/usr/bin/env python3
"""Table IV Full-Scale 20-Round Repeatability & Stability Runner.
Strictly offline RTL simulation via Icarus Verilog v12 + riscv-none-embed-gcc 8.3.0.
ZERO physical hardware calls; ZERO Vivado interaction; ZERO fabricated or copied data.

Modes:
  fast_reg   : Phase 2 fast regression (N=1,000 / 999 / 1,000-exact + BASE) - excluded from 20-round stats
  core120    : Phase 3 core 120 full-scale RTL simulations (6 experiments x 20 independent rounds)
  base_ctrl  : Phase 3b full-scale BASE & empty-loop paired controls (4 experiments x 20 rounds + exact-100k BASE)
  miss100k_1 : Phase 4a exact 100,000-op miss 1-round verification (LDMeta/Load/Store + BASE)
  miss100k_20: Phase 4b exact 100,000-op miss 20-round full-scale supplementary runs (3x20 SEHTAG + 2x20 BASE)
  waveforms  : Phase 6 representative small-scale VCD waveforms (VCD_LITE=1, compact)
  error_sv   : Phase 7 controlled single-variable experiments for integer vs decimal cycle analysis
"""
import argparse
import concurrent.futures
import csv
import datetime
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

WORK = Path(r"D:\project\RISCV-63300\_analysis\t4_full20_repro")
ARCHIVE = Path(r"D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableIV_全规模20轮重复性与统计稳定性补测")
BUILD = WORK / "build"
CKPT_DIR = WORK / "checkpoints"
LOG_DIR = WORK / "logs"

IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
VVP = str(IVERILOG_BIN / "vvp.exe")
RV_GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
RV_OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
RV_OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")

PROGRESS_LOCK = threading.Lock()

# Exact same assembly preamble & macros as verified Table IV archive
ASM_PREAMBLE = r"""
.section .text
.globl _start
.macro HALLOC rd, rs1, rs2
    .insn r 0x0b, 1, 0, \rd, \rs1, \rs2
.endm
.macro HFREE rs1
    .insn r 0x0b, 2, 0, x0, \rs1, x0
.endm
.macro LDMETA rd, rs1
    .insn r 0x0b, 3, 0, \rd, \rs1, x0
.endm

_start:
    /* Wait 270 cycles for 256-entry HAT INIT FSM to reach IDLE */
    li t0, 70
1:  addi t0, t0, -1
    bnez t0, 1b
"""

ASM_EPILOGUE = r"""
    li x31, 5
99: j 99b
"""


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(cmd, timeout=900):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + str(GCC_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def assemble_to_rom(name: str, asm_src: str, archive_dir: Path):
    """Compile RV32IM assembly via riscv-none-embed-gcc 8.3.0 (-O2 -march=rv32im -mabi=ilp32)."""
    BUILD.mkdir(parents=True, exist_ok=True)
    archive_dir.mkdir(parents=True, exist_ok=True)
    s_file = BUILD / f"{name}.S"
    elf_file = BUILD / f"{name}.elf"
    bin_file = BUILD / f"{name}.bin"
    hex_file = BUILD / f"{name}.hex"
    dis_file = archive_dir / f"{name}.dis"

    s_file.write_text(asm_src, encoding="utf-8")
    (archive_dir / f"{name}.S").write_text(asm_src, encoding="utf-8")

    c = run_cmd([
        RV_GCC, "-march=rv32im", "-mabi=ilp32", "-O2",
        "-nostdlib", "-nostartfiles", "-Wl,-Ttext=0x0",
        "-o", str(elf_file), str(s_file),
    ], timeout=60)
    assert c.returncode == 0, f"GCC failed for {name}:\n{c.stderr}"

    oc = run_cmd([RV_OBJCOPY, "-O", "binary", str(elf_file), str(bin_file)], timeout=60)
    assert oc.returncode == 0, f"objcopy failed for {name}: {oc.stderr}"

    od = run_cmd([RV_OBJDUMP, "-d", str(elf_file)], timeout=60)
    dis_file.write_text(od.stdout, encoding="utf-8")
    shutil.copy2(elf_file, archive_dir / f"{name}.elf")

    raw = bin_file.read_bytes()
    assert len(raw) <= 16384, f"ROM {name} exceeds 16KB: {len(raw)} bytes"
    while len(raw) % 4 != 0:
        raw += b"\x00"
    words = [struct.unpack("<I", raw[i:i + 4])[0] for i in range(0, len(raw), 4)]
    hex_file.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")
    shutil.copy2(hex_file, archive_dir / f"{name}.hex")
    return hex_file, sha256_file(hex_file)


# =========================================================================
# Benchmark Generators (Exact match to historical Table IV + Exact 100,000 miss)
# =========================================================================

def gen_ldmeta_hit(n_ops=100000, warmup=1000, init_in_window=False):
    wu_block = ""
    if warmup > 0:
        wu_block = f"""
    /* Warm-up ({warmup} LDMeta iterations -> guaranteed MetaCache hit) */
    li   t0, {warmup}
11: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 11b
"""
    if init_in_window:
        emp_blk = f"""
    li   x31, 1
    li   t0, {n_ops}
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
"""
        meas_blk = f"""
    li   x31, 3
    li   t0, {n_ops}
20: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
"""
    else:
        emp_blk = f"""
    /* Empty loop (N={n_ops}) */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
"""
        meas_blk = f"""
    /* Measured N={n_ops} LDMeta hits */
    li   t0, {n_ops}
    li   x31, 3
20: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
"""
    return ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
{wu_block}
{emp_blk}
{meas_blk}
    li   x29, 0
    bne  t2, s0, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, t2
""" + ASM_EPILOGUE


def gen_ldmeta_miss(n_outer=11111, warmup_outer=112, extra_one=False):
    """9-object round-robin exceeding 8-entry LRU MetaCache -> 100% real misses.
    If extra_one=True: places 1 leading `LDMETA t2, s0` right after `li x31, 3`, followed by
    `n_outer` iterations of `(s1, s2, s3, s4, s5, s6, s7, s8, s0)` => exact `1 + 9*n_outer` ops
    (100,000 for n_outer=11111). This preserves the exact 9-object round-robin LRU order
    (zero extra control instructions, zero NOPs) AND keeps the exact same loop-exit pipeline
    boundary (`bnez t0, 20b; li x31, 4`) as the empty loop (`bnez t0, 10b; li x31, 2`)!
    """
    n_ops = n_outer * 9 + (1 if extra_one else 0)
    if extra_one:
        lead_op = "    LDMETA t2, s0\n"
        loop_order = [f"s{i}" for i in [1, 2, 3, 4, 5, 6, 7, 8, 0]]
        chk_reg = "s0"
    else:
        lead_op = ""
        loop_order = [f"s{i}" for i in range(9)]
        chk_reg = "s8"
    meas_body = "\n".join(f"    LDMETA t2, {r}" for r in loop_order)
    return ASM_PREAMBLE + f"""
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

    /* Warm-up ({warmup_outer}*9 ops) */
    li   t0, {warmup_outer}
11: LDMETA t2, s0
    LDMETA t2, s1
    LDMETA t2, s2
    LDMETA t2, s3
    LDMETA t2, s4
    LDMETA t2, s5
    LDMETA t2, s6
    LDMETA t2, s7
    LDMETA t2, s8
    addi t0, t0, -1
    bnez t0, 11b

    /* Empty loop (exact same {n_outer} outer loop iterations!) */
    li   t0, {n_outer}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured {n_ops} real LDMeta misses (zero modulo overhead) */
    li   t0, {n_outer}
    li   x31, 3
{lead_op}20:
{meas_body}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    li   x29, 0
    bne  t2, {chk_reg}, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, t2
""" + ASM_EPILOGUE


def gen_checked_ls_hit(is_store=False, is_base=False, n_ops=100000, warmup=1000, init_in_window=False):
    alloc_code = "    li s0, 0x20000000\n" if is_base else "    li a0, 16\n    li a1, 1\n    HALLOC s0, a0, a1\n"
    op_inst = "sw a2, 0(s0)" if is_store else "lw a3, 0(s0)"
    chk_code = "lw a3, 0(s0)\n    li x29, 0\n    bne a3, a2, 28f\n    li x29, 1"
    wu_block = ""
    if warmup > 0:
        wu_block = f"""
    /* Warm-up ({warmup} iterations -> 100% MetaCache hit on SEHTAG) */
    li   t0, {warmup}
11: {op_inst}
    addi t0, t0, -1
    bnez t0, 11b
"""
    if init_in_window:
        emp_blk = f"""
    li   x31, 1
    li   t0, {n_ops}
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
"""
        meas_blk = f"""
    li   x31, 3
    li   t0, {n_ops}
20: {op_inst}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
"""
    else:
        emp_blk = f"""
    /* Empty loop (N={n_ops}) */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
"""
        meas_blk = f"""
    /* Measured N={n_ops} {'SW' if is_store else 'LW'} hits */
    li   t0, {n_ops}
    li   x31, 3
20: {op_inst}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
"""
    return ASM_PREAMBLE + alloc_code + f"""
    li   a2, 0x13572468
    sw   a2, 0(s0)
{wu_block}
{emp_blk}
{meas_blk}
    {chk_code}
28: li   x28, {n_ops}
    mv   x27, a3
""" + ASM_EPILOGUE


def gen_checked_ls_miss(is_store=False, is_base=False, n_outer=11111, warmup_outer=112, extra_one=False):
    """9-object round-robin exceeding 8-entry LRU MetaCache -> 100% real misses.
    If extra_one=True: places 1 leading op on s0 right after `li x31, 3`, followed by
    `n_outer` iterations of `(s1..s8, s0)` => exact `1 + 9*n_outer` ops (100,000 for n_outer=11111).
    Preserves exact 9-object round-robin LRU miss sequence AND identical loop-exit boundary!
    """
    n_ops = n_outer * 9 + (1 if extra_one else 0)
    if is_base:
        alloc_code = "\n".join(f"    li s{i}, {hex(0x20000000 + i * 64)}" for i in range(9)) + "\n"
    else:
        alloc_code = "    li a0, 16\n    li a1, 1\n" + "\n".join(f"    HALLOC s{i}, a0, a1" for i in range(9)) + "\n"
    init_mem = "\n".join(f"    sw a2, 0(s{i})" for i in range(9))
    wu_ops = "\n".join((f"    sw a2, 0(s{i})" if is_store else f"    lw a3, 0(s{i})") for i in range(9))
    if extra_one:
        lead_op = "    sw a2, 0(s0)\n" if is_store else "    lw a3, 0(s0)\n"
        loop_order = [1, 2, 3, 4, 5, 6, 7, 8, 0]
        chk_reg = "s0"
    else:
        lead_op = ""
        loop_order = list(range(9))
        chk_reg = "s8"
    meas_ops = "\n".join((f"    sw a2, 0(s{i})" if is_store else f"    lw a3, 0(s{i})") for i in loop_order)
    return ASM_PREAMBLE + alloc_code + f"""
    li   a2, 0x24681357
{init_mem}

    /* Warm-up ({warmup_outer}*9 ops) */
    li   t0, {warmup_outer}
11:
{wu_ops}
    addi t0, t0, -1
    bnez t0, 11b

    /* Empty loop ({n_outer} outer iters) */
    li   t0, {n_outer}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured {n_ops} real MetaCache-miss {'SW' if is_store else 'LW'} */
    li   t0, {n_outer}
    li   x31, 3
{lead_op}20:
{meas_ops}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    lw   a3, 0({chk_reg})
    li   x29, 0
    bne  a3, a2, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, a3
""" + ASM_EPILOGUE


def gen_mixed_hit_miss_rate(n_outer=100, hits_per_miss=29, is_ldmeta=False, is_store=False):
    """Single-variable diagnostic: natural LRU workload with exact controlled hit/miss ratio
    (ZERO artificial stalls!). Accesses 9 objects round-robin (1 miss per step), repeating
    each newly loaded object `hits_per_miss` times immediately after (all genuine hits).
    With hits_per_miss=29: 1 miss + 29 hits = 30 ops/obj -> 3.333% miss rate -> expected 2.1000 cyc/op!
    """
    n_ops = n_outer * 9 * (1 + hits_per_miss)
    alloc_code = "    li a0, 16\n    li a1, 1\n" + "\n".join(f"    HALLOC s{i}, a0, a1" for i in range(9)) + "\n"
    init_mem = "\n".join(f"    sw a2, 0(s{i})" for i in range(9))
    def one_op(reg):
        if is_ldmeta:
            return f"    LDMETA t2, {reg}"
        return f"    sw a2, 0({reg})" if is_store else f"    lw a3, 0({reg})"

    # Warm-up 9 objects so LRU state is clean (s0 is LRU victim on entry)
    wu_ops = "\n".join(one_op(f"s{i}") for i in range(9))
    body_lines = []
    for i in range(9):
        # 1 miss + hits_per_miss hits on s{i} via inner loop
        body_lines.append(one_op(f"s{i}"))
        if hits_per_miss > 0:
            lbl = 30 + i
            body_lines.append(f"    li   t1, {hits_per_miss}")
            body_lines.append(f"{lbl}:")
            body_lines.append(one_op(f"s{i}"))
            body_lines.append("    addi t1, t1, -1")
            body_lines.append(f"    bnez t1, {lbl}b")
    body_block = "\n".join(body_lines)

    emp_lines = []
    for i in range(9):
        if hits_per_miss > 0:
            lbl = 40 + i
            emp_lines.append(f"    li   t1, {hits_per_miss}")
            emp_lines.append(f"{lbl}:")
            emp_lines.append("    addi t1, t1, -1")
            emp_lines.append(f"    bnez t1, {lbl}b")
    emp_block = "\n".join(emp_lines)

    if is_ldmeta:
        chk = "    li x29, 0\n    bne t2, s8, 28f\n    li x29, 1\n28: li x28, " + str(n_ops) + "\n    mv x27, t2"
    else:
        chk = "    lw a3, 0(s8)\n    li x29, 0\n    bne a3, a2, 28f\n    li x29, 1\n28: li x28, " + str(n_ops) + "\n    mv x27, a3"

    return ASM_PREAMBLE + alloc_code + f"""
    li   a2, 0x24681357
{init_mem}
    /* Warmup 12 rounds of 9 objects */
    li   t0, 12
11:
{wu_ops}
    addi t0, t0, -1
    bnez t0, 11b

    /* Matching empty nested loops */
    li   t0, {n_outer}
    li   x31, 1
10:
{emp_block}
    addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured natural mixed hit/miss workload */
    li   t0, {n_outer}
    li   x31, 3
20:
{body_block}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
{chk}
""" + ASM_EPILOGUE


def parse_result_line(stdout: str):
    for line in stdout.splitlines():
        if line.startswith("T4F20_RESULT,"):
            res = {}
            for kv in line.split(",")[1:]:
                k, v = kv.split("=", 1)
                res[k] = v
            return res, None
        if line.startswith("T4F20_TIMEOUT,"):
            return None, line
    return None, "NO_T4F20_RESULT_LINE"


def validate_record(rec: dict, spec: dict) -> tuple[bool, str]:
    """Strict 12-point real cache & execution verification per round (Section IX)."""
    if rec.get("timeout"):
        return False, f"timeout:{rec['timeout']}"
    if rec.get("pass") != "1":
        return False, f"self_check_fail:pass={rec.get('pass')}"
    if int(rec.get("xz", -1)) != 0:
        return False, f"xz_detected:{rec.get('xz')}"
    n_ops = int(rec["n_ops"])
    if n_ops != spec["expected_n_ops"]:
        return False, f"n_ops_mismatch:{n_ops}!={spec['expected_n_ops']}"
    if rec.get("aux", "").lower() != spec["expected_aux"].lower():
        return False, f"aux_mismatch:{rec.get('aux')}!={spec['expected_aux']}"
    mc_hits = int(rec["mc_hits"])
    mc_misses = int(rec["mc_misses"])
    mc_refills = int(rec["mc_refills"])
    commits_ls = int(rec["commits_ls"])
    commits_ldm = int(rec["commits_ldm"])
    faults = int(rec["faults"])
    if faults != 0:
        return False, f"unexpected_faults:{faults}"

    if spec["vvp_cfg"] == "sehtag_wrap":
        if spec["expected_mc_hits"] is not None and mc_hits != spec["expected_mc_hits"]:
            return False, f"mc_hits_mismatch:{mc_hits}!={spec['expected_mc_hits']}"
        if spec["expected_mc_misses"] is not None and mc_misses != spec["expected_mc_misses"]:
            return False, f"mc_misses_mismatch:{mc_misses}!={spec['expected_mc_misses']}"
        if spec["expected_mc_refills"] is not None and mc_refills != spec["expected_mc_refills"]:
            return False, f"mc_refills_mismatch:{mc_refills}!={spec['expected_mc_refills']}"
        if spec["op_kind"] == "ldmeta" and commits_ldm != n_ops:
            return False, f"commits_ldm_mismatch:{commits_ldm}!={n_ops}"
        if spec["op_kind"] in ("lw", "sw") and commits_ls != n_ops:
            return False, f"commits_ls_mismatch:{commits_ls}!={n_ops}"
    else:
        # BASE mode
        if spec["op_kind"] in ("lw", "sw") and commits_ls != n_ops:
            return False, f"base_commits_ls_mismatch:{commits_ls}!={n_ops}"

    if int(rec["emp_cyc"]) <= 0 or int(rec["meas_cyc"]) <= int(rec["emp_cyc"]):
        return False, f"bad_cycle_window:emp={rec['emp_cyc']},meas={rec['meas_cyc']}"
    if int(rec["net_retired"]) < n_ops:
        return False, f"net_retired_too_low:{rec['net_retired']}<{n_ops}"

    return True, "OK"


def run_one_task(task: dict, max_retries=2):
    """Execute one independent full-CPU vvp process (never reuses simulator state)."""
    ckpt_path = Path(task["ckpt_path"])
    log_path = Path(task["log_path"])
    archive_log = Path(task["archive_log"])
    rom_hex = Path(task["rom_hex"])
    rom_sha = task["rom_sha256"]

    # Checkpoint resume check: skip ONLY if already passed, valid, and matching ROM SHA-256
    if ckpt_path.exists() and log_path.exists() and archive_log.exists():
        try:
            old = json.loads(ckpt_path.read_text(encoding="utf-8"))
            if (old.get("valid") is True and old.get("rom_sha256") == rom_sha
                    and old.get("run_id") == task["run_id"]):
                return old, True  # resumed
        except Exception:
            pass

    # Check disk free space before launching (safety guardrail for Vivado install!)
    d_free_gb = shutil.disk_usage("D:\\").free / 1024**3
    if d_free_gb < 5.0:
        raise RuntimeError(f"Low D: disk space ({d_free_gb:.2f} GiB < 5 GiB); pausing to protect Vivado install.")

    vvp_bin = BUILD / f"cpu_{task['vvp_cfg']}.vvp"
    last_err = None
    for attempt in range(1, max_retries + 2):
        cmd = [
            VVP, str(vvp_bin),
            f"+ROM={rom_hex}",
            f"+BENCH={task['bench_id']}",
            f"+CFG={task['cfg_label']}",
            f"+MAXCYC={task['max_cyc']}",
        ]
        vcd_tmp = None
        if task.get("vcd_archive"):
            vcd_tmp = WORK / "vcd" / f"{task['run_id']}.vcd"
            cmd.append(f"+VCD={vcd_tmp}")
            if task.get("vcd_lite", True):
                cmd.append("+VCD_LITE=1")

        start_iso = datetime.datetime.now().isoformat(timespec="milliseconds")
        t0 = time.perf_counter()
        try:
            p = run_cmd(cmd, timeout=task.get("timeout_s", 900))
            elapsed = time.perf_counter() - t0
            end_iso = datetime.datetime.now().isoformat(timespec="milliseconds")
            raw_out = p.stdout + ("\n[STDERR]\n" + p.stderr if p.stderr.strip() else "")
            log_path.parent.mkdir(parents=True, exist_ok=True)
            archive_log.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(raw_out, encoding="utf-8")
            archive_log.write_text(raw_out, encoding="utf-8")

            vcd_info = None
            if vcd_tmp is not None and vcd_tmp.exists():
                vcd_dst = Path(task["vcd_archive"])
                vcd_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(vcd_tmp, vcd_dst)
                vcd_info = {"file": vcd_dst.name, "bytes": vcd_dst.stat().st_size, "sha256": sha256_file(vcd_dst)}

            parsed, err = parse_result_line(p.stdout)
            if p.returncode != 0 or parsed is None:
                last_err = f"rc={p.returncode}, err={err}"
                if attempt <= max_retries:
                    time.sleep(1.0)
                    continue
                rec = {
                    "run_id": task["run_id"], "group": task["group"], "phase": task["phase"],
                    "round": task["round"], "bench_id": task["bench_id"], "cfg_label": task["cfg_label"],
                    "vvp_cfg": task["vvp_cfg"], "rom_sha256": rom_sha, "attempt": attempt,
                    "start_time": start_iso, "end_time": end_iso, "elapsed_s": round(elapsed, 3),
                    "valid": False, "verify_msg": last_err, "returncode": p.returncode,
                    "log_file": archive_log.name, "log_sha256": sha256_file(archive_log),
                }
                ckpt_path.parent.mkdir(parents=True, exist_ok=True)
                ckpt_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
                return rec, False

            rec = {
                "run_id": task["run_id"],
                "group": task["group"],
                "phase": task["phase"],
                "round": task["round"],
                "bench_id": task["bench_id"],
                "cfg_label": task["cfg_label"],
                "vvp_cfg": task["vvp_cfg"],
                "op_kind": task["op_kind"],
                "rom_hex": rom_hex.name,
                "rom_sha256": rom_sha,
                "attempt": attempt,
                "start_time": start_iso,
                "end_time": end_iso,
                "elapsed_s": round(elapsed, 3),
                "returncode": p.returncode,
                "log_file": archive_log.name,
                "log_sha256": sha256_file(archive_log),
                "vcd_info": vcd_info,
                **parsed,
            }
            valid, vmsg = validate_record(rec, task)
            rec["valid"] = valid
            rec["verify_msg"] = vmsg
            rec["sim_cyc_per_s"] = round(int(parsed["total_cyc"]) / elapsed, 1) if elapsed > 0 else 0.0
            ckpt_path.parent.mkdir(parents=True, exist_ok=True)
            ckpt_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
            if valid:
                return rec, False
            last_err = vmsg
            if attempt <= max_retries:
                time.sleep(1.0)
                continue
            return rec, False
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            end_iso = datetime.datetime.now().isoformat(timespec="milliseconds")
            last_err = f"exception:{type(exc).__name__}:{exc}"
            if attempt <= max_retries:
                time.sleep(2.0)
                continue
            rec = {
                "run_id": task["run_id"], "group": task["group"], "phase": task["phase"],
                "round": task["round"], "bench_id": task["bench_id"], "cfg_label": task["cfg_label"],
                "vvp_cfg": task["vvp_cfg"], "rom_sha256": rom_sha, "attempt": attempt,
                "start_time": start_iso, "end_time": end_iso, "elapsed_s": round(elapsed, 3),
                "valid": False, "verify_msg": last_err,
            }
            ckpt_path.parent.mkdir(parents=True, exist_ok=True)
            ckpt_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
            return rec, False


def write_realtime_progress(note: str = ""):
    """Scan all checkpoints and write 00_实时实验进度.md in ARCHIVE and WORK."""
    with PROGRESS_LOCK:
        ckpts = []
        if CKPT_DIR.exists():
            for p in sorted(CKPT_DIR.rglob("*.json")):
                try:
                    ckpts.append(json.loads(p.read_text(encoding="utf-8")))
                except Exception:
                    pass
        by_group = {}
        for c in ckpts:
            g = (c.get("phase", "?"), c.get("group", "?"))
            by_group.setdefault(g, []).append(c)

        d_free = shutil.disk_usage("D:\\").free / 1024**3
        c_free = shutil.disk_usage("C:\\").free / 1024**3
        work_mb = sum(f.stat().st_size for f in WORK.rglob("*") if f.is_file()) / (1024**2)
        arch_mb = sum(f.stat().st_size for f in ARCHIVE.rglob("*") if f.is_file()) / (1024**2)

        total_done = len(ckpts)
        total_ok = sum(1 for c in ckpts if c.get("valid"))
        total_fail = total_done - total_ok
        total_ops = sum(int(c.get("n_ops", 0)) for c in ckpts if c.get("valid"))
        total_cpu_s = sum(float(c.get("elapsed_s", 0.0)) for c in ckpts)

        lines = [
            "# Table IV 全规模 20 轮重复性与统计稳定性补测 — 实时实验进度",
            "",
            f"- **最近更新时间**：{datetime.datetime.now().isoformat(timespec='seconds')}",
            f"- **当前状态说明**：{note or '进行中'}",
            f"- **累计完成仿真数**：`{total_done}`（通过 `{total_ok}` / 失败 `{total_fail}`）",
            f"- **累计已验证受测操作数**：`{total_ops:,}`",
            f"- **累计仿真 CPU 耗时**：`{total_cpu_s:.1f} s`（`{total_cpu_s/60:.1f} min`）",
            f"- **新增文件体积**：工作区 `{work_mb:.2f} MB` + 归档 `{arch_mb:.2f} MB`（严格远低于 2 GB 上限）",
            f"- **磁盘剩余空间**：`D:` `{d_free:.2f} GiB` / `C:` `{c_free:.2f} GiB`（全程零干扰 Vivado 安装，零硬件访问）",
            "",
            "| 阶段 | 实验组 | 已完成 | 通过 | 失败 | 单轮操作数 | 最新 T5 (cyc/op) | 最新 Sec.stalls | 平均单轮耗时 (s) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for (ph, grp), rows in sorted(by_group.items()):
            ok_r = [r for r in rows if r.get("valid")]
            fl_r = [r for r in rows if not r.get("valid")]
            n_ops = ok_r[-1].get("n_ops", "-") if ok_r else "-"
            t5 = ok_r[-1].get("t5_cyc_per_op", "-") if ok_r else "-"
            t6 = ok_r[-1].get("t6_sec_per_op", "-") if ok_r else "-"
            avg_s = (sum(float(r.get("elapsed_s", 0)) for r in rows) / len(rows)) if rows else 0.0
            lines.append(f"| {ph} | `{grp}` | {len(rows)} | {len(ok_r)} | {len(fl_r)} | {n_ops} | {t5} | {t6} | {avg_s:.2f} |")

        md = "\n".join(lines) + "\n"
        (ARCHIVE / "00_实时实验进度.md").write_text(md, encoding="utf-8")
        (WORK / "results" / "00_实时实验进度.md").write_text(md, encoding="utf-8")


def execute_batch(tasks: list[dict], workers: int, batch_label: str):
    print(f"\n==================== {batch_label} ({len(tasks)} tasks, workers={workers}) ====================", flush=True)
    results = []
    done_cnt = 0
    resumed_cnt = 0
    t_batch0 = time.perf_counter()

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        fut_map = {ex.submit(run_one_task, t): t for t in tasks}
        for fut in concurrent.futures.as_completed(fut_map):
            rec, resumed = fut.result()
            results.append(rec)
            done_cnt += 1
            if resumed:
                resumed_cnt += 1
            status = "RESUMED" if resumed else ("PASS" if rec.get("valid") else "FAIL")
            t5 = rec.get("t5_cyc_per_op", "N/A")
            t6 = rec.get("t6_sec_per_op", "N/A")
            hm = f"{rec.get('mc_hits', '-')}/{rec.get('mc_misses', '-')}/{rec.get('mc_refills', '-')}"
            print(
                f"[{done_cnt:3d}/{len(tasks):3d}][{status:7s}] {rec['run_id']:36s} | "
                f"N={str(rec.get('n_ops', '-')):>7s} | T5={str(t5):>8s} | T6={str(t6):>8s} | "
                f"H/M/R={hm:20s} | {rec.get('elapsed_s', 0):6.2f}s | {rec.get('verify_msg', '')}",
                flush=True,
            )
            if done_cnt % 10 == 0 or done_cnt == len(tasks):
                write_realtime_progress(f"{batch_label}: {done_cnt}/{len(tasks)} (resumed={resumed_cnt})")

    elapsed_b = time.perf_counter() - t_batch0
    ok_n = sum(1 for r in results if r.get("valid"))
    print(f"[BATCH DONE] {batch_label}: {ok_n}/{len(results)} PASS (resumed={resumed_cnt}) in {elapsed_b:.1f}s ({elapsed_b/60:.2f} min)", flush=True)
    return results


def build_fast_reg_tasks():
    """Phase 2 fast regression (N=1,000 / 999 / 1,000-exact + BASE) - excluded from 20-round stats."""
    d_arch = ARCHIVE / "04_快速回归"
    specs = [
        ("reg_01_ldmeta_hit_n1000", gen_ldmeta_hit(1000, 1000), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 1000, "0x20000000", 1000, 0, 0),
        ("reg_02_ldmeta_miss_n999", gen_ldmeta_miss(111, 112, False), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 999, "0x20000200", 0, 999, 999),
        ("reg_03_load_hit_n1000", gen_checked_ls_hit(False, False, 1000, 1000), "sehtag_wrap", "SEHTAG_WRAP", "lw", 1000, "0x13572468", 1000, 0, 0),
        ("reg_04_store_hit_n1000", gen_checked_ls_hit(True, False, 1000, 1000), "sehtag_wrap", "SEHTAG_WRAP", "sw", 1000, "0x13572468", 1000, 0, 0),
        ("reg_05_load_miss_n999", gen_checked_ls_miss(False, False, 111, 112, False), "sehtag_wrap", "SEHTAG_WRAP", "lw", 999, "0x24681357", 0, 999, 999),
        ("reg_06_store_miss_n999", gen_checked_ls_miss(True, False, 111, 112, False), "sehtag_wrap", "SEHTAG_WRAP", "sw", 999, "0x24681357", 0, 999, 999),
        ("reg_07_ldmeta_miss_n1000_exact", gen_ldmeta_miss(111, 112, True), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 1000, "0x20000000", 0, 1000, 1000),
        ("reg_08_load_miss_n1000_exact", gen_checked_ls_miss(False, False, 111, 112, True), "sehtag_wrap", "SEHTAG_WRAP", "lw", 1000, "0x24681357", 0, 1000, 1000),
        ("reg_09_store_miss_n1000_exact", gen_checked_ls_miss(True, False, 111, 112, True), "sehtag_wrap", "SEHTAG_WRAP", "sw", 1000, "0x24681357", 0, 1000, 1000),
        ("reg_10_base_load_hit_n1000", gen_checked_ls_hit(False, True, 1000, 1000), "base", "BASE", "lw", 1000, "0x13572468", None, None, None),
        ("reg_11_base_store_hit_n1000", gen_checked_ls_hit(True, True, 1000, 1000), "base", "BASE", "sw", 1000, "0x13572468", None, None, None),
        ("reg_12_base_load_miss_n999", gen_checked_ls_miss(False, True, 111, 112, False), "base", "BASE", "lw", 999, "0x24681357", None, None, None),
        ("reg_13_base_store_miss_n999", gen_checked_ls_miss(True, True, 111, 112, False), "base", "BASE", "sw", 999, "0x24681357", None, None, None),
    ]
    tasks = []
    for name, asm, vcfg, clbl, okind, nops, aux, eh, em, er in specs:
        rom, rsha = assemble_to_rom(name, asm, d_arch)
        tasks.append({
            "run_id": name, "phase": "04_fast_reg", "group": name, "round": 1,
            "bench_id": name, "cfg_label": clbl, "vvp_cfg": vcfg, "op_kind": okind,
            "rom_hex": str(rom), "rom_sha256": rsha, "max_cyc": 500000, "timeout_s": 120,
            "expected_n_ops": nops, "expected_aux": aux,
            "expected_mc_hits": eh, "expected_mc_misses": em, "expected_mc_refills": er,
            "ckpt_path": str(CKPT_DIR / "04_fast_reg" / f"{name}.json"),
            "log_path": str(LOG_DIR / "04_fast_reg" / f"{name}.log"),
            "archive_log": str(d_arch / f"{name}.log"),
        })
    return tasks


def build_core120_tasks():
    """Phase 3: 6 core experiments x 20 independent full-scale rounds = 120 simulations (11,999,940 ops)."""
    groups = [
        ("exp01_ldmeta_hit_100k", "05_LDMeta命中20轮", gen_ldmeta_hit(100000, 1000), "ldmeta", 100000, "0x20000000", 100000, 0, 0),
        ("exp02_ldmeta_miss_99999", "06_LDMeta未命中20轮", gen_ldmeta_miss(11111, 112, False), "ldmeta", 99999, "0x20000200", 0, 99999, 99999),
        ("exp03_load_hit_100k", "07_Load命中20轮", gen_checked_ls_hit(False, False, 100000, 1000), "lw", 100000, "0x13572468", 100000, 0, 0),
        ("exp04_store_hit_100k", "08_Store命中20轮", gen_checked_ls_hit(True, False, 100000, 1000), "sw", 100000, "0x13572468", 100000, 0, 0),
        ("exp05_load_miss_99999", "09_Load未命中20轮", gen_checked_ls_miss(False, False, 11111, 112, False), "lw", 99999, "0x24681357", 0, 99999, 99999),
        ("exp06_store_miss_99999", "10_Store未命中20轮", gen_checked_ls_miss(True, False, 11111, 112, False), "sw", 99999, "0x24681357", 0, 99999, 99999),
    ]
    tasks = []
    for grp, subdir, asm, okind, nops, aux, eh, em, er in groups:
        d_arch = ARCHIVE / subdir
        rom, rsha = assemble_to_rom(grp, asm, d_arch)
        for r_idx in range(1, 21):
            rid = f"{grp}_r{r_idx:02d}"
            tasks.append({
                "run_id": rid, "phase": "core120", "group": grp, "round": r_idx,
                "bench_id": rid, "cfg_label": "SEHTAG_WRAP", "vvp_cfg": "sehtag_wrap", "op_kind": okind,
                "rom_hex": str(rom), "rom_sha256": rsha, "max_cyc": 3500000, "timeout_s": 900,
                "expected_n_ops": nops, "expected_aux": aux,
                "expected_mc_hits": eh, "expected_mc_misses": em, "expected_mc_refills": er,
                "ckpt_path": str(CKPT_DIR / "core120" / grp / f"{rid}.json"),
                "log_path": str(LOG_DIR / "core120" / grp / f"{rid}.log"),
                "archive_log": str(d_arch / f"{rid}.log"),
            })
    return tasks


def build_base_ctrl_tasks(rounds=20):
    """Phase 3b: Full-scale BASE & empty-loop paired controls."""
    d_arch = ARCHIVE / "12_BASE与空循环对照"
    groups = [
        ("base_load_hit_100k", gen_checked_ls_hit(False, True, 100000, 1000), "lw", 100000, "0x13572468"),
        ("base_store_hit_100k", gen_checked_ls_hit(True, True, 100000, 1000), "sw", 100000, "0x13572468"),
        ("base_load_miss_99999", gen_checked_ls_miss(False, True, 11111, 112, False), "lw", 99999, "0x24681357"),
        ("base_store_miss_99999", gen_checked_ls_miss(True, True, 11111, 112, False), "sw", 99999, "0x24681357"),
        ("base_load_miss_100k_exact", gen_checked_ls_miss(False, True, 11111, 112, True), "lw", 100000, "0x24681357"),
        ("base_store_miss_100k_exact", gen_checked_ls_miss(True, True, 11111, 112, True), "sw", 100000, "0x24681357"),
    ]
    tasks = []
    for grp, asm, okind, nops, aux in groups:
        rom, rsha = assemble_to_rom(grp, asm, d_arch)
        for r_idx in range(1, rounds + 1):
            rid = f"{grp}_r{r_idx:02d}"
            tasks.append({
                "run_id": rid, "phase": "base_ctrl", "group": grp, "round": r_idx,
                "bench_id": rid, "cfg_label": "BASE", "vvp_cfg": "base", "op_kind": okind,
                "rom_hex": str(rom), "rom_sha256": rsha, "max_cyc": 3500000, "timeout_s": 900,
                "expected_n_ops": nops, "expected_aux": aux,
                "expected_mc_hits": None, "expected_mc_misses": None, "expected_mc_refills": None,
                "ckpt_path": str(CKPT_DIR / "base_ctrl" / grp / f"{rid}.json"),
                "log_path": str(LOG_DIR / "base_ctrl" / grp / f"{rid}.log"),
                "archive_log": str(d_arch / f"{rid}.log"),
            })
    return tasks


def build_miss100k_tasks(rounds=20):
    """Phase 4: Exact 100,000-op miss experiments (11,111 x 9 + 1 trailing s0 miss)."""
    d_arch = ARCHIVE / "11_精确100000次补测"
    groups = [
        ("exp02x_ldmeta_miss_100k_exact", gen_ldmeta_miss(11111, 112, True), "ldmeta", 100000, "0x20000000", 0, 100000, 100000),
        ("exp05x_load_miss_100k_exact", gen_checked_ls_miss(False, False, 11111, 112, True), "lw", 100000, "0x24681357", 0, 100000, 100000),
        ("exp06x_store_miss_100k_exact", gen_checked_ls_miss(True, False, 11111, 112, True), "sw", 100000, "0x24681357", 0, 100000, 100000),
    ]
    tasks = []
    for grp, asm, okind, nops, aux, eh, em, er in groups:
        rom, rsha = assemble_to_rom(grp, asm, d_arch)
        for r_idx in range(1, rounds + 1):
            rid = f"{grp}_r{r_idx:02d}"
            tasks.append({
                "run_id": rid, "phase": "miss100k_exact", "group": grp, "round": r_idx,
                "bench_id": rid, "cfg_label": "SEHTAG_WRAP", "vvp_cfg": "sehtag_wrap", "op_kind": okind,
                "rom_hex": str(rom), "rom_sha256": rsha, "max_cyc": 3500000, "timeout_s": 900,
                "expected_n_ops": nops, "expected_aux": aux,
                "expected_mc_hits": eh, "expected_mc_misses": em, "expected_mc_refills": er,
                "ckpt_path": str(CKPT_DIR / "miss100k_exact" / grp / f"{rid}.json"),
                "log_path": str(LOG_DIR / "miss100k_exact" / grp / f"{rid}.log"),
                "archive_log": str(d_arch / f"{rid}.log"),
            })
    return tasks


def build_waveform_tasks():
    """Phase 6: Small-scale representative waveforms showing exact timing boundaries (VCD_LITE=1)."""
    d_arch = ARCHIVE / "13_代表性波形"
    specs = [
        ("vcd_01_ldmeta_hit_n20", gen_ldmeta_hit(20, 10), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 20, "0x20000000", 20, 0, 0),
        ("vcd_02_ldmeta_miss_n18", gen_ldmeta_miss(2, 2, False), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 18, "0x20000200", 0, 18, 18),
        ("vcd_03_load_hit_n20", gen_checked_ls_hit(False, False, 20, 10), "sehtag_wrap", "SEHTAG_WRAP", "lw", 20, "0x13572468", 20, 0, 0),
        ("vcd_04_store_hit_n20", gen_checked_ls_hit(True, False, 20, 10), "sehtag_wrap", "SEHTAG_WRAP", "sw", 20, "0x13572468", 20, 0, 0),
        ("vcd_05_load_miss_n18", gen_checked_ls_miss(False, False, 2, 2, False), "sehtag_wrap", "SEHTAG_WRAP", "lw", 18, "0x24681357", 0, 18, 18),
        ("vcd_06_store_miss_n18", gen_checked_ls_miss(True, False, 2, 2, False), "sehtag_wrap", "SEHTAG_WRAP", "sw", 18, "0x24681357", 0, 18, 18),
        ("vcd_07_ldmeta_miss_n19_exact", gen_ldmeta_miss(2, 2, True), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 19, "0x20000000", 0, 19, 19),
        ("vcd_08_base_load_hit_n20", gen_checked_ls_hit(False, True, 20, 10), "base", "BASE", "lw", 20, "0x13572468", None, None, None),
        ("vcd_09_cold_ldmeta_n10_wu0", gen_ldmeta_hit(10, 0), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 10, "0x20000000", 9, 1, 1),
    ]
    tasks = []
    for name, asm, vcfg, clbl, okind, nops, aux, eh, em, er in specs:
        rom, rsha = assemble_to_rom(name, asm, d_arch)
        tasks.append({
            "run_id": name, "phase": "waveforms", "group": name, "round": 1,
            "bench_id": name, "cfg_label": clbl, "vvp_cfg": vcfg, "op_kind": okind,
            "rom_hex": str(rom), "rom_sha256": rsha, "max_cyc": 50000, "timeout_s": 60,
            "expected_n_ops": nops, "expected_aux": aux,
            "expected_mc_hits": eh, "expected_mc_misses": em, "expected_mc_refills": er,
            "vcd_archive": str(d_arch / f"{name}.vcd"), "vcd_lite": True,
            "ckpt_path": str(CKPT_DIR / "waveforms" / f"{name}.json"),
            "log_path": str(LOG_DIR / "waveforms" / f"{name}.log"),
            "archive_log": str(d_arch / f"{name}.log"),
        })
    return tasks


def build_error_sv_tasks():
    """Phase 7: Controlled single-variable experiments explaining integer vs paper decimal cycles."""
    d_arch = ARCHIVE / "15_误差分析"
    specs = [
        # A. Cold start (wu=0) vs warm (wu=1000) across scales N=10, 30, 100, 1000
        ("sv_cold_ldmeta_n10_wu0", gen_ldmeta_hit(10, 0), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 10, "0x20000000", 9, 1, 1),
        ("sv_cold_ldmeta_n30_wu0", gen_ldmeta_hit(30, 0), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 30, "0x20000000", 29, 1, 1),
        ("sv_cold_ldmeta_n100_wu0", gen_ldmeta_hit(100, 0), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 100, "0x20000000", 99, 1, 1),
        ("sv_cold_ldmeta_n1000_wu0", gen_ldmeta_hit(1000, 0), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 1000, "0x20000000", 999, 1, 1),
        ("sv_cold_lw_n30_wu0", gen_checked_ls_hit(False, False, 30, 0), "sehtag_wrap", "SEHTAG_WRAP", "lw", 30, "0x13572468", 30, 0, 0),  # NOTE: sw a2,0(s0) before loop warms s0!
        # B. Timing boundary: `li t0, N` inside vs outside x31 window (N=100 vs N=10000)
        ("sv_bnd_init_in_ldmeta_n100", gen_ldmeta_hit(100, 100, init_in_window=True), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 100, "0x20000000", 100, 0, 0),
        ("sv_bnd_init_in_ldmeta_n10000", gen_ldmeta_hit(10000, 1000, init_in_window=True), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 10000, "0x20000000", 10000, 0, 0),
        ("sv_bnd_init_in_lw_n10000", gen_checked_ls_hit(False, False, 10000, 1000, init_in_window=True), "sehtag_wrap", "SEHTAG_WRAP", "lw", 10000, "0x13572468", 10000, 0, 0),
        # C. Natural LRU mixed hit/miss ratio (ZERO artificial waits): 1 miss + 29 hits = 3.33% miss -> 2.1000 cyc/op!
        ("sv_mix_3p33pct_lw_n2700", gen_mixed_hit_miss_rate(10, 29, False, False), "sehtag_wrap", "SEHTAG_WRAP", "lw", 2700, "0x24681357", 2610, 90, 90),
        ("sv_mix_3p33pct_sw_n2700", gen_mixed_hit_miss_rate(10, 29, False, True), "sehtag_wrap", "SEHTAG_WRAP", "sw", 2700, "0x24681357", 2610, 90, 90),
        ("sv_mix_3p33pct_ldmeta_n2700", gen_mixed_hit_miss_rate(10, 29, True, False), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 2700, "0x20000200", 2610, 90, 90),
        # D. Scaling ladder N=100, 1000, 10000 (comparing against full-scale 100,000 / 99,999)
        ("sv_scale_ldmeta_hit_n100", gen_ldmeta_hit(100, 100), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 100, "0x20000000", 100, 0, 0),
        ("sv_scale_ldmeta_hit_n10000", gen_ldmeta_hit(10000, 1000), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 10000, "0x20000000", 10000, 0, 0),
        ("sv_scale_ldmeta_miss_n90", gen_ldmeta_miss(10, 12, False), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 90, "0x20000200", 0, 90, 90),
        ("sv_scale_ldmeta_miss_n9999", gen_ldmeta_miss(1111, 112, False), "sehtag_wrap", "SEHTAG_WRAP", "ldmeta", 9999, "0x20000200", 0, 9999, 9999),
    ]
    tasks = []
    for name, asm, vcfg, clbl, okind, nops, aux, eh, em, er in specs:
        rom, rsha = assemble_to_rom(name, asm, d_arch)
        tasks.append({
            "run_id": name, "phase": "error_sv", "group": name, "round": 1,
            "bench_id": name, "cfg_label": clbl, "vvp_cfg": vcfg, "op_kind": okind,
            "rom_hex": str(rom), "rom_sha256": rsha, "max_cyc": 500000, "timeout_s": 120,
            "expected_n_ops": nops, "expected_aux": aux,
            "expected_mc_hits": eh, "expected_mc_misses": em, "expected_mc_refills": er,
            "ckpt_path": str(CKPT_DIR / "error_sv" / f"{name}.json"),
            "log_path": str(LOG_DIR / "error_sv" / f"{name}.log"),
            "archive_log": str(d_arch / f"{name}.log"),
        })
    return tasks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["fast_reg", "core120", "base_ctrl", "miss100k_1", "miss100k_20", "waveforms", "error_sv"])
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--rounds", type=int, default=20)
    args = ap.parse_args()

    if args.mode == "fast_reg":
        tasks = build_fast_reg_tasks()
        execute_batch(tasks, min(args.workers, 4), "Phase 2: Fast Regression (N=1000/999)")
    elif args.mode == "core120":
        tasks = build_core120_tasks()
        execute_batch(tasks, min(args.workers, 4), "Phase 3: Core 120 Full-Scale RTL Simulations")
    elif args.mode == "base_ctrl":
        tasks = build_base_ctrl_tasks(rounds=args.rounds)
        execute_batch(tasks, min(args.workers, 4), f"Phase 3b: Full-Scale BASE & Empty-Loop Controls ({args.rounds} rounds)")
    elif args.mode == "miss100k_1":
        tasks = build_miss100k_tasks(rounds=1)
        execute_batch(tasks, min(args.workers, 3), "Phase 4a: Exact 100,000-op Miss 1-Round Verification")
    elif args.mode == "miss100k_20":
        tasks = build_miss100k_tasks(rounds=20)
        execute_batch(tasks, min(args.workers, 4), "Phase 4b: Exact 100,000-op Miss 20-Round Full-Scale Supplementary")
    elif args.mode == "waveforms":
        tasks = build_waveform_tasks()
        execute_batch(tasks, min(args.workers, 3), "Phase 6: Representative Compact VCD Waveforms")
    elif args.mode == "error_sv":
        tasks = build_error_sv_tasks()
        execute_batch(tasks, min(args.workers, 3), "Phase 7: Controlled Single-Variable Integer vs Decimal Diagnostics")


if __name__ == "__main__":
    main()
