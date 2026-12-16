"""Build & verify optimized standard FIPS-180-4 SHA-1 RevC physical candidate (exact 1,536 B, Pages 0-2):
Pre-expanded W[80] in SRAM (0x20001000) + 4-phase 5-round unrolled compression (eliminates register shuffles & phase branches).
Zero shortcuts, exact 80-round FIPS-180-4 SHA-1, verified against Python hashlib.sha1 across 3 bases (ISS full 32KiB x 70 + Dual-RTL).
"""

import hashlib
import json
import pathlib
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common_rv32im_tools as T

OUT_DIR = T.WORK / "sha1"
MAGIC_SHA1 = 0x53484132  # "SHA2"


def make_sha1_msg_words(nbytes: int):
    words = []
    t1 = 0x12345678
    for _ in range(nbytes // 4):
        t1 = (t1 + 0x01020304) & 0xFFFFFFFF
        words.append((t1 ^ 0x55AA33CC) & 0xFFFFFFFF)
    return words, b"".join(struct.pack(">I", w) for w in words)


SHA1_UNROLL5_ASM = r""".section .text, "ax"
.option norvc
.option norelax
.globl _start, park_entry, park

# 5-round unrolled standard FIPS-180-4 SHA-1 macros (zero register moves a..e!)
# v, w_, x, y, z are rotated across a0..a4; t0=W ptr, t1=K_phase, t2..t5=scratch
.macro RND_P0 v, w_, x, y, z, woff
    lw t2, \woff(t0)
    xor t3, \x, \y
    and t3, t3, \w_
    xor t3, t3, \y
    slli t4, \v, 5
    srli t5, \v, 27
    or t4, t4, t5
    add \z, \z, t3
    add \z, \z, t2
    add \z, \z, t1
    add \z, \z, t4
    slli t4, \w_, 30
    srli t5, \w_, 2
    or \w_, t4, t5
.endm

.macro RND_PX v, w_, x, y, z, woff
    lw t2, \woff(t0)
    xor t3, \w_, \x
    xor t3, t3, \y
    slli t4, \v, 5
    srli t5, \v, 27
    or t4, t4, t5
    add \z, \z, t3
    add \z, \z, t2
    add \z, \z, t1
    add \z, \z, t4
    slli t4, \w_, 30
    srli t5, \w_, 2
    or \w_, t4, t5
.endm

.macro RND_P2 v, w_, x, y, z, woff
    lw t2, \woff(t0)
    or t3, \w_, \x
    and t3, t3, \y
    and t4, \w_, \x
    or t3, t3, t4
    slli t4, \v, 5
    srli t5, \v, 27
    or t4, t4, t5
    add \z, \z, t3
    add \z, \z, t2
    add \z, \z, t1
    add \z, \z, t4
    slli t4, \w_, 30
    srli t5, \w_, 2
    or \w_, t4, t5
.endm

_start:
    auipc s1, 0
    li s0, 0x2000f000
    sw zero, 0(s0)
    sw zero, 60(s0)
    sw ra, 52(s0)
    lw t0, 36(s0)
    addi t0, t0, 1
    sw t0, 36(s0)
    sw s1, 4(s0)
    li t1, 1
    sw t1, 44(s0)
    addi t1, s1, 0x5f4
    sw t1, 48(s0)
    sw zero, 16(s0)

    li s5, 0x20004000       # message buffer (32 KiB + 64 B pad)
    li s6, __NBYTES__
    sw s6, 8(s0)
    li s8, __ROUNDS__
    sw s8, 12(s0)

    # 1. Generate deterministic message + 64 B FIPS-180-4 padding block
    mv t0, s5
    add t6, s5, s6
    li t1, 0x12345678
    li t2, 0x01020304
    li t3, 0x55aa33cc
fill_msg:
    add t1, t1, t2
    xor t4, t1, t3
    sw t4, 0(t0)
    addi t0, t0, 4
    bne t0, t6, fill_msg

    li t1, 0x80000000
    sw t1, 0(t6)
    addi t0, t6, 4
    addi t2, t6, 60
zero_pad:
    sw zero, 0(t0)
    addi t0, t0, 4
    bne t0, t2, zero_pad
    slli t1, s6, 3
    sw t1, 60(t6)
    addi s6, t6, 64         # end pointer (incl. padding block)

    li s2, 0x20001000       # W[0..79] (320 B: 0x20001000..0x2000113F)
    addi s3, s2, 0x140      # H[0..4]  (20 B:  0x20001140..0x20001153)
    li s11, %lo(sha1_consts)
    add s11, s1, s11

    li t0, 2
    sw t0, 44(s0)
    li s7, 0
    li t0, 3
    sw t0, 44(s0)

    rdcycle s9              # cyc_start

round_loop:
    # Reset H0..H4 from sha1_consts[0..4]
    lw t1, 0(s11)
    lw t2, 4(s11)
    lw t3, 8(s11)
    lw t4, 12(s11)
    lw t5, 16(s11)
    sw t1, 0(s3)
    sw t2, 4(s3)
    sw t3, 8(s3)
    sw t4, 12(s3)
    sw t5, 16(s3)

    mv s10, s5              # block pointer

block_loop:
    # Copy 16 words from block -> W[0..15]
    mv t0, s10
    mv t1, s2
    addi t2, s2, 64
copy_w:
    lw t3, 0(t0)
    sw t3, 0(t1)
    addi t0, t0, 4
    addi t1, t1, 4
    bne t1, t2, copy_w

    # Expand W[16..79] in SRAM: W[i] = rol1(W[i-3] ^ W[i-8] ^ W[i-14] ^ W[i-16])
    addi t0, s2, 64
    addi t6, s2, 320
exp_w:
    lw t1, -12(t0)
    lw t2, -32(t0)
    lw t3, -56(t0)
    lw t4, -64(t0)
    xor t1, t1, t2
    xor t3, t3, t4
    xor t1, t1, t3
    slli t2, t1, 1
    srli t3, t1, 31
    or t1, t2, t3
    sw t1, 0(t0)
    addi t0, t0, 4
    bne t0, t6, exp_w

    # Load H0..H4 into a0..a4
    lw a0, 0(s3)
    lw a1, 4(s3)
    lw a2, 8(s3)
    lw a3, 12(s3)
    lw a4, 16(s3)

    # Phase 0: rounds 0..19 (4 iters x 5 rounds)
    mv t0, s2
    lw t1, 20(s11)
    addi t6, s2, 80
p0_loop:
    RND_P0 a0, a1, a2, a3, a4, 0
    RND_P0 a4, a0, a1, a2, a3, 4
    RND_P0 a3, a4, a0, a1, a2, 8
    RND_P0 a2, a3, a4, a0, a1, 12
    RND_P0 a1, a2, a3, a4, a0, 16
    addi t0, t0, 20
    bne t0, t6, p0_loop

    # Phase 1: rounds 20..39 (shared 5-unrolled XOR phase subroutine)
    lw t1, 24(s11)
    addi t6, s2, 160
    jal ra, p_xor_loop

    # Phase 2: rounds 40..59 (4 iters x 5 rounds)
    lw t1, 28(s11)
    addi t6, s2, 240
p2_loop:
    RND_P2 a0, a1, a2, a3, a4, 0
    RND_P2 a4, a0, a1, a2, a3, 4
    RND_P2 a3, a4, a0, a1, a2, 8
    RND_P2 a2, a3, a4, a0, a1, 12
    RND_P2 a1, a2, a3, a4, a0, 16
    addi t0, t0, 20
    bne t0, t6, p2_loop

    # Phase 3: rounds 60..79 (shared 5-unrolled XOR phase subroutine)
    lw t1, 32(s11)
    addi t6, s2, 320
    jal ra, p_xor_loop

    # Update H0..H4
    lw t1, 0(s3)
    lw t2, 4(s3)
    lw t3, 8(s3)
    lw t4, 12(s3)
    lw t5, 16(s3)
    add t1, t1, a0
    add t2, t2, a1
    add t3, t3, a2
    add t4, t4, a3
    add t5, t5, a4
    sw t1, 0(s3)
    sw t2, 4(s3)
    sw t3, 8(s3)
    sw t4, 12(s3)
    sw t5, 16(s3)

    addi s10, s10, 64
    bne s10, s6, block_loop

    addi s7, s7, 1
    sw s7, 16(s0)
    bne s7, s8, round_loop

    rdcycle t6
    sub t5, t6, s9

    lw a0, 0(s3)
    lw a1, 4(s3)
    lw a2, 8(s3)
    lw a3, 12(s3)
    lw a4, 16(s3)
    sw a0, 20(s0)
    sw s9, 24(s0)
    sw t6, 28(s0)
    sw t5, 32(s0)
    lw t1, 36(s0)
    sw t1, 40(s0)
    sw a0, 64(s0)
    sw a1, 68(s0)
    sw a2, 72(s0)
    sw a3, 76(s0)
    addi t2, s0, 0x100
    sw a0, 0(t2)
    sw a1, 4(t2)
    sw a2, 8(t2)
    sw a3, 12(t2)
    sw a4, 16(t2)

    li t0, 4
    sw t0, 44(s0)
    rdcycle t1
    sw t1, 56(s0)
    li t2, 0x53484132       # "SHA2"
    sw t2, 0(s0)
    sw t2, 60(s0)
    j park_entry

p_xor_loop:
    RND_PX a0, a1, a2, a3, a4, 0
    RND_PX a4, a0, a1, a2, a3, 4
    RND_PX a3, a4, a0, a1, a2, 8
    RND_PX a2, a3, a4, a0, a1, 12
    RND_PX a1, a2, a3, a4, a0, 16
    addi t0, t0, 20
    bne t0, t6, p_xor_loop
    ret

    .p2align 2
sha1_consts:
    .word 0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0
    .word 0x5A827999, 0x6ED9EBA1, 0x8F1BBCDC, 0xCA62C1D6
"""

LINKER_1536 = r"""OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
    . = 0x0;
    .text : {
        *(.text)
        . = 0x5F0;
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


def build_variant(name: str, nbytes: int, rounds: int):
    vdir = OUT_DIR / name
    vdir.mkdir(parents=True, exist_ok=True)
    src = SHA1_UNROLL5_ASM.replace("__NBYTES__", str(nbytes)).replace("__ROUNDS__", str(rounds))
    (vdir / f"{name}.S").write_text(src, encoding="utf-8")
    (vdir / "park.S").write_text(PARK_S, encoding="utf-8")
    (vdir / "link.ld").write_text(LINKER_1536, encoding="utf-8")

    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-c", str(vdir / f"{name}.S"), "-o", str(vdir / f"{name}.o")])
    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-c", str(vdir / "park.S"), "-o", str(vdir / "park.o")])
    T.run_cmd([T.PREFIX + "ld", "-T", str(vdir / "link.ld"), "-Map", str(vdir / f"{name}.map"), str(vdir / f"{name}.o"), str(vdir / "park.o"), "-o", str(vdir / f"{name}.elf")])
    T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(vdir / f"{name}.elf"), str(vdir / f"{name}.bin")])
    dis = T.run_cmd([T.PREFIX + "objdump", "-d", "-M", "no-aliases", str(vdir / f"{name}.elf")])
    (vdir / f"{name}.dis").write_text(dis, encoding="utf-8")
    T.write_hex_words((vdir / f"{name}.bin").read_bytes(), vdir / f"{name}.hex", 4096)
    audit = T.static_audit_revc(vdir / f"{name}.bin", vdir / f"{name}.dis", 1536)
    return vdir, audit


def main():
    _, msg256_b = make_sha1_msg_words(256)
    _, msg1k_b = make_sha1_msg_words(1024)
    _, msg32k_b = make_sha1_msg_words(32768)
    d256_w = list(struct.unpack(">5I", hashlib.sha1(msg256_b).digest()))
    d1k_w = list(struct.unpack(">5I", hashlib.sha1(msg1k_b).digest()))
    d32k_w = list(struct.unpack(">5I", hashlib.sha1(msg32k_b).digest()))

    prod_dir, prod_audit = build_variant("sha1_unroll5_revC_r70_s32768", 32768, 70)
    s256_r1, _ = build_variant("sha1_unroll5_revC_r1_s256", 256, 1)
    s256_r2, _ = build_variant("sha1_unroll5_revC_r2_s256", 256, 2)
    s256_r3, _ = build_variant("sha1_unroll5_revC_r3_s256", 256, 3)
    s1k_r1, _ = build_variant("sha1_unroll5_revC_r1_s1024", 1024, 1)
    s32k_r1, _ = build_variant("sha1_unroll5_revC_r1_s32768", 32768, 1)
    print("UNROLL5 PROD AUDIT:", json.dumps(prod_audit, indent=2))
    assert prod_audit["all_ok"]

    # 3-base Full-scale ISS (32 KiB x 70)
    iss_res = {}
    for base in (0x0, 0x80000, 0x100000):
        r = T.run_iss(prod_dir / "sha1_unroll5_revC_r70_s32768.bin", base, 0x5F4)
        mb, ex = r["mb"], r["ex"]
        got = [ex[i] for i in range(5)]
        ok = (r["err"] == 0 and got == d32k_w and mb[0] == MAGIC_SHA1 and mb[15] == MAGIC_SHA1
              and mb[1] == base and mb[2] == 32768 and mb[3] == 70 and mb[4] == 70
              and mb[9] == mb[10] == 1 and mb[11] == 4 and mb[12] == base + 0x5F4)
        iss_res[f"0x{base:08X}"] = {"ok": ok, "timed_insts": mb[8], "ipb": round(mb[8]/2293760.0, 6), "digest_hex": "".join(f"{w:08x}" for w in got)}
        assert ok
    print("[ISS] UNROLL5 3-base 32KiB x 70 PASS:", json.dumps(iss_res["0x00000000"], indent=2))

    # Dual-RTL: 256 B (3 bases + r2/r3) + 1024 B (dual) + 32 KiB r1 (tinyriscv_std)
    vvps = T.compile_dual_rtl_vvp()
    rtl_res = {}
    for rtl_name, vvp in vvps.items():
        rtl_res[rtl_name] = {}
        for base in (0x0, 0x80000, 0x100000):
            r = T.run_rtl(vvp, s256_r1 / "sha1_unroll5_revC_r1_s256.hex", base, 0x5F4, max_cyc=200000)
            assert [r["ex"][i] for i in range(5)] == d256_w and r["mb"][0] == MAGIC_SHA1 and r["hit_ff"] == 0 and r["post_park_wr"] == 0
            rtl_res[rtl_name][f"s256_r1_0x{base:x}"] = {"ok": True, "cyc_delta": r["mb"][8], "cyc_per_blk": round(r["mb"][8]/5.0, 2)}
        for rnd, rd in [(2, s256_r2), (3, s256_r3)]:
            r = T.run_rtl(vvp, rd / f"sha1_unroll5_revC_r{rnd}_s256.hex", 0x0, 0x5F4, max_cyc=200000)
            assert [r["ex"][i] for i in range(5)] == d256_w and r["mb"][4] == rnd
            rtl_res[rtl_name][f"s256_r{rnd}"] = {"cyc_delta": r["mb"][8]}
        r1k = T.run_rtl(vvp, s1k_r1 / "sha1_unroll5_revC_r1_s1024.hex", 0x0, 0x5F4, max_cyc=300000)
        assert [r1k["ex"][i] for i in range(5)] == d1k_w and r1k["mb"][0] == MAGIC_SHA1
        rtl_res[rtl_name]["s1k_r1"] = {"ok": True, "cyc_delta": r1k["mb"][8], "cyc_per_blk": round(r1k["mb"][8]/17.0, 4)}
        if rtl_name == "tinyriscv_std":
            r32k = T.run_rtl(vvp, s32k_r1 / "sha1_unroll5_revC_r1_s32768.hex", 0x0, 0x5F4, max_cyc=3000000)
            assert [r32k["ex"][i] for i in range(5)] == d32k_w and r32k["mb"][0] == MAGIC_SHA1
            rtl_res[rtl_name]["s32k_r1"] = {"ok": True, "cyc_delta": r32k["mb"][8], "cpb": round(r32k["mb"][8]/32768.0, 6), "cyc_per_blk": round(r32k["mb"][8]/513.0, 4)}

    c1_256 = rtl_res["tinyriscv_std"]["s256_r1_0x0"]["cyc_delta"]
    c2_256 = rtl_res["tinyriscv_std"]["s256_r2"]["cyc_delta"]
    c3_256 = rtl_res["tinyriscv_std"]["s256_r3"]["cyc_delta"]
    assert (c2_256 - c1_256) == (c3_256 - c2_256)
    c_32k = rtl_res["tinyriscv_std"]["s32k_r1"]["cyc_delta"]
    step_32k = c_32k + ((c2_256 - c1_256) - c1_256)
    pred_70 = c_32k + 69 * step_32k
    out = {
        "prod_audit": prod_audit,
        "iss_prod_3base": iss_res,
        "dual_rtl": rtl_res,
        "rtl_70round_extrap_cycles": pred_70,
        "rtl_70round_extrap_cpb": round(pred_70 / 2293760.0, 6),
        "est_runtime_sec_at_1p0825MHz": round(pred_70 / 1082500.0, 2),
    }
    (OUT_DIR / "sha1_unroll5_offline_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[SHA-1 UNROLL5 DONE] 32KiB r1={c_32k} ({c_32k/32768:.4f} cyc/B), 70-round extrap={pred_70} ({pred_70/2293760:.6f} cyc/B), est @1.08MHz={pred_70/1082500:.1f}s")


if __name__ == "__main__":
    main()
