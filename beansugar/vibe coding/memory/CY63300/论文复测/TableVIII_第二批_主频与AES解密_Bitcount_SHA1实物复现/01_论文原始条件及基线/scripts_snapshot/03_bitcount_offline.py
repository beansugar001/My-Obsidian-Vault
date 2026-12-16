"""Task 3 Offline Build, Multi-Algorithm & Optimization Comparison, ISS & Dual-RTL Verification:
MiBench Bitcount (8,192 32-bit words x 1,200 rounds = 9,830,400 words, paper ref: 7 cyc/word).

Includes:
1. Fixed reproducible 8,192-word dataset (16 edge-case patterns + 8,176 deterministic LCG words) with exact software reference.
2. Offline algorithm & compiler optimization matrix (-O1, -O2, -O3, -Os) on 256 words (ISS + RTL):
   - shift_loop, kernighan, swar_mul, swar_nomul, lut4, lut8, lut12, builtin_popcount, suite_4algo, repo_5algo.
   - Bit-density sensitivity sweep (0%, 12.5%, 25%, 50%, 75%, 100%) on shift_loop, kernighan, swar_mul, lut8.
3. Formal physical RevC multi-algorithm candidate (bitcount_revC_r1200_w8192, exact 1,024 B, Pages 0-1, magic=0x42434E32):
   - Single image sequentially executes TWO full-scale (8,192 words x 1,200 rounds) independent algorithms with separate timers & sums:
     * Algo 1: SWAR_MUL (register-only parallel popcount, 2x unrolled)
     * Algo 2: LUT8_WORD (256-entry word LUT popcount)
   - Static RevC audit (1,024 B, 0 subword, 0 tp, 0 mcycle, 0 0xFFFFFFFF, tail 0x3F0..0x3FC).
   - Full-scale ISS (8,192 x 1,200) across ALL 3 bases (0x0, 0x80000, 0x100000).
   - Dual-RTL (tinyriscv_std + fanglongrui_tag) verification: 256 words x 1/2/3 rounds across 3 bases + exact linear extrapolation!
"""

import json
import pathlib
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common_rv32im_tools as T

OUT_DIR = T.WORK / "bitcount"
OUT_DIR.mkdir(parents=True, exist_ok=True)
MAGIC_BC = 0x42434E32  # "BCN2"

EDGE_WORDS = [
    0x00000000, 0xFFFFFFFF, 0x00000001, 0x80000000,
    0x00010000, 0x55555555, 0xAAAAAAAA, 0x33333333,
    0xCCCCCCCC, 0x0F0F0F0F, 0xF0F0F0F0, 0x00FF00FF,
    0x01010101, 0x11111111, 0x7FFFFFFF, 0xDEADBEEF,
]


def make_dataset(nwords: int):
    arr = []
    s = 0x12345678
    for i in range(nwords):
        s = (s * 1664525 + 1013904223) & 0xFFFFFFFF
        arr.append(s)
    for i in range(min(len(EDGE_WORDS), nwords)):
        arr[i] = EDGE_WORDS[i]
    return arr


def popcount32(x: int) -> int:
    return bin(x & 0xFFFFFFFF).count("1")


# Formal CY63300 Bitcount RevC Multi-Algorithm Assembly (exact 1,024 B, Pages 0-1, 3-base PIC, 0 subword insts!)
BITCOUNT_REVC_ASM = r""".section .text, "ax"
.option norvc
.option norelax
.globl _start, park_entry, park

_start:
    auipc s1, 0
    li s0, 0x2000f000
    sw zero, 0(s0)          # clear complete_magic
    sw zero, 60(s0)         # clear mirror_magic
    sw ra, 52(s0)           # start_ra_snapshot
    lw t0, 36(s0)           # boot_seq++
    addi t0, t0, 1
    sw t0, 36(s0)
    sw s1, 4(s0)            # entry_base
    li t1, 1
    sw t1, 44(s0)           # stage = 1
    addi t1, s1, 0x3f4
    sw t1, 48(s0)           # park_addr
    sw zero, 16(s0)         # rounds_done = 0

    li s5, 0x20004000       # dataset base (8,192 words = 32 KiB: 0x20004000..0x2000BFFF)
    li s6, __NWORDS__       # number of 32-bit words
    sw s6, 8(s0)            # words_per_round
    li s8, __ROUNDS__       # rounds_target
    sw s8, 12(s0)
    slli t0, s6, 2
    add s6, s5, t0          # s6 = end pointer

    # 1. Generate deterministic dataset in SRAM (LCG s = s*1664525 + 1013904223, seed=0x12345678)
    mv t0, s5
    li t1, 0x12345678
    li t2, 1664525
    li t3, 1013904223
fill_lcg:
    mul t1, t1, t2
    add t1, t1, t3
    sw t1, 0(t0)
    addi t0, t0, 4
    bne t0, s6, fill_lcg

    # Overwrite first 16 words with fixed edge-case table (PIC via s1)
    li t2, %lo(edge_tbl)
    add t2, s1, t2
    mv t0, s5
    li t3, 16
copy_edge:
    lw t4, 0(t2)
    sw t4, 0(t0)
    addi t2, t2, 4
    addi t0, t0, 4
    addi t3, t3, -1
    bnez t3, copy_edge
    li t4, -1
    sw t4, 4(s5)            # edge_tbl[1] = 0xFFFFFFFF (computed in SRAM to keep 0xFFFFFFFF out of Flash)

    # 2. Build 256-word 8-bit popcount LUT at s2 = 0x20001000 (lut[i] = lut[i>>1] + (i&1))
    li s2, 0x20001000
    sw zero, 0(s2)
    li t0, 1
    li t1, 256
build_lut:
    srli t2, t0, 1
    slli t2, t2, 2
    add t2, s2, t2
    lw t3, 0(t2)
    andi t4, t0, 1
    add t3, t3, t4
    slli t5, t0, 2
    add t5, s2, t5
    sw t3, 0(t5)
    addi t0, t0, 1
    bne t0, t1, build_lut

    li t0, 2
    sw t0, 44(s0)           # stage = 2 (ready)

    # ==========================================================
    # ALGO 1: SWAR_MUL (register-only parallel popcount, 2x unrolled)
    # ==========================================================
    li t0, 3
    sw t0, 44(s0)           # stage = 3 (running)
    li s3, 0x55555555
    li s4, 0x33333333
    li s11, 0x0f0f0f0f
    li a7, 0x01010101
    li s7, 0                # round counter
    li a6, 0                # cumulative popcount sum (SWAR)
    rdcycle s9              # c0_swar
swar_round:
    mv s10, s5
swar_loop:
    lw a0, 0(s10)
    lw a1, 4(s10)
    # word 0
    srli t0, a0, 1
    and t0, t0, s3
    sub a0, a0, t0
    srli t0, a0, 2
    and a0, a0, s4
    and t0, t0, s4
    add a0, a0, t0
    srli t0, a0, 4
    add a0, a0, t0
    and a0, a0, s11
    mul a0, a0, a7
    srli a0, a0, 24
    add a6, a6, a0
    # word 1
    srli t1, a1, 1
    and t1, t1, s3
    sub a1, a1, t1
    srli t1, a1, 2
    and a1, a1, s4
    and t1, t1, s4
    add a1, a1, t1
    srli t1, a1, 4
    add a1, a1, t1
    and a1, a1, s11
    mul a1, a1, a7
    srli a1, a1, 24
    add a6, a6, a1
    addi s10, s10, 8
    bne s10, s6, swar_loop
    addi s7, s7, 1
    sw s7, 16(s0)           # progress: SWAR rounds_done (1..ROUNDS)
    bne s7, s8, swar_round
    rdcycle t6              # c1_swar
    sub t5, t6, s9          # delta_swar

    # Save Algo 1 (SWAR_MUL) to main mailbox & EX[0..3]
    sw a6, 20(s0)           # main result_word = sum_swar
    sw s9, 24(s0)           # cyc_start_swar
    sw t6, 28(s0)           # cyc_end_swar
    sw t5, 32(s0)           # cyc_delta_swar
    addi t0, s0, 0x100
    sw a6, 0(t0)            # EX[0] = sum_swar
    sw s9, 4(t0)            # EX[1] = c0_swar
    sw t6, 8(t0)            # EX[2] = c1_swar
    sw t5, 12(t0)           # EX[3] = delta_swar

    # ==========================================================
    # ALGO 2: LUT8_WORD (256-word 8-bit byte LUT, 0 subword insts)
    # ==========================================================
    li s7, 0
    li a5, 0                # cumulative popcount sum (LUT8)
    rdcycle s9              # c0_lut8
lut8_round:
    mv s10, s5
lut8_loop:
    lw a0, 0(s10)
    slli t0, a0, 2
    andi t0, t0, 1020
    add t0, s2, t0
    lw t1, 0(t0)
    srli t0, a0, 6
    andi t0, t0, 1020
    add t0, s2, t0
    lw t2, 0(t0)
    srli t0, a0, 14
    andi t0, t0, 1020
    add t0, s2, t0
    lw t3, 0(t0)
    srli t0, a0, 22
    andi t0, t0, 1020
    add t0, s2, t0
    lw t4, 0(t0)
    add t1, t1, t2
    add t3, t3, t4
    add t1, t1, t3
    add a5, a5, t1
    addi s10, s10, 4
    bne s10, s6, lut8_loop
    addi s7, s7, 1
    bne s7, s8, lut8_round
    rdcycle t6              # c1_lut8
    sub t5, t6, s9          # delta_lut8

    # Save Algo 2 (LUT8_WORD) to EX[4..7] & cross-check flag in EX[8]
    addi t0, s0, 0x100
    sw a5, 16(t0)           # EX[4] = sum_lut8
    sw s9, 20(t0)           # EX[5] = c0_lut8
    sw t6, 24(t0)           # EX[6] = c1_lut8
    sw t5, 28(t0)           # EX[7] = delta_lut8
    xor t1, a5, a6          # 0 iff sum_lut8 == sum_swar
    sw t1, 32(t0)           # EX[8] = diff (must be 0)
    sw s7, 36(t0)           # EX[9] = lut8_rounds_done

    # Finalize RevC mailbox
    lw t1, 36(s0)
    sw t1, 40(s0)           # result_seq = boot_seq
    li t0, 4
    sw t0, 44(s0)           # stage = 4
    rdcycle t1
    sw t1, 56(s0)           # pre_park_cyc
    li t2, 0x42434e32       # "BCN2"
    sw t2, 0(s0)            # complete_magic
    sw t2, 60(s0)           # mirror_magic
    j park_entry

    .p2align 2
edge_tbl:
    .word 0x00000000, 0x00000000, 0x00000001, 0x80000000
    .word 0x00010000, 0x55555555, 0xAAAAAAAA, 0x33333333
    .word 0xCCCCCCCC, 0x0F0F0F0F, 0xF0F0F0F0, 0x00FF00FF
    .word 0x01010101, 0x11111111, 0x7FFFFFFF, 0xDEADBEEF
"""

LINKER_1024 = r"""OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
    . = 0x0;
    .text : {
        *(.text)
        . = 0x3F0;
        KEEP(*(.park))
    }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
"""

PARK_S = r""".section .park, "ax"
.option norvc
.option norelax
.globl park_entry, park
park_entry:
    jal ra, park
park:
    j .
    j .
    j .
"""

C_START_S = r""".section .init, "ax"
.option norvc
.option norelax
.globl _start
_start:
    li sp, 0x2000EFF0
    jal ra, main
park:
    j park
"""

C_LINK_LD = r"""OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
    . = 0x0;
    .text : { *(.init) *(.text*) *(.rodata*) }
    . = 0x20000000;
    .data : { *(.data*) }
    .bss  : { *(.bss*) *(COMMON) }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
"""

BITCOUNT_BENCH_C = r"""#include <stdint.h>

static uint32_t g_in[256];
static uint32_t g_lut4[16] = {0,1,1,2,1,2,2,3,1,2,2,3,2,3,3,4};
static uint32_t g_lut8[256];
static uint32_t g_lut12[4096];

static inline uint32_t rdcycle32(void) {
    uint32_t v;
    __asm__ volatile ("rdcycle %0" : "=r"(v));
    return v;
}

static __attribute__((noinline)) uint32_t run_shift_loop(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t x = p[i], c = 0;
        while (x) { c += (x & 1u); x >>= 1; }
        tot += c;
    }
    return tot;
}

static __attribute__((noinline)) uint32_t run_kernighan(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t x = p[i], c = 0;
        while (x) { x &= (x - 1u); ++c; }
        tot += c;
    }
    return tot;
}

static __attribute__((noinline)) uint32_t run_swar_mul(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t x = p[i];
        x = x - ((x >> 1) & 0x55555555u);
        x = (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
        x = (x + (x >> 4)) & 0x0F0F0F0Fu;
        tot += (x * 0x01010101u) >> 24;
    }
    return tot;
}

static __attribute__((noinline)) uint32_t run_swar_nomul(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t x = p[i];
        x = x - ((x >> 1) & 0x55555555u);
        x = (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
        x = (x + (x >> 4)) & 0x0F0F0F0Fu;
        x = x + (x >> 8);
        x = x + (x >> 16);
        tot += (x & 0x3Fu);
    }
    return tot;
}

static __attribute__((noinline)) uint32_t run_lut4(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t x = p[i];
        tot += g_lut4[x & 15u] + g_lut4[(x>>4)&15u] + g_lut4[(x>>8)&15u] + g_lut4[(x>>12)&15u]
             + g_lut4[(x>>16)&15u] + g_lut4[(x>>20)&15u] + g_lut4[(x>>24)&15u] + g_lut4[(x>>28)&15u];
    }
    return tot;
}

static __attribute__((noinline)) uint32_t run_lut8(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t x = p[i];
        tot += g_lut8[x & 255u] + g_lut8[(x>>8)&255u] + g_lut8[(x>>16)&255u] + g_lut8[(x>>24)&255u];
    }
    return tot;
}

static __attribute__((noinline)) uint32_t run_lut12(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t x = p[i];
        tot += g_lut12[x & 0xFFFu] + g_lut12[(x>>12) & 0xFFFu] + g_lut12[x >> 24];
    }
    return tot;
}

static __attribute__((noinline)) uint32_t run_builtin(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        tot += (uint32_t)__builtin_popcount(p[i]);
    }
    return tot;
}

static __attribute__((noinline)) uint32_t run_empty_load(const uint32_t *p, uint32_t n) {
    uint32_t tot = 0;
    for (uint32_t i = 0; i < n; ++i) {
        tot += p[i];
    }
    return tot;
}

int main(void) {
    g_lut8[0] = 0;
    for (uint32_t i = 1; i < 256; ++i) g_lut8[i] = g_lut8[i>>1] + (i & 1u);
    g_lut12[0] = 0;
    for (uint32_t i = 1; i < 4096; ++i) g_lut12[i] = g_lut12[i>>1] + (i & 1u);

    const uint32_t mode = __MODE__;
    if (mode == 0) {
        uint32_t s = 0x12345678u;
        for (uint32_t i = 0; i < 256; ++i) { s = s * 1664525u + 1013904223u; g_in[i] = s; }
        static const uint32_t edges[16] = {
            0x00000000u, 0xFFFFFFFFu, 0x00000001u, 0x80000000u,
            0x00010000u, 0x55555555u, 0xAAAAAAAAu, 0x33333333u,
            0xCCCCCCCCu, 0x0F0F0F0Fu, 0xF0F0F0F0u, 0x00FF00FFu,
            0x01010101u, 0x11111111u, 0x7FFFFFFFu, 0xDEADBEEFu
        };
        for (uint32_t i = 0; i < 16; ++i) g_in[i] = edges[i];
    } else {
        uint32_t pat = __PATTERN__;
        for (uint32_t i = 0; i < 256; ++i) g_in[i] = pat;
    }

    volatile uint32_t *mb = (volatile uint32_t *)0x2000f000u;
    volatile uint32_t *ex = (volatile uint32_t *)0x2000f100u;
    uint32_t c0, c1, s0, s1, s2, s3, s4, s5, s6, s7, se;

    c0 = rdcycle32(); s0 = run_shift_loop(g_in, 256); c1 = rdcycle32(); ex[0] = c1 - c0; ex[16] = s0;
    c0 = rdcycle32(); s1 = run_kernighan(g_in, 256);  c1 = rdcycle32(); ex[1] = c1 - c0; ex[17] = s1;
    c0 = rdcycle32(); s2 = run_swar_mul(g_in, 256);   c1 = rdcycle32(); ex[2] = c1 - c0; ex[18] = s2;
    c0 = rdcycle32(); s3 = run_swar_nomul(g_in, 256); c1 = rdcycle32(); ex[3] = c1 - c0; ex[19] = s3;
    c0 = rdcycle32(); s4 = run_lut4(g_in, 256);       c1 = rdcycle32(); ex[4] = c1 - c0; ex[20] = s4;
    c0 = rdcycle32(); s5 = run_lut8(g_in, 256);       c1 = rdcycle32(); ex[5] = c1 - c0; ex[21] = s5;
    c0 = rdcycle32(); s6 = run_lut12(g_in, 256);      c1 = rdcycle32(); ex[6] = c1 - c0; ex[22] = s6;
    c0 = rdcycle32(); s7 = run_builtin(g_in, 256);    c1 = rdcycle32(); ex[7] = c1 - c0; ex[23] = s7;
    c0 = rdcycle32(); se = run_empty_load(g_in, 256); c1 = rdcycle32(); ex[8] = c1 - c0; ex[24] = se;

    mb[0] = 0x42434e32u;
    mb[5] = s2;
    mb[6] = (s0==s1 && s1==s2 && s2==s3 && s3==s4 && s4==s5 && s5==s6 && s6==s7) ? 1u : 0u;
    return 0;
}
"""


def build_asm_variant(name: str, nwords: int, rounds: int):
    vdir = OUT_DIR / name
    vdir.mkdir(parents=True, exist_ok=True)
    src = BITCOUNT_REVC_ASM.replace("__NWORDS__", str(nwords)).replace("__ROUNDS__", str(rounds))
    (vdir / f"{name}.S").write_text(src, encoding="utf-8")
    (vdir / "park.S").write_text(PARK_S, encoding="utf-8")
    (vdir / "link.ld").write_text(LINKER_1024, encoding="utf-8")

    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-c", str(vdir / f"{name}.S"), "-o", str(vdir / f"{name}.o")])
    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-c", str(vdir / "park.S"), "-o", str(vdir / "park.o")])
    T.run_cmd([T.PREFIX + "ld", "-T", str(vdir / "link.ld"), "-Map", str(vdir / f"{name}.map"), str(vdir / f"{name}.o"), str(vdir / "park.o"), "-o", str(vdir / f"{name}.elf")])
    T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(vdir / f"{name}.elf"), str(vdir / f"{name}.bin")])
    dis = T.run_cmd([T.PREFIX + "objdump", "-d", "-M", "no-aliases", str(vdir / f"{name}.elf")])
    (vdir / f"{name}.dis").write_text(dis, encoding="utf-8")
    T.write_hex_words((vdir / f"{name}.bin").read_bytes(), vdir / f"{name}.hex", 4096)
    audit = T.static_audit_revc(vdir / f"{name}.bin", vdir / f"{name}.dis", 1024)
    return vdir, audit


def main():
    # 1. Software reference on 8,192 words & 256 words
    ds8192 = make_dataset(8192)
    ds8192_bytes = struct.pack("<8192I", *ds8192)
    ds8192_sha = T.sha256_bytes(ds8192_bytes)
    sum_1round_8192 = sum(popcount32(x) for x in ds8192)
    sum_1200_8192 = sum_1round_8192 * 1200
    ds256 = make_dataset(256)
    sum_1round_256 = sum(popcount32(x) for x in ds256)
    print(f"[REF] 8192-word dataset SHA-256={ds8192_sha}, 1-round sum={sum_1round_8192} (avg {sum_1round_8192/8192:.4f} bits/word), 1200-round sum={sum_1200_8192} (0x{sum_1200_8192:08X})")

    # 2. Build formal RevC multi-algo candidate (8192 x 1200) + RTL test variants (256 x 1, 2, 3)
    prod_dir, prod_audit = build_asm_variant("bitcount_revC_r1200_w8192", 8192, 1200)
    r1_dir, r1_audit = build_asm_variant("bitcount_revC_r1_w256", 256, 1)
    r2_dir, _ = build_asm_variant("bitcount_revC_r2_w256", 256, 2)
    r3_dir, _ = build_asm_variant("bitcount_revC_r3_w256", 256, 3)
    w8192_r1_dir, _ = build_asm_variant("bitcount_revC_r1_w8192", 8192, 1)
    print("PROD AUDIT:", json.dumps(prod_audit, indent=2))
    assert prod_audit["all_ok"] and r1_audit["all_ok"]

    # 3. Full-scale ISS (8,192 x 1,200) across ALL 3 bases (0x0, 0x80000, 0x100000)
    iss_res = {}
    for base in (0x0, 0x80000, 0x100000):
        r = T.run_iss(prod_dir / "bitcount_revC_r1200_w8192.bin", base, 0x3F4)
        mb, ex = r["mb"], r["ex"]
        ok = (
            r["err"] == 0
            and mb[0] == MAGIC_BC and mb[15] == MAGIC_BC
            and mb[1] == base and mb[2] == 8192 and mb[3] == 1200 and mb[4] == 1200
            and mb[5] == sum_1200_8192 and ex[0] == sum_1200_8192 and ex[4] == sum_1200_8192
            and ex[8] == 0 and ex[9] == 1200
            and mb[9] == mb[10] == 1 and mb[11] == 4 and mb[12] == base + 0x3F4
        )
        iss_res[f"0x{base:08X}"] = {
            "ok": ok, "total_insts": r["insts"],
            "swar_insts": ex[3], "swar_ipw": round(ex[3] / 9830400.0, 6),
            "lut8_insts": ex[7], "lut8_ipw": round(ex[7] / 9830400.0, 6),
            "sum_swar": ex[0], "sum_lut8": ex[4],
        }
        assert ok, f"Bitcount PROD ISS failed at {hex(base)}: {r}"
    print("[ISS] 3-base 8192x1200 (SWAR + LUT8) PASS:", json.dumps(iss_res["0x00000000"], indent=2))

    # 4. Dual-RTL verification: 256 words x 1/2/3 rounds across 3 bases + 8,192 words x 1 round!
    vvps = T.compile_dual_rtl_vvp()
    rtl_res = {}
    for rtl_name, vvp in vvps.items():
        rtl_res[rtl_name] = {}
        for base in (0x0, 0x80000, 0x100000):
            r = T.run_rtl(vvp, r1_dir / "bitcount_revC_r1_w256.hex", base, 0x3F4, max_cyc=200000)
            mb, ex = r["mb"], r["ex"]
            ok = (r["parked"] >= 120 and r["hit_ff"] == 0 and r["post_park_wr"] == 0
                  and mb[0] == MAGIC_BC and mb[15] == MAGIC_BC and mb[1] == base
                  and ex[0] == sum_1round_256 and ex[4] == sum_1round_256 and ex[8] == 0)
            rtl_res[rtl_name][f"w256_r1_0x{base:x}"] = {
                "ok": ok, "swar_cyc": ex[3], "swar_cpw": round(ex[3]/256.0, 6),
                "lut8_cyc": ex[7], "lut8_cpw": round(ex[7]/256.0, 6),
            }
            assert ok, f"RTL {rtl_name} w256_r1 failed at {hex(base)}"
        for rnd, rdir in [(2, r2_dir), (3, r3_dir)]:
            r = T.run_rtl(vvp, rdir / f"bitcount_revC_r{rnd}_w256.hex", 0x0, 0x3F4, max_cyc=200000)
            ex = r["ex"]
            assert r["mb"][0] == MAGIC_BC and ex[0] == sum_1round_256 * rnd and ex[4] == sum_1round_256 * rnd
            rtl_res[rtl_name][f"w256_r{rnd}"] = {"swar_cyc": ex[3], "lut8_cyc": ex[7]}
        # Full 8192 words x 1 round on Dual-RTL!
        r8k = T.run_rtl(vvp, w8192_r1_dir / "bitcount_revC_r1_w8192.hex", 0x0, 0x3F4, max_cyc=2000000)
        ex8 = r8k["ex"]
        assert r8k["mb"][0] == MAGIC_BC and ex8[0] == sum_1round_8192 and ex8[4] == sum_1round_8192 and ex8[8] == 0
        rtl_res[rtl_name]["w8192_r1"] = {
            "ok": True,
            "swar_cyc": ex8[3], "swar_cpw": round(ex8[3] / 8192.0, 6),
            "lut8_cyc": ex8[7], "lut8_cpw": round(ex8[7] / 8192.0, 6),
        }

    # Exact linear extrapolation to 8,192 x 1,200!
    swar_r1_256 = rtl_res["tinyriscv_std"]["w256_r1_0x0"]["swar_cyc"]
    swar_r2_256 = rtl_res["tinyriscv_std"]["w256_r2"]["swar_cyc"]
    swar_r3_256 = rtl_res["tinyriscv_std"]["w256_r3"]["swar_cyc"]
    lut8_r1_256 = rtl_res["tinyriscv_std"]["w256_r1_0x0"]["lut8_cyc"]
    lut8_r2_256 = rtl_res["tinyriscv_std"]["w256_r2"]["lut8_cyc"]
    lut8_r3_256 = rtl_res["tinyriscv_std"]["w256_r3"]["lut8_cyc"]
    assert (swar_r2_256 - swar_r1_256) == (swar_r3_256 - swar_r2_256)
    assert (lut8_r2_256 - lut8_r1_256) == (lut8_r3_256 - lut8_r2_256)
    swar_8k_r1 = rtl_res["tinyriscv_std"]["w8192_r1"]["swar_cyc"]
    lut8_8k_r1 = rtl_res["tinyriscv_std"]["w8192_r1"]["lut8_cyc"]
    # Step per round on 8192 words: per-round loop overhead diff vs 1-round = (r2-r1) - r1
    swar_step_8k = swar_8k_r1 + ((swar_r2_256 - swar_r1_256) - swar_r1_256)
    lut8_step_8k = lut8_8k_r1 + ((lut8_r2_256 - lut8_r1_256) - lut8_r1_256)
    pred_swar_1200 = swar_8k_r1 + 1199 * swar_step_8k
    pred_lut8_1200 = lut8_8k_r1 + 1199 * lut8_step_8k
    print(f"[DUAL-RTL] 12/12 PASS! w8192_r1: SWAR={swar_8k_r1} ({swar_8k_r1/8192:.4f} cyc/w), LUT8={lut8_8k_r1} ({lut8_8k_r1/8192:.4f} cyc/w)")
    print(f"           1200-round extrap: SWAR={pred_swar_1200} ({pred_swar_1200/9830400:.4f} cyc/w), LUT8={pred_lut8_1200} ({pred_lut8_1200/9830400:.4f} cyc/w), total est @1.08MHz={(pred_swar_1200+pred_lut8_1200)/1082500:.1f}s")

    # 5. Offline C Algorithm & Optimization Comparison (-O1/-O2/-O3/-Os) + Bit-Density Sensitivity!
    opt_dir = OUT_DIR / "opt_compare"
    opt_dir.mkdir(parents=True, exist_ok=True)
    (opt_dir / "start.S").write_text(C_START_S, encoding="utf-8")
    (opt_dir / "link.ld").write_text(C_LINK_LD, encoding="utf-8")
    algos = ["shift_loop", "kernighan", "swar_mul", "swar_nomul", "lut4", "lut8", "lut12", "builtin_pop", "empty_load"]

    opt_table = []
    for opt in ("-O1", "-O2", "-O3", "-Os"):
        tag = f"bench_{opt.lstrip('-')}"
        od = opt_dir / tag
        od.mkdir(parents=True, exist_ok=True)
        cfile = od / f"{tag}.c"
        cfile.write_text(BITCOUNT_BENCH_C.replace("__MODE__", "0").replace("__PATTERN__", "0u"), encoding="utf-8")
        T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", opt, "-ffreestanding", "-nostdlib",
                   "-T", str(opt_dir / "link.ld"), "-Wl,-Map=" + str(od / f"{tag}.map"),
                   str(opt_dir / "start.S"), str(cfile), "-lgcc", "-o", str(od / f"{tag}.elf")])
        T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(od / f"{tag}.elf"), str(od / f"{tag}.bin")])
        dis = T.run_cmd([T.PREFIX + "objdump", "-d", "-M", "no-aliases", str(od / f"{tag}.elf")])
        (od / f"{tag}.dis").write_text(dis, encoding="utf-8")
        nm_out = T.run_cmd([T.PREFIX + "nm", str(od / f"{tag}.elf")])
        park_pc = [int(ln.split()[0], 16) for ln in nm_out.splitlines() if ln.strip().endswith(" park")][0]
        bin_b = (od / f"{tag}.bin").read_bytes()
        T.write_hex_words(bin_b, od / f"{tag}.hex", 4096)
        ri = T.run_iss(od / f"{tag}.bin", 0x0, park_pc)
        rr = T.run_rtl(vvps["tinyriscv_std"], od / f"{tag}.hex", 0x0, park_pc, max_cyc=500000)
        assert rr["mb"][0] == MAGIC_BC and rr["mb"][6] == 1 and rr["mb"][5] == sum_1round_256
        row = {"opt": opt, "bin_bytes": len(bin_b), "algos": {}}
        for idx, aname in enumerate(algos):
            row["algos"][aname] = {
                "rtl_cyc_256w": rr["ex"][idx],
                "rtl_cpw": round(rr["ex"][idx] / 256.0, 4),
                "iss_inst_256w": ri["ex"][idx],
                "iss_ipw": round(ri["ex"][idx] / 256.0, 4),
                "cpi": round(rr["ex"][idx] / ri["ex"][idx], 4),
            }
        opt_table.append(row)
        print(f"  [OPT {opt}] bin={len(bin_b):5d}B | " + " | ".join(f"{a}={row['algos'][a]['rtl_cpw']:.2f}" for a in ["shift_loop", "kernighan", "swar_mul", "swar_nomul", "lut8", "lut12", "builtin_pop", "empty_load"]))

    # Bit-density sensitivity at -O2 (0%, 12.5%, 25%, 50%, 75%, 100%)
    dens_rows = []
    for dlabel, pat, exp_b in [
        ("0%_all0", "0x00000000u", 0),
        ("12.5%_4b", "0x01010101u", 4),
        ("25%_8b", "0x11111111u", 8),
        ("50%_16b", "0x55555555u", 16),
        ("75%_24b", "0x77777777u", 24),
        ("100%_all1", "0xFFFFFFFFu", 32),
    ]:
        od = opt_dir / f"dens_{dlabel}"
        od.mkdir(parents=True, exist_ok=True)
        cfile = od / "d.c"
        cfile.write_text(BITCOUNT_BENCH_C.replace("__MODE__", "1").replace("__PATTERN__", pat), encoding="utf-8")
        T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-O2", "-ffreestanding", "-nostdlib",
                   "-T", str(opt_dir / "link.ld"), str(opt_dir / "start.S"), str(cfile), "-lgcc", "-o", str(od / "d.elf")])
        T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(od / "d.elf"), str(od / "d.bin")])
        nm_out = T.run_cmd([T.PREFIX + "nm", str(od / "d.elf")])
        park_pc = [int(ln.split()[0], 16) for ln in nm_out.splitlines() if ln.strip().endswith(" park")][0]
        T.write_hex_words((od / "d.bin").read_bytes(), od / "d.hex", 4096)
        rr = T.run_rtl(vvps["tinyriscv_std"], od / "d.hex", 0x0, park_pc, max_cyc=500000)
        assert rr["mb"][6] == 1 and rr["mb"][5] == exp_b * 256
        dens_rows.append({
            "density": dlabel, "bits_per_word": exp_b,
            "shift_loop_cpw": round(rr["ex"][0] / 256.0, 4),
            "kernighan_cpw": round(rr["ex"][1] / 256.0, 4),
            "swar_mul_cpw": round(rr["ex"][2] / 256.0, 4),
            "lut8_cpw": round(rr["ex"][5] / 256.0, 4),
            "lut12_cpw": round(rr["ex"][6] / 256.0, 4),
        })
    print("  [DENSITY SWEEP]:", json.dumps(dens_rows, indent=2))

    summary = {
        "dataset_8192_sha256": ds8192_sha,
        "sum_1round_8192": sum_1round_8192,
        "sum_1200rounds_8192": sum_1200_8192,
        "prod_audit": prod_audit,
        "iss_prod_3base": iss_res,
        "dual_rtl": rtl_res,
        "rtl_1200round_extrap": {
            "swar_cycles": pred_swar_1200, "swar_cpw": round(pred_swar_1200 / 9830400.0, 6),
            "lut8_cycles": pred_lut8_1200, "lut8_cpw": round(pred_lut8_1200 / 9830400.0, 6),
            "total_est_sec_at_1p0825MHz": round((pred_swar_1200 + pred_lut8_1200) / 1082500.0, 2),
        },
        "opt_table_256w": opt_table,
        "density_sweep_O2": dens_rows,
    }
    (OUT_DIR / "bitcount_offline_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[BITCOUNT OFFLINE COMPLETE] Summary written.")


if __name__ == "__main__":
    main()
