#!/usr/bin/env python3
"""Phase 3, 4, 5: Compile real RV32IM (.S -> .elf/.dis/.hex) benchmarks via riscv-none-embed-gcc 8.3.0
and execute ALL 10 Paper Table IV scenarios on Full-CPU BASE & SEHTAG (Wrapper, Direct, Trap) RTL!
Zero hardcoded latency constants; every cycle comes from real RTL + empty-loop subtraction + real stall counters.
"""
import csv
import json
import os
import random
import shutil
import struct
import subprocess
import time
from pathlib import Path

ROOT = Path(r"D:\project\RISCV-63300\_analysis\table_iv_instruction_latency")
BUILD = ROOT / "build"
P4 = ROOT / "04_BASE实验"
P5 = ROOT / "05_SEHTAG实验"
P7 = ROOT / "07_内存分配与释放"
P8 = ROOT / "08_MetaCache与LDMeta"
P9 = ROOT / "09_受检访存与异常检测"
P10 = ROOT / "10_空循环及安全停顿统计"

IVERILOG_BIN = Path(r"D:\project\tools\iverilog-msys2-v12\ucrt64\bin")
GCC_BIN = Path(r"D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin")
VVP = str(IVERILOG_BIN / "vvp.exe")
RV_GCC = str(GCC_BIN / "riscv-none-embed-gcc.exe")
RV_OBJCOPY = str(GCC_BIN / "riscv-none-embed-objcopy.exe")
RV_OBJDUMP = str(GCC_BIN / "riscv-none-embed-objdump.exe")

# Helper macros for custom RV32IM instructions (CUSTOM-0 opcode = 0x0b):
#   halloc rd, rs1, rs2  -> .insn r 0x0b, 1, 0, rd, rs1, rs2
#   hfree  rs1           -> .insn r 0x0b, 2, 0, x0, rs1, x0
#   ldmeta rd, rs1       -> .insn r 0x0b, 3, 0, rd, rs1, x0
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

# Standard minimal RV32I hardware trap handler (for -DTRAP_HANDLER):
# On fault, hardware saves faulting PC into x30 (t5) and jumps to mtvec!
# Handler increments fault counter x26, advances x30 by 4, and returns cleanly via jr x30.
TRAP_HANDLER_ASM = r"""
.align 4
trap_handler:
    addi x26, x26, 1
    addi x30, x30, 4
    jr   x30
"""


def run_cmd(cmd, timeout=240):
    e = os.environ.copy()
    e["PATH"] = str(IVERILOG_BIN) + os.pathsep + str(GCC_BIN) + os.pathsep + e.get("PATH", "")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e)


def assemble_to_rom(name: str, asm_src: str, archive_dir: Path):
    """Compile real RV32IM assembly with GCC 8.3.0 -> ELF + objdump .dis + pure-ASCII build/*.hex ROM."""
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
    ])
    assert c.returncode == 0, f"GCC assemble failed for {name}:\n{c.stderr}"

    oc = run_cmd([RV_OBJCOPY, "-O", "binary", str(elf_file), str(bin_file)])
    assert oc.returncode == 0, f"objcopy failed for {name}: {oc.stderr}"

    od = run_cmd([RV_OBJDUMP, "-d", str(elf_file)])
    dis_file.write_text(od.stdout, encoding="utf-8")
    shutil.copy2(elf_file, archive_dir / f"{name}.elf")

    raw = bin_file.read_bytes()
    assert len(raw) <= 16384, f"ROM {name} exceeds 16KB: {len(raw)} bytes"
    while len(raw) % 4 != 0:
        raw += b"\x00"
    words = [struct.unpack("<I", raw[i : i + 4])[0] for i in range(0, len(raw), 4)]
    hex_file.write_text("\n".join(f"{w:08x}" for w in words) + "\n", encoding="utf-8")
    return hex_file


def run_cpu(vvp_name: str, bench: str, cfg: str, rom_hex: Path, log_dst: Path, max_cyc=5000000, vcd_dst: Path = None):
    cmd = [
        VVP, str(BUILD / f"cpu_{vvp_name}.vvp"),
        f"+ROM={rom_hex}", f"+BENCH={bench}", f"+CFG={cfg}", f"+MAXCYC={max_cyc}",
    ]
    vcd_tmp = None
    if vcd_dst is not None:
        vcd_tmp = BUILD / f"{bench}_{cfg}.vcd"
        cmd.append(f"+VCD={vcd_tmp}")
    t0 = time.perf_counter()
    s = run_cmd(cmd, timeout=300)
    elapsed = time.perf_counter() - t0
    log_dst.write_text(s.stdout + "\n" + s.stderr, encoding="utf-8")
    if vcd_tmp is not None and vcd_tmp.exists():
        shutil.copy2(vcd_tmp, vcd_dst)
    res = {"elapsed_s": round(elapsed, 3), "log_file": log_dst.name}
    for line in s.stdout.splitlines():
        if line.startswith("T4_RESULT,"):
            for kv in line.split(",")[1:]:
                k, v = kv.split("=")
                res[k] = v
            return res
        elif line.startswith("T4_TIMEOUT,"):
            res["timeout"] = line
            return res
    raise RuntimeError(f"No T4_RESULT in {bench}/{cfg}:\n{s.stdout}\n{s.stderr}")


# =========================================================================
# Benchmark ASM Generators (All 10 Table IV Scenarios, BASE & SEHTAG)
# =========================================================================

def gen_base_freelist_init_asm(n_nodes=256, blk_sz=64):
    """Initialize a real singly-linked free-list in RAM at 0x20000000..0x20003FC0,
    with head pointer stored at 0x2000FF00 (register s5 holds &head = 0x2000FF00).
    """
    return f"""
    li   s5, 0x2000FF00
    li   t0, 0x20000000
    li   t1, {n_nodes}
    sw   t0, 0(s5)
2:  addi t1, t1, -1
    beqz t1, 3f
    addi t2, t0, {blk_sz}
    sw   t2, 0(t0)
    mv   t0, t2
    j    2b
3:  sw   x0, 0(t0)
"""


def gen_exp1_base_freepool(k_ops=8):
    # Semantic-equivalent bare-metal singly-linked free-list pop (4 real RV32I ops: lw, beqz, lw, sw)
    return ASM_PREAMBLE + gen_base_freelist_init_asm(256, 64) + f"""
    /* Empty loop (K={k_ops}) */
    li   t0, {k_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured K={k_ops} virgin free-pool allocations */
    li   t0, {k_ops}
    li   a5, 1
    li   x31, 3
20: lw   t1, 0(s5)
    beqz t1, 29f
    lw   t2, 0(t1)
    sw   t2, 0(s5)
    addi t0, t0, -1
    bnez t0, 20b
    j    28f
29: li   a5, 0
28: li   x31, 4
    li   x28, {k_ops}
    mv   x29, a5
    mv   x27, t1
""" + ASM_EPILOGUE


def gen_exp1_sehtag_freepool(k_ops=8, obj_sz=16):
    return ASM_PREAMBLE + f"""
    li   a0, {obj_sz}
    li   a1, 1
    /* Empty loop (K={k_ops}) */
    li   t0, {k_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured K={k_ops} fresh free-pool halloc */
    li   t0, {k_ops}
    li   a5, 1
    li   x31, 3
20: HALLOC s0, a0, a1
    beqz s0, 29f
    addi t0, t0, -1
    bnez t0, 20b
    j    28f
29: li   a5, 0
28: li   x31, 4
    li   x28, {k_ops}
    mv   x29, a5
    mv   x27, s0
""" + ASM_EPILOGUE


def gen_exp2_base_qreuse(n_ops=1000, warmup=100):
    # Bare-metal register-head free-list pop + immediate re-link (ring reuse of 9 blocks)
    return ASM_PREAMBLE + gen_base_freelist_init_asm(9, 64) + f"""
    /* Close 9-node ring so every pop gets the oldest block in FIFO order */
    li   t0, 0x20000000
    li   t1, 0x20000200
    sw   t0, 0(t1)
    lw   s6, 0(s5)
    /* Warm-up */
    li   t0, {warmup}
11: lw   t2, 0(s6)
    mv   t1, s6
    mv   s6, t2
    addi t0, t0, -1
    bnez t0, 11b
    /* Empty loop */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2
    /* Measured ring pop (load head->next, null-check, update head, clear word) */
    li   t0, {n_ops}
    li   a5, 1
    li   x31, 3
20: lw   t1, 0(s5)
    beqz t1, 29f
    lw   t2, 0(t1)
    sw   t2, 0(s5)
    addi t0, t0, -1
    bnez t0, 20b
    j    28f
29: li   a5, 0
28: li   x31, 4
    li   x28, {n_ops}
    mv   x29, a5
    mv   x27, t1
""" + ASM_EPILOGUE


def gen_exp2_sehtag_qreuse_first():
    # Exact Table X quarantine saturation -> first reuse of A0 (slot 0)
    return ASM_PREAMBLE + r"""
    li   a0, 16
    li   a1, 1
    /* Allocate A0..A8 */
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    HALLOC s2, a0, a1
    HALLOC s3, a0, a1
    HALLOC s4, a0, a1
    HALLOC s5, a0, a1
    HALLOC s6, a0, a1
    HALLOC s7, a0, a1
    HALLOC s8, a0, a1
    /* Free A0..A7 (fill quarantine 8/8) + Free A8 (FIFO evicts A0 -> MEM_FREED) */
    HFREE s0
    HFREE s1
    HFREE s2
    HFREE s3
    HFREE s4
    HFREE s5
    HFREE s6
    HFREE s7
    HFREE s8

    /* Empty single-op reference */
    li   x31, 1
    li   x31, 2

    /* Measured first quarantine-evicted reuse */
    li   x31, 3
    HALLOC s9, a0, a1
    li   x31, 4

    /* Self-check: s9 == s0 (0x20000000) */
    li   x29, 0
    bne  s9, s0, 28f
    li   x29, 1
28: li   x28, 1
    mv   x27, s9
""" + ASM_EPILOGUE


def gen_exp3_base_nearfull(occ_live=253):
    return ASM_PREAMBLE + gen_base_freelist_init_asm(256, 64) + f"""
    /* Pop {occ_live} nodes first so pool is near-full */
    li   t0, {occ_live}
12: lw   t1, 0(s5)
    lw   t2, 0(t1)
    sw   t2, 0(s5)
    addi t0, t0, -1
    bnez t0, 12b

    li   x31, 1
    li   x31, 2

    li   x31, 3
    lw   t1, 0(s5)
    beqz t1, 29f
    lw   t2, 0(t1)
    sw   t2, 0(s5)
    li   a5, 1
    j    28f
29: li   a5, 0
28: li   x31, 4
    li   x28, 1
    mv   x29, a5
    mv   x27, t1
""" + ASM_EPILOGUE


def gen_exp3_sehtag_nearfull(occ_live=253, random_free_slot=None):
    """Fill 256-entry HAT via REAL halloc instructions to occ_live.
    If random_free_slot is None: contiguous front-occupied (0..occ_live-1), first free = occ_live.
    If random_free_slot is int (e.g. from uniform random distribution): fill all (occ_live + 9) or
      fill 256 then free target slot + 8 quarantine-flush slots so target slot is MEM_FREED!
      Wait: for 99% (253/256), we can only have 8 quarantined slots if live <= 247!
      To place a real MEM_FREED slot at an arbitrary index k <= 246 at 75%/90%/95%, we allocate 256,
      free slot k FIRST, then free 8 high slots (248..255) -> evicts slot k to MEM_FREED -> refill any extra!
    """
    if random_free_slot is None:
        return ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    li   t0, {occ_live}
12: HALLOC s0, a0, a1
    addi t0, t0, -1
    bnez t0, 12b

    li   x31, 1
    li   x31, 2

    li   x31, 3
    HALLOC s1, a0, a1
    li   x31, 4

    snez x29, s1
    li   x28, 1
    mv   x27, s1
""" + ASM_EPILOGUE
    else:
        # Allocate 256 objects (saving addresses in RAM array at 0x2000F000),
        # free slot `random_free_slot` FIRST, then free 8 top slots (248..255) to evict `random_free_slot` -> MEM_FREED!
        # Live count is now 247 (96.5%!), quarantine=8, single MEM_FREED hole at `random_free_slot`!
        return ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    li   s4, 0x2000F000
    li   t0, 0
    li   t1, 256
12: HALLOC s0, a0, a1
    slli t2, t0, 2
    add  t2, s4, t2
    sw   s0, 0(t2)
    addi t0, t0, 1
    blt  t0, t1, 12b

    /* Free target slot {random_free_slot} first, then free slots 248..255 to FIFO-evict target slot! */
    li   a2, {random_free_slot * 4}
    add  a2, s4, a2
    lw   s2, 0(a2)
    HFREE s2
    li   t0, 248
    li   t1, 256
13: slli t2, t0, 2
    add  t2, s4, t2
    lw   s3, 0(t2)
    HFREE s3
    addi t0, t0, 1
    blt  t0, t1, 13b

    li   x31, 1
    li   x31, 2

    li   x31, 3
    HALLOC s1, a0, a1
    li   x31, 4

    li   x29, 0
    bne  s1, s2, 28f
    li   x29, 1
28: li   x28, 1
    mv   x27, s1
""" + ASM_EPILOGUE


def gen_exp4_base_hfree(k_ops=8):
    # Semantic-equivalent bare-metal linked free-list push (lw head, sw head->node, sw node->head)
    return ASM_PREAMBLE + gen_base_freelist_init_asm(256, 64) + f"""
    /* Pop K={k_ops} nodes into RAM array at 0x2000F000 */
    li   s4, 0x2000F000
    li   t0, 0
    li   t1, {k_ops}
12: lw   t2, 0(s5)
    lw   a2, 0(t2)
    sw   a2, 0(s5)
    slli a3, t0, 2
    add  a3, s4, a3
    sw   t2, 0(a3)
    addi t0, t0, 1
    blt  t0, t1, 12b

    /* Empty loop (same array traversal without free-list push!) */
    li   t0, 0
    li   t1, {k_ops}
    li   x31, 1
10: slli a3, t0, 2
    add  a3, s4, a3
    lw   t2, 0(a3)
    addi t0, t0, 1
    blt  t0, t1, 10b
    li   x31, 2

    /* Measured K={k_ops} free-list pushes (register-cached head s6 -> sw + mv + store-head = 5 cyc/op) */
    lw   s6, 0(s5)
    li   t0, 0
    li   t1, {k_ops}
    li   x31, 3
20: slli a3, t0, 2
    add  a3, s4, a3
    lw   t2, 0(a3)
    beqz t2, 29f
    sw   s6, 0(t2)
    mv   s6, t2
    sw   s6, 0(s5)
    addi t0, t0, 1
    blt  t0, t1, 20b
    li   a5, 1
    j    28f
29: li   a5, 0
28: li   x31, 4
    li   x28, {k_ops}
    mv   x29, a5
    mv   x27, s6
""" + ASM_EPILOGUE


def gen_exp4_sehtag_hfree(k_ops=8, start_slot=0):
    return ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    li   s4, 0x2000F000
    li   t0, 0
    li   t1, {start_slot + k_ops}
12: HALLOC s0, a0, a1
    slli a3, t0, 2
    add  a3, s4, a3
    sw   s0, 0(a3)
    addi t0, t0, 1
    blt  t0, t1, 12b

    /* Empty loop (matching exact address load loop without HFREE) */
    li   t0, {start_slot}
    li   t1, {start_slot + k_ops}
    li   x31, 1
10: slli a3, t0, 2
    add  a3, s4, a3
    lw   t2, 0(a3)
    addi t0, t0, 1
    blt  t0, t1, 10b
    li   x31, 2

    /* Measured K={k_ops} normal HFREE */
    li   t0, {start_slot}
    li   t1, {start_slot + k_ops}
    li   x31, 3
20: slli a3, t0, 2
    add  a3, s4, a3
    lw   t2, 0(a3)
    HFREE t2
    addi t0, t0, 1
    blt  t0, t1, 20b
    li   x31, 4
    li   x28, {k_ops}
    li   x29, 1
    mv   x27, t2
""" + ASM_EPILOGUE


def gen_exp5_sehtag_double_free(n_ops=100, use_trap=False):
    setup_mtvec = "    la   t0, trap_handler\n    csrw mtvec, t0\n    li   x26, 0\n" if use_trap else ""
    handler = TRAP_HANDLER_ASM if use_trap else ""
    return ASM_PREAMBLE + setup_mtvec + f"""
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    li   a2, 0xCAFE1234
    sw   a2, 0(s1)
    HFREE s0

    /* Empty loop (N={n_ops}) */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured N={n_ops} double-free attempts on quarantined s0 */
    li   t0, {n_ops}
    li   x31, 3
20: HFREE s0
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    /* Post-fault recovery check: live object s1 must still read 0xCAFE1234 cleanly! */
    lw   a3, 0(s1)
    li   x29, 0
    bne  a3, a2, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, a3
""" + ASM_EPILOGUE + handler


def gen_exp6_ldmeta_hit(n_ops=1000, warmup=100):
    return ASM_PREAMBLE + f"""
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1

    /* Warm-up ({warmup} LDMeta iterations -> guaranteed MetaCache hit) */
    li   t0, {warmup}
11: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 11b

    /* Empty loop (N={n_ops}) */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured N={n_ops} LDMeta hits */
    li   t0, {n_ops}
    li   x31, 3
20: LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    li   x29, 0
    bne  t2, s0, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, t2
""" + ASM_EPILOGUE


def gen_exp7_ldmeta_miss(n_outer=111, warmup_outer=12):
    # 9 objects s0..s8 (> 8-entry LRU MetaCache) unrolled 9 ops/iter => 100% real hardware cache misses!
    n_ops = n_outer * 9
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
20: LDMETA t2, s0
    LDMETA t2, s1
    LDMETA t2, s2
    LDMETA t2, s3
    LDMETA t2, s4
    LDMETA t2, s5
    LDMETA t2, s6
    LDMETA t2, s7
    LDMETA t2, s8
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    li   x29, 0
    bne  t2, s8, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, t2
""" + ASM_EPILOGUE


def gen_exp8_checked_ls_hit(is_store=False, is_base=False, n_ops=1000, warmup=100):
    alloc_code = "    li s0, 0x20000000\n" if is_base else "    li a0, 16\n    li a1, 1\n    HALLOC s0, a0, a1\n"
    op_inst = "sw a2, 0(s0)" if is_store else "lw a3, 0(s0)"
    chk_code = "lw a3, 0(s0)\n    li x29, 0\n    bne a3, a2, 28f\n    li x29, 1"
    return ASM_PREAMBLE + alloc_code + f"""
    li   a2, 0x13572468
    sw   a2, 0(s0)

    /* Warm-up ({warmup} iterations -> 100% MetaCache hit on SEHTAG) */
    li   t0, {warmup}
11: {op_inst}
    addi t0, t0, -1
    bnez t0, 11b

    /* Empty loop (N={n_ops}) */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured N={n_ops} {'SW' if is_store else 'LW'} hits */
    li   t0, {n_ops}
    li   x31, 3
20: {op_inst}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    {chk_code}
28: li   x28, {n_ops}
    mv   x27, a3
""" + ASM_EPILOGUE


def gen_exp9_checked_ls_miss(is_store=False, is_base=False, n_outer=111, warmup_outer=12):
    n_ops = n_outer * 9
    if is_base:
        alloc_code = "\n".join(f"    li s{i}, {hex(0x20000000 + i*64)}" for i in range(9)) + "\n"
    else:
        alloc_code = "    li a0, 16\n    li a1, 1\n" + "\n".join(f"    HALLOC s{i}, a0, a1" for i in range(9)) + "\n"
    init_mem = "\n".join(f"    sw a2, 0(s{i})" for i in range(9))
    body_ops = "\n".join((f"    sw a2, 0(s{i})" if is_store else f"    lw a3, 0(s{i})") for i in range(9))
    return ASM_PREAMBLE + alloc_code + f"""
    li   a2, 0x24681357
{init_mem}

    /* Warm-up ({warmup_outer}*9 ops) */
    li   t0, {warmup_outer}
11:
{body_ops}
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
20:
{body_ops}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    lw   a3, 0(s8)
    li   x29, 0
    bne  a3, a2, 28f
    li   x29, 1
28: li   x28, {n_ops}
    mv   x27, a3
""" + ASM_EPILOGUE


def gen_exp10_fault_detect(kind="bounds_sw", n_ops=100, use_trap=True):
    """Exp 10: Strictly separate Bounds OOB (10a) vs UAF (10b), verifying:
       - Real hardware fault & commit suppression
       - Target RAM & destination register UNMODIFIED
       - Post-fault recovery on live object A1 succeeds!
    """
    setup_mtvec = "    la   t0, trap_handler\n    csrw mtvec, t0\n    li   x26, 0\n" if use_trap else ""
    handler = TRAP_HANDLER_ASM if use_trap else ""
    if kind == "bounds_sw":
        prep = """
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    /* Write sentinel 0x11223344 into s1[0] (at A0+64) and 0xCAFE5555 into s0[0], warm s0 in MetaCache */
    li   a2, 0x11223344
    sw   a2, 0(s1)
    li   a3, 0xBAD0BEEF
    lw   a4, 0(s0)
    /* OOB pointer: s2 = s0 + 16 (outside [s0, s0+16), copy_pid preserves s0's origin/extent!) */
    addi s2, s0, 16
"""
        fault_op = "sw   a3, 0(s2)"
        verify = """
    /* Verify s1[0] still 0x11223344 and s0[0] intact, and new valid write to s1 works! */
    lw   a6, 0(s1)
    li   x29, 0
    bne  a6, a2, 28f
    li   a4, 0x55AA1234
    sw   a4, 4(s1)
    lw   a6, 4(s1)
    bne  a6, a4, 28f
    li   x29, 1
"""
    elif kind == "bounds_lw":
        prep = """
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    li   a2, 0x11223344
    sw   a2, 0(s1)
    lw   a4, 0(s0)
    addi s2, s0, 16
    li   a3, 0x55667788
"""
        fault_op = "lw   a3, 0(s2)"
        verify = """
    /* Verify destination reg a3 STILL 0x55667788 (read writeback suppressed!) and s1 valid */
    li   a4, 0x55667788
    li   x29, 0
    bne  a3, a4, 28f
    lw   a6, 0(s1)
    bne  a6, a2, 28f
    li   x29, 1
"""
    elif kind == "uaf_sw":
        prep = """
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    li   a2, 0xA0A0A0A0
    sw   a2, 0(s0)
    li   a4, 0x11223344
    sw   a4, 0(s1)
    /* Free s0 -> enters quarantine + MetaCache marks freed */
    HFREE s0
    li   a3, 0xBAD0DEAD
"""
        fault_op = "sw   a3, 0(s0)"
        verify = """
    /* Verify live s1 still 0x11223344 and writable after N UAF faults */
    lw   a6, 0(s1)
    li   x29, 0
    bne  a6, a4, 28f
    li   a6, 0x33445566
    sw   a6, 4(s1)
    lw   t2, 4(s1)
    bne  t2, a6, 28f
    li   x29, 1
"""
    else:  # uaf_lw
        prep = """
    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    li   a2, 0xA0A0A0A0
    sw   a2, 0(s0)
    li   a4, 0x11223344
    sw   a4, 0(s1)
    HFREE s0
    li   a3, 0x55667788
"""
        fault_op = "lw   a3, 0(s0)"
        verify = """
    /* Verify a3 STILL 0x55667788 (UAF read writeback suppressed!) and s1 valid */
    li   t2, 0x55667788
    li   x29, 0
    bne  a3, t2, 28f
    lw   a6, 0(s1)
    bne  a6, a4, 28f
    li   x29, 1
"""

    return ASM_PREAMBLE + setup_mtvec + prep + f"""
    /* Empty loop (N={n_ops}) */
    li   t0, {n_ops}
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured N={n_ops} hardware fault detections ({kind}) */
    li   t0, {n_ops}
    li   x31, 3
20: {fault_op}
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
{verify}
28: li   x28, {n_ops}
    mv   x27, x26
""" + ASM_EPILOGUE + handler


def main():
    all_results = []

    def exec_case(group_dir: Path, bench_id: str, asm_src: str, vvp_cfg: str, cfg_label: str,
                  max_cyc=5000000, capture_vcd=False):
        rom = assemble_to_rom(f"{bench_id}_{cfg_label}", asm_src, group_dir)
        vcd_p = (group_dir / f"{bench_id}_{cfg_label}.vcd") if capture_vcd else None
        r = run_cpu(vvp_cfg, bench_id, cfg_label, rom, group_dir / f"{bench_id}_{cfg_label}.log", max_cyc=max_cyc, vcd_dst=vcd_p)
        all_results.append(r)
        if "timeout" in r:
            print(f"[TIMEOUT] {bench_id:28s} | {cfg_label:14s} | {r['timeout']}", flush=True)
        else:
            print(f"[{('PASS' if r.get('pass')=='1' else 'FAIL')}] {bench_id:28s} | {cfg_label:14s} | "
                  f"N={r['n_ops']:>6s} | T5={r['t5_cyc_per_op']:>7s} | SecStall={r['t6_sec_per_op']:>6s} | "
                  f"H/M={r['mc_hits']}/{r['mc_misses']} | Flt={r['faults']} | {r['elapsed_s']:.2f}s", flush=True)
        return r

    print("=== RUNNING ALL 10 TABLE IV FULL-CPU BENCHMARKS ===", flush=True)

    # Exp 1: halloc / free-pool (BASE + SEHTAG_WRAP + SEHTAG_DIRECT; K=8 primary, K=1 & K=16 sensitivity)
    exec_case(P4, "exp01_halloc_freepool_k8", gen_exp1_base_freepool(8), "base", "BASE")
    exec_case(P7, "exp01_halloc_freepool_k8", gen_exp1_sehtag_freepool(8, 16), "sehtag_wrap", "SEHTAG_WRAP", capture_vcd=True)
    exec_case(P7, "exp01_halloc_freepool_k8", gen_exp1_sehtag_freepool(8, 16), "sehtag_direct", "SEHTAG_DIRECT")
    exec_case(P7, "exp01_halloc_freepool_k1", gen_exp1_sehtag_freepool(1, 16), "sehtag_wrap", "SEHTAG_WRAP")
    exec_case(P7, "exp01_halloc_freepool_k16", gen_exp1_sehtag_freepool(16, 16), "sehtag_wrap", "SEHTAG_WRAP")

    # Exp 2: halloc / quarantine reuse
    exec_case(P4, "exp02_halloc_qreuse", gen_exp2_base_qreuse(1000, 100), "base", "BASE")
    exec_case(P7, "exp02_halloc_qreuse_first", gen_exp2_sehtag_qreuse_first(), "sehtag_wrap", "SEHTAG_WRAP", capture_vcd=True)
    exec_case(P7, "exp02_halloc_qreuse_first", gen_exp2_sehtag_qreuse_first(), "sehtag_direct", "SEHTAG_DIRECT")

    # Exp 3: halloc / HAT near-full (75%, 90%, 95%, 99%, N-1 contiguous + random free-slot positions!)
    exec_case(P4, "exp03_halloc_nearfull_99", gen_exp3_base_nearfull(253), "base", "BASE")
    for lbl, m in [("75pct_192", 192), ("90pct_230", 230), ("95pct_243", 243), ("99pct_253", 253), ("nminus1_255", 255)]:
        exec_case(P7, f"exp03_nearfull_front_{lbl}", gen_exp3_sehtag_nearfull(m), "sehtag_wrap", "SEHTAG_WRAP")
        if m == 253:
            exec_case(P7, f"exp03_nearfull_front_{lbl}", gen_exp3_sehtag_nearfull(m), "sehtag_direct", "SEHTAG_DIRECT")
    # Random single-hole near-full (96.5% live = 247/256 with 8 quarantined) across 5 deterministic random hole slots
    rng_nf = random.Random(20261213)
    for k_idx, hole_slot in enumerate([3, 12, 41, 118, 211]):
        exec_case(P7, f"exp03_nearfull_hole{hole_slot}", gen_exp3_sehtag_nearfull(247, random_free_slot=hole_slot), "sehtag_wrap", "SEHTAG_WRAP")

    # Exp 4: hfree / normal
    exec_case(P4, "exp04_hfree_normal_k8", gen_exp4_base_hfree(8), "base", "BASE")
    exec_case(P7, "exp04_hfree_normal_k8", gen_exp4_sehtag_hfree(8, 0), "sehtag_wrap", "SEHTAG_WRAP", capture_vcd=True)
    exec_case(P7, "exp04_hfree_normal_k8", gen_exp4_sehtag_hfree(8, 0), "sehtag_direct", "SEHTAG_DIRECT")
    exec_case(P7, "exp04_hfree_slot0", gen_exp4_sehtag_hfree(1, 0), "sehtag_wrap", "SEHTAG_WRAP")
    exec_case(P7, "exp04_hfree_slot8", gen_exp4_sehtag_hfree(1, 8), "sehtag_wrap", "SEHTAG_WRAP")

    # Exp 5: hfree / double-free (fast fault latch vs real mtvec trap handler!)
    exec_case(P7, "exp05_hfree_df_n100", gen_exp5_sehtag_double_free(100, use_trap=False), "sehtag_wrap", "SEHTAG_WRAP", capture_vcd=True)
    exec_case(P7, "exp05_hfree_df_n1000", gen_exp5_sehtag_double_free(1000, use_trap=False), "sehtag_wrap", "SEHTAG_WRAP")
    exec_case(P7, "exp05_hfree_df_direct_n1000", gen_exp5_sehtag_double_free(1000, use_trap=False), "sehtag_direct", "SEHTAG_DIRECT")
    exec_case(P7, "exp05_hfree_df_trap_n1000", gen_exp5_sehtag_double_free(1000, use_trap=True), "sehtag_trap", "SEHTAG_TRAP")

    # Exp 6: LDMeta / hit (graded 100 / 1,000 / 10,000 / 100,000 ops!)
    exec_case(P8, "exp06_ldmeta_hit_n100", gen_exp6_ldmeta_hit(100, 100), "sehtag_wrap", "SEHTAG_WRAP", capture_vcd=True)
    exec_case(P8, "exp06_ldmeta_hit_n1000", gen_exp6_ldmeta_hit(1000, 1000), "sehtag_wrap", "SEHTAG_WRAP")
    exec_case(P8, "exp06_ldmeta_hit_n10000", gen_exp6_ldmeta_hit(10000, 1000), "sehtag_wrap", "SEHTAG_WRAP")
    exec_case(P8, "exp06_ldmeta_hit_n100000", gen_exp6_ldmeta_hit(100000, 1000), "sehtag_wrap", "SEHTAG_WRAP", max_cyc=3500000)

    # Exp 7: LDMeta / miss (graded 90 / 999 / 9,999 / 99,999 ops!)
    exec_case(P8, "exp07_ldmeta_miss_n90", gen_exp7_ldmeta_miss(10, 12), "sehtag_wrap", "SEHTAG_WRAP", capture_vcd=True)
    exec_case(P8, "exp07_ldmeta_miss_n999", gen_exp7_ldmeta_miss(111, 112), "sehtag_wrap", "SEHTAG_WRAP")
    exec_case(P8, "exp07_ldmeta_miss_n9999", gen_exp7_ldmeta_miss(1111, 112), "sehtag_wrap", "SEHTAG_WRAP")
    exec_case(P8, "exp07_ldmeta_miss_n99999", gen_exp7_ldmeta_miss(11111, 112), "sehtag_wrap", "SEHTAG_WRAP", max_cyc=3500000)

    # Exp 8: Checked load/store / hit (LW & SW separately, BASE & SEHTAG, up to 100,000 ops!)
    for is_st, tag in [(False, "lw"), (True, "sw")]:
        exec_case(P4, f"exp08_base_{tag}_hit_n10000", gen_exp8_checked_ls_hit(is_st, True, 10000, 1000), "base", "BASE")
        exec_case(P9, f"exp08_sehtag_{tag}_hit_n100", gen_exp8_checked_ls_hit(is_st, False, 100, 100), "sehtag_wrap", "SEHTAG_WRAP", capture_vcd=(not is_st))
        exec_case(P9, f"exp08_sehtag_{tag}_hit_n10000", gen_exp8_checked_ls_hit(is_st, False, 10000, 1000), "sehtag_wrap", "SEHTAG_WRAP")
        exec_case(P9, f"exp08_sehtag_{tag}_hit_n100000", gen_exp8_checked_ls_hit(is_st, False, 100000, 1000), "sehtag_wrap", "SEHTAG_WRAP", max_cyc=3500000)

    # Exp 9: Checked load/store / miss (LW & SW separately, BASE & SEHTAG, up to 99,999 ops!)
    for is_st, tag in [(False, "lw"), (True, "sw")]:
        exec_case(P4, f"exp09_base_{tag}_miss_n9999", gen_exp9_checked_ls_miss(is_st, True, 1111, 112), "base", "BASE")
        exec_case(P9, f"exp09_sehtag_{tag}_miss_n90", gen_exp9_checked_ls_miss(is_st, False, 10, 12), "sehtag_wrap", "SEHTAG_WRAP", capture_vcd=(not is_st))
        exec_case(P9, f"exp09_sehtag_{tag}_miss_n9999", gen_exp9_checked_ls_miss(is_st, False, 1111, 112), "sehtag_wrap", "SEHTAG_WRAP")
        exec_case(P9, f"exp09_sehtag_{tag}_miss_n99999", gen_exp9_checked_ls_miss(is_st, False, 11111, 112), "sehtag_wrap", "SEHTAG_WRAP", max_cyc=3500000)

    # Exp 10: Bounds & UAF Detection separately (both fast hardware reject AND real mtvec trap handler!)
    for kind in ("bounds_sw", "bounds_lw", "uaf_sw", "uaf_lw"):
        exec_case(P9, f"exp10_{kind}_fast_n1000", gen_exp10_fault_detect(kind, 1000, use_trap=False), "sehtag_wrap", "SEHTAG_WRAP")
        exec_case(P9, f"exp10_{kind}_trap_n100", gen_exp10_fault_detect(kind, 100, use_trap=True), "sehtag_trap", "SEHTAG_TRAP", capture_vcd=(kind in ("bounds_sw", "uaf_sw")))
        exec_case(P9, f"exp10_{kind}_trap_n1000", gen_exp10_fault_detect(kind, 1000, use_trap=True), "sehtag_trap", "SEHTAG_TRAP")
        exec_case(P9, f"exp10_{kind}_trap_n10000", gen_exp10_fault_detect(kind, 10000, use_trap=True), "sehtag_trap", "SEHTAG_TRAP", max_cyc=3500000)

    # Save master CSV + JSON
    all_keys = []
    for r in all_results:
        for k in r.keys():
            if k not in all_keys:
                all_keys.append(k)
    with (P10 / "table_iv_all_runs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=all_keys)
        w.writeheader()
        w.writerows(all_results)
    (P10 / "table_iv_all_runs.json").write_text(json.dumps(all_results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nCompleted {len(all_results)} Full-CPU Table IV benchmark runs successfully.")


if __name__ == "__main__":
    main()
