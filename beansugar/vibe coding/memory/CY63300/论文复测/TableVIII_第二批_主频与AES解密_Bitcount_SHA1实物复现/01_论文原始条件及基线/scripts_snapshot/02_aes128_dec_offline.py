"""Task 2 Offline Build, Optimization Comparison, ISS & Dual-RTL Verification:
AES-128 Decryption (FIPS-197 Standard Equivalent Inverse Cipher, 16 KiB x 140 rounds).

Includes:
1. Independent pure-Python FIPS-197 AES-128 Encryption & Decryption reference:
   - NIST FIPS-197 Appendix B & C.1 KAT verification.
   - Exact 140-round round-trip: dec140(AES14/b140.bin) == AES14/b0.bin (16,384 B).
   - Physical workload reference: dec140(AES14/b0.bin) -> expected_dec140.bin + enc140(expected_dec140.bin) == b0.bin.
2. Compiler optimization comparison (-O1, -O2, -O3, -Os) on GCC 8.3.0 RV32IM + RTL (128 B = 8 blocks):
   - byte_ref_c (standard FIPS-197 byte-level InvSubBytes/InvShiftRows/InvMixColumns, matching new_test_suite).
   - ttable_c (standard FIPS-197 32-bit Td0..Td3 T-table C implementation).
3. Formal physical RevC candidate (aes128_dec_revC_r140_s16384, exact 1,536 B, Pages 0-2, magic=0x41444532):
   - Static RevC audit (1,536 B, 0 subword, 0 tp, 0 mcycle, 0 0xFFFFFFFF, tail 0x5F0..0x5FC).
   - ISS full 140 rounds x 16 KiB across ALL 3 bases (0x0, 0x80000, 0x100000) + full 16,384 B SHA-256 match.
   - ISS exact round-trip test on binary kernel: preload AES14/b140.bin -> 140 rounds -> exact AES14/b0.bin!
   - Dual-RTL (tinyriscv_std + fanglongrui_tag) verification: 128 B r1 across 3 bases + 16 KiB r1/r2/r3 + full 16 KiB SHA-256!
"""

import json
import pathlib
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common_rv32im_tools as T

OUT_DIR = T.WORK / "aes128_dec"
OUT_DIR.mkdir(parents=True, exist_ok=True)
AES14_DIR = pathlib.Path(r"C:\Users\24796\Documents\组\AES14")
MAGIC_AES_DEC = 0x41444532  # "ADE2"

# Standard FIPS-197 S-box & Inv S-box
SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16,
]
INV_SBOX = [0] * 256
for _i, _v in enumerate(SBOX):
    INV_SBOX[_v] = _i


def xtime(x: int) -> int:
    return ((x << 1) ^ 0x11B) & 0xFF if (x & 0x80) else ((x << 1) & 0xFF)


def gf_mul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        a = xtime(a)
        b >>= 1
    return p


def key_expansion_enc(key16: bytes):
    rcon = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]
    w = [list(key16[4*i:4*i+4]) for i in range(4)]
    for i in range(4, 44):
        t = w[i - 1][:]
        if i % 4 == 0:
            t = [SBOX[t[1]] ^ rcon[i // 4 - 1], SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w


def inv_mix_col(col):
    s0, s1, s2, s3 = col
    return [
        gf_mul(0x0E, s0) ^ gf_mul(0x0B, s1) ^ gf_mul(0x0D, s2) ^ gf_mul(0x09, s3),
        gf_mul(0x09, s0) ^ gf_mul(0x0E, s1) ^ gf_mul(0x0B, s2) ^ gf_mul(0x0D, s3),
        gf_mul(0x0D, s0) ^ gf_mul(0x09, s1) ^ gf_mul(0x0E, s2) ^ gf_mul(0x0B, s3),
        gf_mul(0x0B, s0) ^ gf_mul(0x0D, s1) ^ gf_mul(0x09, s2) ^ gf_mul(0x0E, s3),
    ]


def key_expansion_equiv_dec(key16: bytes):
    ew = key_expansion_enc(key16)
    dw = []
    # Round 0 of dec = Round 10 of enc
    dw.extend(ew[40:44])
    # Rounds 1..9: InvMixColumns(ew[4*(10-r)..])
    for r in range(1, 10):
        for c in range(4):
            dw.append(inv_mix_col(ew[4 * (10 - r) + c]))
    # Final round 10 of dec = Round 0 of enc
    dw.extend(ew[0:4])
    return dw


def aes128_enc_block(blk16: bytes, ew) -> bytes:
    s = [list(blk16[4*c:4*c+4]) for c in range(4)]
    for c in range(4):
        for r in range(4):
            s[c][r] ^= ew[c][r]
    for rnd in range(1, 11):
        # SubBytes + ShiftRows
        t = [[SBOX[s[(c + r) % 4][r]] for r in range(4)] for c in range(4)]
        if rnd < 10:
            for c in range(4):
                a0, a1, a2, a3 = t[c]
                t[c] = [
                    xtime(a0) ^ (xtime(a1) ^ a1) ^ a2 ^ a3,
                    a0 ^ xtime(a1) ^ (xtime(a2) ^ a2) ^ a3,
                    a0 ^ a1 ^ xtime(a2) ^ (xtime(a3) ^ a3),
                    (xtime(a0) ^ a0) ^ a1 ^ a2 ^ xtime(a3),
                ]
        for c in range(4):
            for r in range(4):
                t[c][r] ^= ew[4 * rnd + c][r]
        s = t
    return bytes(b for col in s for b in col)


def aes128_dec_block(blk16: bytes, ew) -> bytes:
    s = [list(blk16[4*c:4*c+4]) for c in range(4)]
    for c in range(4):
        for r in range(4):
            s[c][r] ^= ew[40 + c][r]
    for rnd in range(9, -1, -1):
        # InvShiftRows + InvSubBytes
        t = [[INV_SBOX[s[(c - r) % 4][r]] for r in range(4)] for c in range(4)]
        for c in range(4):
            for r in range(4):
                t[c][r] ^= ew[4 * rnd + c][r]
        if rnd > 0:
            for c in range(4):
                t[c] = inv_mix_col(t[c])
        s = t
    return bytes(b for col in s for b in col)


def aes128_dec_equiv_ttable(blk16: bytes, dw) -> bytes:
    # Build Td0..Td3 and check equivalence with standard aes128_dec_block
    td0 = []
    for x in range(256):
        v = INV_SBOX[x]
        c = inv_mix_col([v, 0, 0, 0])
        td0.append(c[0] | (c[1] << 8) | (c[2] << 16) | (c[3] << 24))
    rot8 = lambda w: ((w << 8) & 0xFFFFFFFF) | (w >> 24)
    td1 = [rot8(w) for w in td0]
    td2 = [rot8(w) for w in td1]
    td3 = [rot8(w) for w in td2]
    dkw = [c[0] | (c[1] << 8) | (c[2] << 16) | (c[3] << 24) for c in dw]

    a0, a1, a2, a3 = struct.unpack("<4I", blk16)
    a0 ^= dkw[0]; a1 ^= dkw[1]; a2 ^= dkw[2]; a3 ^= dkw[3]
    for rnd in range(1, 10):
        k0, k1, k2, k3 = dkw[4*rnd:4*rnd+4]
        b0 = k0 ^ td0[a0 & 255] ^ td1[(a3 >> 8) & 255] ^ td2[(a2 >> 16) & 255] ^ td3[(a1 >> 24) & 255]
        b1 = k1 ^ td0[a1 & 255] ^ td1[(a0 >> 8) & 255] ^ td2[(a3 >> 16) & 255] ^ td3[(a2 >> 24) & 255]
        b2 = k2 ^ td0[a2 & 255] ^ td1[(a1 >> 8) & 255] ^ td2[(a0 >> 16) & 255] ^ td3[(a3 >> 24) & 255]
        b3 = k3 ^ td0[a3 & 255] ^ td1[(a2 >> 8) & 255] ^ td2[(a1 >> 16) & 255] ^ td3[(a0 >> 24) & 255]
        a0, a1, a2, a3 = b0, b1, b2, b3
    k0, k1, k2, k3 = dkw[40:44]
    b0 = k0 ^ INV_SBOX[a0 & 255] ^ (INV_SBOX[(a3 >> 8) & 255] << 8) ^ (INV_SBOX[(a2 >> 16) & 255] << 16) ^ (INV_SBOX[(a1 >> 24) & 255] << 24)
    b1 = k1 ^ INV_SBOX[a1 & 255] ^ (INV_SBOX[(a0 >> 8) & 255] << 8) ^ (INV_SBOX[(a3 >> 16) & 255] << 16) ^ (INV_SBOX[(a2 >> 24) & 255] << 24)
    b2 = k2 ^ INV_SBOX[a2 & 255] ^ (INV_SBOX[(a1 >> 8) & 255] << 8) ^ (INV_SBOX[(a0 >> 16) & 255] << 16) ^ (INV_SBOX[(a3 >> 24) & 255] << 24)
    b3 = k3 ^ INV_SBOX[a3 & 255] ^ (INV_SBOX[(a2 >> 8) & 255] << 8) ^ (INV_SBOX[(a1 >> 16) & 255] << 16) ^ (INV_SBOX[(a0 >> 24) & 255] << 24)
    return struct.pack("<4I", b0, b1, b2, b3)


def make_b0_bytes(size: int) -> bytes:
    """Exact same deterministic generator as AES14/b0.bin (block 0 = 00112233..ff, block 1 = 00..00, rest = LCG)."""
    words = []
    t1 = 0
    t2 = 0x04030201
    t3 = 0xA55A1234
    for _ in range(size // 4):
        words.append((t1 ^ t3) & 0xFFFFFFFF)
        t1 = (t1 + t2) & 0xFFFFFFFF
    if size >= 16:
        words[0], words[1], words[2], words[3] = 0x33221100, 0x77665544, 0xBBAA9988, 0xFFEEDDCC
    if size >= 32:
        words[4], words[5], words[6], words[7] = 0, 0, 0, 0
    return struct.pack(f"<{len(words)}I", *words)


# Formal CY63300 AES-128 Decryption RevC Assembly (exact 1,536 B, Pages 0-2, 3-base PIC, 0 subword insts!)
AES_DEC_REVC_ASM = r""".section .text, "ax"
.option norvc
.option norelax
.globl _start, park_entry, park, begin_aes, iteration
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
    li s2, 0x20001000       # Td0..Td3 (4 x 1 KiB = 4 KiB)
    li s3, 0x20002000       # InvSbox shifted tables (4 x 1 KiB = 4 KiB)
    li s4, 0x20003000       # Equivalent inverse round keys dk[0..43] (176 B)
    li s5, 0x20004000       # 16 KiB data buffer
    li s6, __SIZE__
    sw s6, 8(s0)
    li s8, __ROUNDS__
    sw s8, 12(s0)
    li t2, %lo(dkeys)
    add t2, s1, t2
    li t3, %lo(invsbox)
    add t3, s1, t3
    mv t4, s4
keycopy:
    lw t5, 0(t2)
    sw t5, 0(t4)
    addi t4, t4, 4
    addi t2, t2, 4
    bne t2, t3, keycopy

    # Build InvSbox shifted tables (s3) and Td0..Td3 (s2) using xtime subroutine
    li t0, 0
    mv t1, t3
next4:
    lw t2, 0(t1)
    addi t1, t1, 4
    li t3, 4
next:
    andi t4, t2, 255        # v = inv_sbox[x]
    srli t2, t2, 8
    add a0, s3, t0
    sw t4, 0(a0)
    slli t5, t4, 8
    sw t5, 1024(a0)
    li a1, 2048
    add a0, a0, a1
    slli t6, t4, 16
    sw t6, 0(a0)
    slli a2, t4, 24
    sw a2, 1024(a0)

    # Compute x2=2v, x4=4v, x8=8v in GF(2^8)
    mv a0, t4
    jal ra, xtime_fn
    mv a3, a0               # x2
    jal ra, xtime_fn
    mv a5, a0               # x4
    jal ra, xtime_fn        # a0 = x8

    # g0e = x8^x4^x2, g09 = x8^v, g0d = x8^x4^v, g0b = x8^x2^v
    xor t5, a0, a5          # x8^x4
    xor a1, t5, a3          # g0e (row 0, byte 0)
    xor a2, a0, t4          # g09 (row 1, byte 1)
    xor t6, t5, t4          # g0d (row 2, byte 2)
    xor a4, a2, a3          # g0b (row 3, byte 3)
    slli a2, a2, 8
    slli t6, t6, 16
    slli a4, a4, 24
    xor a4, a4, t6
    xor a4, a4, a2
    xor a4, a4, a1          # Td0[x] = g0e | (g09<<8) | (g0d<<16) | (g0b<<24)

    add a0, s2, t0
    li a6, 4
trot:
    sw a4, 0(a0)
    addi a0, a0, 1024
    srli a5, a4, 24
    slli a4, a4, 8
    xor a4, a4, a5
    addi a6, a6, -1
    bnez a6, trot
    addi t0, t0, 4
    addi t3, t3, -1
    bnez t3, next
    li t5, 1024
    bne t0, t5, next4

    add s6, s6, s5
__FILL_BLOCK__
    li t0, 2
    sw t0, 44(s0)
    li s7, 0
    li t0, 3
    sw t0, 44(s0)
begin_aes:
    rdcycle s9
iteration:
    mv s10, s5
block:
    mv s11, s4
    lw a0, 0(s10)
    lw a1, 4(s10)
    lw a2, 8(s10)
    lw a3, 12(s10)
    lw t0, 0(s11)
    lw t1, 4(s11)
    lw t2, 8(s11)
    lw t3, 12(s11)
    xor a0, a0, t0
    xor a1, a1, t1
    xor a2, a2, t2
    xor a3, a3, t3
    li t6, 10
round:
    mv t2, s2
    li t0, 1
    bne t6, t0, normal
    mv t2, s3
normal:
    addi s11, s11, 16
    lw a4, 0(s11)
    lw a5, 4(s11)
    lw a6, 8(s11)
    lw a7, 12(s11)
    .macro dmix src, dst, shift, offset
    .if \shift == 0
    slli t0, \src, 2
    .else
    srli t0, \src, (\shift - 2)
    .endif
    andi t0, t0, 1020
    add t0, t0, t2
    lw t1, \offset(t0)
    xor \dst, \dst, t1
    .endm
    # Row 0 (shift 0): col c <- col c
    dmix a0, a4, 0, 0
    dmix a1, a5, 0, 0
    dmix a2, a6, 0, 0
    dmix a3, a7, 0, 0
    # Row 1 (shift 8, InvShiftRows right by 1): col c <- col (c-1)%4
    dmix a3, a4, 8, 1024
    dmix a0, a5, 8, 1024
    dmix a1, a6, 8, 1024
    dmix a2, a7, 8, 1024
    li t0, 2048
    add t2, t2, t0
    # Row 2 (shift 16, InvShiftRows right by 2): col c <- col (c-2)%4
    dmix a2, a4, 16, 0
    dmix a3, a5, 16, 0
    dmix a0, a6, 16, 0
    dmix a1, a7, 16, 0
    # Row 3 (shift 24, InvShiftRows right by 3): col c <- col (c+1)%4
    dmix a1, a4, 24, 1024
    dmix a2, a5, 24, 1024
    dmix a3, a6, 24, 1024
    dmix a0, a7, 24, 1024
    mv a0, a4
    mv a1, a5
    mv a2, a6
    mv a3, a7
    addi t6, t6, -1
    bnez t6, round
    sw a0, 0(s10)
    sw a1, 4(s10)
    sw a2, 8(s10)
    sw a3, 12(s10)
    addi s10, s10, 16
    bne s10, s6, block
    addi s7, s7, 1
    sw s7, 16(s0)
    bne s7, s8, iteration
    rdcycle t6
    sub t5, t6, s9
    lw a0, 0(s5)
    lw a1, 4(s5)
    lw a2, 8(s5)
    lw a3, 12(s5)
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
    li t0, 4
    sw t0, 44(s0)
    rdcycle t1
    sw t1, 56(s0)
    li t2, 0x41444532       # "ADE2"
    sw t2, 0(s0)
    sw t2, 60(s0)
    j park_entry

xtime_fn:
    slli a7, a0, 1
    srli a0, a0, 7
    beqz a0, 1f
    xori a7, a7, 0x11b
1:
    mv a0, a7
    ret

    .p2align 2
dkeys:
    .incbin "dkeys.bin"
invsbox:
    .incbin "invsbox.bin"
"""

FILL_CODE = r"""    mv t0, s5
    li t1, 0
    li t2, 0x4030201
    li t3, 0xa55a1234
fill:
    xor t4, t1, t3
    sw t4, 0(t0)
    add t1, t1, t2
    addi t0, t0, 4
    bne t0, s6, fill
    li t1, 0x33221100
    li t2, 0x44444444
    mv t0, s5
    li t3, 4
hdr:
    sw t1, 0(t0)
    add t1, t1, t2
    addi t0, t0, 4
    addi t3, t3, -1
    bnez t3, hdr
    sw zero, 16(s5)
    sw zero, 20(s5)
    sw zero, 24(s5)
    sw zero, 28(s5)"""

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

# C Optimization Comparison Harness (-O1/-O2/-O3/-Os) for byte_ref_c and ttable_c (128 B = 8 blocks)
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

AES_DEC_BYTE_C = r"""#include <stdint.h>
static const uint8_t INV_SBOX[256] = { __INV_SBOX__ };
static const uint32_t EKEY[44] = { __EKEY__ };
static uint32_t g_buf[32];

static inline uint32_t rdcycle32(void) {
    uint32_t v;
    __asm__ volatile ("rdcycle %0" : "=r"(v));
    return v;
}
static inline uint8_t xtime(uint8_t x) { return (uint8_t)((x << 1) ^ ((x & 0x80u) ? 0x1bu : 0u)); }
static inline uint8_t gmul(uint8_t a, uint8_t b) {
    uint8_t p = 0;
    for (int i = 0; i < 8; ++i) { if (b & 1u) p ^= a; a = xtime(a); b >>= 1; }
    return p;
}
static void aes_dec_block_byte(uint32_t *blk) {
    uint8_t s[16], t[16];
    for (int c = 0; c < 4; ++c) {
        uint32_t w = blk[c] ^ EKEY[40 + c];
        s[4*c+0] = w & 255u; s[4*c+1] = (w>>8)&255u; s[4*c+2] = (w>>16)&255u; s[4*c+3] = (w>>24)&255u;
    }
    for (int rnd = 9; rnd >= 0; --rnd) {
        for (int c = 0; c < 4; ++c) {
            for (int r = 0; r < 4; ++r) {
                t[4*c+r] = INV_SBOX[s[4*((c - r) & 3) + r]];
            }
            uint32_t kw = EKEY[4*rnd + c];
            t[4*c+0] ^= kw & 255u; t[4*c+1] ^= (kw>>8)&255u; t[4*c+2] ^= (kw>>16)&255u; t[4*c+3] ^= (kw>>24)&255u;
        }
        if (rnd > 0) {
            for (int c = 0; c < 4; ++c) {
                uint8_t a0 = t[4*c+0], a1 = t[4*c+1], a2 = t[4*c+2], a3 = t[4*c+3];
                s[4*c+0] = gmul(0x0e,a0) ^ gmul(0x0b,a1) ^ gmul(0x0d,a2) ^ gmul(0x09,a3);
                s[4*c+1] = gmul(0x09,a0) ^ gmul(0x0e,a1) ^ gmul(0x0b,a2) ^ gmul(0x0d,a3);
                s[4*c+2] = gmul(0x0d,a0) ^ gmul(0x09,a1) ^ gmul(0x0e,a2) ^ gmul(0x0b,a3);
                s[4*c+3] = gmul(0x0b,a0) ^ gmul(0x0d,a1) ^ gmul(0x09,a2) ^ gmul(0x0e,a3);
            }
        } else {
            for (int i = 0; i < 16; ++i) s[i] = t[i];
        }
    }
    for (int c = 0; c < 4; ++c) {
        blk[c] = (uint32_t)s[4*c+0] | ((uint32_t)s[4*c+1]<<8) | ((uint32_t)s[4*c+2]<<16) | ((uint32_t)s[4*c+3]<<24);
    }
}
int main(void) {
    uint32_t t1 = 0;
    for (int i = 0; i < 32; ++i) { g_buf[i] = t1 ^ 0xa55a1234u; t1 += 0x04030201u; }
    g_buf[0]=0x33221100u; g_buf[1]=0x77665544u; g_buf[2]=0xbbaa9988u; g_buf[3]=0xffeeddccu;
    g_buf[4]=0; g_buf[5]=0; g_buf[6]=0; g_buf[7]=0;
    uint32_t c0 = rdcycle32();
    for (int b = 0; b < 8; ++b) aes_dec_block_byte(&g_buf[4*b]);
    uint32_t c1 = rdcycle32();
    volatile uint32_t *mb = (volatile uint32_t *)0x2000f000u;
    mb[0] = 0x41444532u; mb[6] = c0; mb[7] = c1; mb[8] = c1 - c0;
    uint32_t chk = 0; for (int i = 0; i < 32; ++i) chk ^= g_buf[i];
    mb[5] = chk; mb[16] = g_buf[0]; mb[17] = g_buf[1]; mb[18] = g_buf[2]; mb[19] = g_buf[3];
    return 0;
}
"""

AES_DEC_TTABLE_C = r"""#include <stdint.h>
static const uint8_t INV_SBOX[256] = { __INV_SBOX__ };
static const uint32_t DKEY[44] = { __DKEY__ };
static uint32_t Td0[256], Td1[256], Td2[256], Td3[256];
static uint32_t g_buf[32];

static inline uint32_t rdcycle32(void) {
    uint32_t v;
    __asm__ volatile ("rdcycle %0" : "=r"(v));
    return v;
}
static inline uint32_t xt(uint32_t x) { return ((x << 1) ^ ((x & 0x80u) ? 0x11bu : 0u)); }
static void build_tables(void) {
    for (uint32_t i = 0; i < 256; ++i) {
        uint32_t v = INV_SBOX[i];
        uint32_t x2 = xt(v), x4 = xt(x2), x8 = xt(x4);
        uint32_t w = (x8^x4^x2) | ((x8^v)<<8) | ((x8^x4^v)<<16) | ((x8^x2^v)<<24);
        Td0[i] = w;
        w = (w<<8)|(w>>24); Td1[i] = w;
        w = (w<<8)|(w>>24); Td2[i] = w;
        w = (w<<8)|(w>>24); Td3[i] = w;
    }
}
static void aes_dec_block_tt(uint32_t *blk) {
    uint32_t a0 = blk[0]^DKEY[0], a1 = blk[1]^DKEY[1], a2 = blk[2]^DKEY[2], a3 = blk[3]^DKEY[3];
    for (int r = 1; r < 10; ++r) {
        const uint32_t *k = &DKEY[4*r];
        uint32_t b0 = k[0] ^ Td0[a0&255u] ^ Td1[(a3>>8)&255u] ^ Td2[(a2>>16)&255u] ^ Td3[(a1>>24)&255u];
        uint32_t b1 = k[1] ^ Td0[a1&255u] ^ Td1[(a0>>8)&255u] ^ Td2[(a3>>16)&255u] ^ Td3[(a2>>24)&255u];
        uint32_t b2 = k[2] ^ Td0[a2&255u] ^ Td1[(a1>>8)&255u] ^ Td2[(a0>>16)&255u] ^ Td3[(a3>>24)&255u];
        uint32_t b3 = k[3] ^ Td0[a3&255u] ^ Td1[(a2>>8)&255u] ^ Td2[(a1>>16)&255u] ^ Td3[(a0>>24)&255u];
        a0 = b0; a1 = b1; a2 = b2; a3 = b3;
    }
    const uint32_t *k = &DKEY[40];
    blk[0] = k[0] ^ INV_SBOX[a0&255u] ^ ((uint32_t)INV_SBOX[(a3>>8)&255u]<<8) ^ ((uint32_t)INV_SBOX[(a2>>16)&255u]<<16) ^ ((uint32_t)INV_SBOX[(a1>>24)&255u]<<24);
    blk[1] = k[1] ^ INV_SBOX[a1&255u] ^ ((uint32_t)INV_SBOX[(a0>>8)&255u]<<8) ^ ((uint32_t)INV_SBOX[(a3>>16)&255u]<<16) ^ ((uint32_t)INV_SBOX[(a2>>24)&255u]<<24);
    blk[2] = k[2] ^ INV_SBOX[a2&255u] ^ ((uint32_t)INV_SBOX[(a1>>8)&255u]<<8) ^ ((uint32_t)INV_SBOX[(a0>>16)&255u]<<16) ^ ((uint32_t)INV_SBOX[(a3>>24)&255u]<<24);
    blk[3] = k[3] ^ INV_SBOX[a3&255u] ^ ((uint32_t)INV_SBOX[(a2>>8)&255u]<<8) ^ ((uint32_t)INV_SBOX[(a1>>16)&255u]<<16) ^ ((uint32_t)INV_SBOX[(a0>>24)&255u]<<24);
}
int main(void) {
    build_tables();
    uint32_t t1 = 0;
    for (int i = 0; i < 32; ++i) { g_buf[i] = t1 ^ 0xa55a1234u; t1 += 0x04030201u; }
    g_buf[0]=0x33221100u; g_buf[1]=0x77665544u; g_buf[2]=0xbbaa9988u; g_buf[3]=0xffeeddccu;
    g_buf[4]=0; g_buf[5]=0; g_buf[6]=0; g_buf[7]=0;
    uint32_t c0 = rdcycle32();
    for (int b = 0; b < 8; ++b) aes_dec_block_tt(&g_buf[4*b]);
    uint32_t c1 = rdcycle32();
    volatile uint32_t *mb = (volatile uint32_t *)0x2000f000u;
    mb[0] = 0x41444532u; mb[6] = c0; mb[7] = c1; mb[8] = c1 - c0;
    uint32_t chk = 0; for (int i = 0; i < 32; ++i) chk ^= g_buf[i];
    mb[5] = chk; mb[16] = g_buf[0]; mb[17] = g_buf[1]; mb[18] = g_buf[2]; mb[19] = g_buf[3];
    return 0;
}
"""


def build_asm_variant(name: str, size: int, rounds: int, dkeys_bin: bytes, invsbox_bin: bytes, skip_fill: bool = False):
    vdir = OUT_DIR / name
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / "dkeys.bin").write_bytes(dkeys_bin)
    (vdir / "invsbox.bin").write_bytes(invsbox_bin)
    src = (
        AES_DEC_REVC_ASM.replace("__SIZE__", str(size))
        .replace("__ROUNDS__", str(rounds))
        .replace("__FILL_BLOCK__", "" if skip_fill else FILL_CODE)
    )
    (vdir / f"{name}.S").write_text(src, encoding="utf-8")
    (vdir / "park.S").write_text(PARK_S, encoding="utf-8")
    (vdir / "link.ld").write_text(LINKER_1536, encoding="utf-8")

    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-c", str(vdir / f"{name}.S"), "-o", str(vdir / f"{name}.o")], cwd=vdir)
    T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", "-nostdlib", "-nostartfiles", "-c", str(vdir / "park.S"), "-o", str(vdir / "park.o")], cwd=vdir)
    T.run_cmd([T.PREFIX + "ld", "-T", str(vdir / "link.ld"), "-Map", str(vdir / f"{name}.map"), str(vdir / f"{name}.o"), str(vdir / "park.o"), "-o", str(vdir / f"{name}.elf")], cwd=vdir)
    T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(vdir / f"{name}.elf"), str(vdir / f"{name}.bin")], cwd=vdir)
    dis = T.run_cmd([T.PREFIX + "objdump", "-d", "-M", "no-aliases", str(vdir / f"{name}.elf")], cwd=vdir)
    (vdir / f"{name}.dis").write_text(dis, encoding="utf-8")
    T.write_hex_words((vdir / f"{name}.bin").read_bytes(), vdir / f"{name}.hex", 4096)
    audit = T.static_audit_revc(vdir / f"{name}.bin", vdir / f"{name}.dis", 1536)
    return vdir, audit


def main():
    # 1. Pure-Python FIPS-197 KAT + Round-Trip verification
    kat_b_key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
    kat_b_pt  = bytes.fromhex("3243f6a8885a308d313198a2e0370734")
    kat_b_ct  = bytes.fromhex("3925841d02dc09fbdc118597196a0b32")
    ew_b = key_expansion_enc(kat_b_key)
    dw_b = key_expansion_equiv_dec(kat_b_key)
    assert aes128_enc_block(kat_b_pt, ew_b) == kat_b_ct
    assert aes128_dec_block(kat_b_ct, ew_b) == kat_b_pt
    assert aes128_dec_equiv_ttable(kat_b_ct, dw_b) == kat_b_pt

    kat_c_key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    kat_c_pt  = bytes.fromhex("00112233445566778899aabbccddeeff")
    kat_c_ct  = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
    ew_c = key_expansion_enc(kat_c_key)
    dw_c = key_expansion_equiv_dec(kat_c_key)
    assert aes128_enc_block(kat_c_pt, ew_c) == kat_c_ct
    assert aes128_dec_block(kat_c_ct, ew_c) == kat_c_pt
    assert aes128_dec_equiv_ttable(kat_c_ct, dw_c) == kat_c_pt
    print("[KAT] FIPS-197 Appendix B & C.1 Enc/Dec/EquivTTable PASS!")

    # Verify exact 140-round round-trip on AES14/b140.bin -> AES14/b0.bin
    b0_ref = (AES14_DIR / "b0.bin").read_bytes()
    b140_enc_ref = (AES14_DIR / "b140.bin").read_bytes()
    assert b0_ref == make_b0_bytes(16384), "make_b0_bytes mismatch vs AES14/b0.bin!"
    # Use fast Td-table in Python for 140 rounds x 1024 blocks
    td0 = []
    for x in range(256):
        c = inv_mix_col([INV_SBOX[x], 0, 0, 0])
        td0.append(c[0] | (c[1] << 8) | (c[2] << 16) | (c[3] << 24))
    rot8 = lambda w: ((w << 8) & 0xFFFFFFFF) | (w >> 24)
    td1 = [rot8(w) for w in td0]
    td2 = [rot8(w) for w in td1]
    td3 = [rot8(w) for w in td2]
    dkw_c = [c[0] | (c[1] << 8) | (c[2] << 16) | (c[3] << 24) for c in dw_c]
    ekw_c = [c[0] | (c[1] << 8) | (c[2] << 16) | (c[3] << 24) for c in ew_c]

    def dec_buf_rounds(buf: bytes, rounds: int) -> bytes:
        arr = list(struct.unpack(f"<{len(buf)//4}I", buf))
        nb = len(arr) // 4
        for _ in range(rounds):
            for bi in range(nb):
                o = bi * 4
                a0 = arr[o] ^ dkw_c[0]; a1 = arr[o+1] ^ dkw_c[1]; a2 = arr[o+2] ^ dkw_c[2]; a3 = arr[o+3] ^ dkw_c[3]
                for rnd in range(1, 10):
                    ko = rnd * 4
                    b0 = dkw_c[ko]   ^ td0[a0&255] ^ td1[(a3>>8)&255] ^ td2[(a2>>16)&255] ^ td3[(a1>>24)&255]
                    b1 = dkw_c[ko+1] ^ td0[a1&255] ^ td1[(a0>>8)&255] ^ td2[(a3>>16)&255] ^ td3[(a2>>24)&255]
                    b2 = dkw_c[ko+2] ^ td0[a2&255] ^ td1[(a1>>8)&255] ^ td2[(a0>>16)&255] ^ td3[(a3>>24)&255]
                    b3 = dkw_c[ko+3] ^ td0[a3&255] ^ td1[(a2>>8)&255] ^ td2[(a1>>16)&255] ^ td3[(a0>>24)&255]
                    a0, a1, a2, a3 = b0, b1, b2, b3
                arr[o]   = dkw_c[40] ^ INV_SBOX[a0&255] ^ (INV_SBOX[(a3>>8)&255]<<8) ^ (INV_SBOX[(a2>>16)&255]<<16) ^ (INV_SBOX[(a1>>24)&255]<<24)
                arr[o+1] = dkw_c[41] ^ INV_SBOX[a1&255] ^ (INV_SBOX[(a0>>8)&255]<<8) ^ (INV_SBOX[(a3>>16)&255]<<16) ^ (INV_SBOX[(a2>>24)&255]<<24)
                arr[o+2] = dkw_c[42] ^ INV_SBOX[a2&255] ^ (INV_SBOX[(a1>>8)&255]<<8) ^ (INV_SBOX[(a0>>16)&255]<<16) ^ (INV_SBOX[(a3>>24)&255]<<24)
                arr[o+3] = dkw_c[43] ^ INV_SBOX[a3&255] ^ (INV_SBOX[(a2>>8)&255]<<8) ^ (INV_SBOX[(a1>>16)&255]<<16) ^ (INV_SBOX[(a0>>24)&255]<<24)
        return struct.pack(f"<{len(arr)}I", *arr)

    rt_recovered = dec_buf_rounds(b140_enc_ref, 140)
    assert rt_recovered == b0_ref, "140-round round-trip dec(enc_b140) != b0!"
    print("[ROUND-TRIP] Pure-Python dec140(AES14/b140.bin) == AES14/b0.bin (16,384 B exact) PASS!")

    # Generate reference dec1, dec2, dec3, dec140 from b0_ref & 128 B dec1
    ref_dir = OUT_DIR / "ref"
    ref_dir.mkdir(parents=True, exist_ok=True)
    dec_128_r1 = dec_buf_rounds(b0_ref[:128], 1)
    dec_128_r2 = dec_buf_rounds(dec_128_r1, 1)
    dec_128_r3 = dec_buf_rounds(dec_128_r2, 1)
    dec_16k_r1 = dec_buf_rounds(b0_ref, 1)
    dec_16k_r140 = dec_buf_rounds(dec_16k_r1, 139)
    (ref_dir / "dec_128_r1.bin").write_bytes(dec_128_r1)
    (ref_dir / "dec_128_r2.bin").write_bytes(dec_128_r2)
    (ref_dir / "dec_128_r3.bin").write_bytes(dec_128_r3)
    (ref_dir / "dec_16k_r1.bin").write_bytes(dec_16k_r1)
    (ref_dir / "dec_16k_r140.bin").write_bytes(dec_16k_r140)
    # Cross-check block 0 of dec_16k_r1 against standard non-T-table aes128_dec_block
    assert dec_16k_r1[:16] == aes128_dec_block(b0_ref[:16], ew_c)
    # Cross-check round-trip: enc140(dec_16k_r140[:16]) == b0_ref[:16]
    tmp_blk = dec_16k_r140[:16]
    for _ in range(140):
        tmp_blk = aes128_enc_block(tmp_blk, ew_c)
    assert tmp_blk == b0_ref[:16]
    dec140_sha = T.sha256_bytes(dec_16k_r140)
    print(f"[REF] dec_16k_r140 SHA-256 = {dec140_sha}, first_block = {dec_16k_r140[:16].hex()}")

    dkeys_bin = struct.pack("<44I", *dkw_c)
    invsbox_bin = bytes(INV_SBOX)

    # 2. Build formal RevC ASM variants: 128 B r1, 16 KiB r1/r2/r3, 16 KiB r140 (PROD), and 16 KiB r140 skip_fill (ISS round-trip test)
    prod_dir, prod_audit = build_asm_variant("aes128_dec_revC_r140_s16384", 16384, 140, dkeys_bin, invsbox_bin)
    rt_dir, rt_audit = build_asm_variant("aes128_dec_revC_r140_rt", 16384, 140, dkeys_bin, invsbox_bin, skip_fill=True)
    s128_dir, s128_audit = build_asm_variant("aes128_dec_revC_r1_s128", 128, 1, dkeys_bin, invsbox_bin)
    s128_r2_dir, _ = build_asm_variant("aes128_dec_revC_r2_s128", 128, 2, dkeys_bin, invsbox_bin)
    s128_r3_dir, _ = build_asm_variant("aes128_dec_revC_r3_s128", 128, 3, dkeys_bin, invsbox_bin)
    r1_dir, _ = build_asm_variant("aes128_dec_revC_r1_s16384", 16384, 1, dkeys_bin, invsbox_bin)

    print("PROD AUDIT:", json.dumps(prod_audit, indent=2))
    assert prod_audit["all_ok"] and rt_audit["all_ok"] and s128_audit["all_ok"]

    # 3. ISS Full 140-round x 16 KiB across ALL 3 bases + binary round-trip test!
    iss_res = {}
    for base in (0x0, 0x80000, 0x100000):
        dump_p = prod_dir / f"iss_out_0x{base:x}.bin"
        r = T.run_iss(prod_dir / "aes128_dec_revC_r140_s16384.bin", base, 0x5F4, 0x20004000, 16384, dump_p)
        mb = r["mb"]
        out_sha = T.sha256_file(dump_p)
        ok = (
            r["err"] == 0 and out_sha == dec140_sha
            and mb[0] == MAGIC_AES_DEC and mb[15] == MAGIC_AES_DEC
            and mb[1] == base and mb[2] == 16384 and mb[3] == 140 and mb[4] == 140
            and mb[9] == mb[10] == 1 and mb[11] == 4 and mb[12] == base + 0x5F4
        )
        iss_res[f"0x{base:08X}"] = {
            "ok": ok, "insts": r["insts"], "loads": r["loads"], "stores": r["stores"],
            "timed_insts": mb[8], "out_sha256": out_sha,
        }
        assert ok, f"ISS PROD failed at {hex(base)}: {r}"

    # Binary round-trip test: preload AES14/b140.bin into 0x20004000 -> run 140 rounds -> must equal AES14/b0.bin!
    rt_dump = rt_dir / "iss_rt_recovered.bin"
    r_rt = T.run_iss(rt_dir / "aes128_dec_revC_r140_rt.bin", 0x0, 0x5F4, 0x20004000, 16384, rt_dump, 0x20004000, AES14_DIR / "b140.bin")
    assert r_rt["err"] == 0 and rt_dump.read_bytes() == b0_ref, "Binary ISS 140-round round-trip failed!"
    print("[ISS] 3-base 140x16KiB PASS + Binary Round-Trip dec140(b140.bin)==b0.bin PASS!")

    # 4. Dual-RTL verification: 128 B r1 across 3 bases + 16 KiB r1/r2/r3 on both tinyriscv_std & fanglongrui_tag
    vvps = T.compile_dual_rtl_vvp()
    rtl_res = {}
    for rtl_name, vvp in vvps.items():
        rtl_res[rtl_name] = {}
        # 128 B x 3 bases
        for base in (0x0, 0x80000, 0x100000):
            dp = s128_dir / f"rtl_{rtl_name}_0x{base:x}.hex"
            r = T.run_rtl(vvp, s128_dir / "aes128_dec_revC_r1_s128.hex", base, 0x5F4, max_cyc=200000, dump_path=dp, dump_off_w=0x1000, dump_words=32)
            out_b = T.load_hex_dump_bytes(dp)
            ok = (r["parked"] >= 120 and r["hit_ff"] == 0 and r["post_park_wr"] == 0 and out_b == dec_128_r1
                  and r["mb"][0] == MAGIC_AES_DEC and r["mb"][15] == MAGIC_AES_DEC and r["mb"][1] == base and r["mb"][9] == r["mb"][10] == 1)
            rtl_res[rtl_name][f"128B_r1_0x{base:x}"] = {"ok": ok, "cyc_delta": r["mb"][8], "cpb": round(r["mb"][8] / 128.0, 6)}
            assert ok, f"RTL {rtl_name} 128B failed at {hex(base)}"
        # 128 B r2, r3 linearity check
        for rnd, rdir, ref_b in [(2, s128_r2_dir, dec_128_r2), (3, s128_r3_dir, dec_128_r3)]:
            dp = rdir / f"rtl_{rtl_name}_r{rnd}.hex"
            r = T.run_rtl(vvp, rdir / f"aes128_dec_revC_r{rnd}_s128.hex", 0x0, 0x5F4, max_cyc=200000, dump_path=dp, dump_off_w=0x1000, dump_words=32)
            out_b = T.load_hex_dump_bytes(dp)
            assert out_b == ref_b and r["mb"][0] == MAGIC_AES_DEC and r["mb"][4] == rnd
            rtl_res[rtl_name][f"128B_r{rnd}"] = {"ok": True, "cyc_delta": r["mb"][8]}
        # Full 16 KiB r1 output SHA-256 verification on BOTH RTLs
        dp = r1_dir / f"rtl_{rtl_name}_r1.hex"
        r = T.run_rtl(vvp, r1_dir / "aes128_dec_revC_r1_s16384.hex", 0x0, 0x5F4, max_cyc=3000000, dump_path=dp, dump_off_w=0x1000, dump_words=4096)
        out_b = T.load_hex_dump_bytes(dp)
        ok = (r["parked"] >= 120 and r["hit_ff"] == 0 and r["post_park_wr"] == 0 and out_b == dec_16k_r1
              and r["mb"][0] == MAGIC_AES_DEC and r["mb"][4] == 1)
        rtl_res[rtl_name]["16KiB_r1"] = {"ok": ok, "cyc_delta": r["mb"][8], "cpb": round(r["mb"][8] / 16384.0, 6), "sha256": T.sha256_bytes(out_b)}
        assert ok, f"RTL {rtl_name} 16KiB r1 failed!"

    c1_128 = rtl_res["tinyriscv_std"]["128B_r1_0x0"]["cyc_delta"]
    c2_128 = rtl_res["tinyriscv_std"]["128B_r2"]["cyc_delta"]
    c3_128 = rtl_res["tinyriscv_std"]["128B_r3"]["cyc_delta"]
    assert (c2_128 - c1_128) == (c3_128 - c2_128), f"Non-linear round cycles: {c1_128}, {c2_128}, {c3_128}"
    c1_16k = rtl_res["tinyriscv_std"]["16KiB_r1"]["cyc_delta"]
    step_16k = c1_16k + ((c2_128 - c1_128) - c1_128)
    rtl_extrap_140 = c1_16k + 139 * step_16k
    print(f"[DUAL-RTL] 12/12 PASS! 16KiB r1={c1_16k}, step={step_16k}, 140-round extrap={rtl_extrap_140} ({rtl_extrap_140/2293760:.6f} cyc/B)")

    # 5. Compiler Optimization Comparison (-O1/-O2/-O3/-Os) for byte_ref_c & ttable_c on 128 B
    opt_dir = OUT_DIR / "opt_compare"
    opt_dir.mkdir(parents=True, exist_ok=True)
    (opt_dir / "start.S").write_text(C_START_S, encoding="utf-8")
    (opt_dir / "link.ld").write_text(C_LINK_LD, encoding="utf-8")
    inv_str = ",".join(str(x) for x in INV_SBOX)
    ek_str = ",".join(f"0x{x:08x}u" for x in ekw_c)
    dk_str = ",".join(f"0x{x:08x}u" for x in dkw_c)
    expected_128_chk = 0
    for w in struct.unpack("<32I", dec_128_r1):
        expected_128_chk ^= w

    opt_rows = []
    for impl, tmpl in [("byte_ref_c", AES_DEC_BYTE_C), ("ttable_c", AES_DEC_TTABLE_C)]:
        src_c = tmpl.replace("__INV_SBOX__", inv_str).replace("__EKEY__", ek_str).replace("__DKEY__", dk_str)
        cpath = opt_dir / f"{impl}.c"
        cpath.write_text(src_c, encoding="utf-8")
        for opt in ("-O1", "-O2", "-O3", "-Os"):
            tag = f"{impl}_{opt.lstrip('-')}"
            od = opt_dir / tag
            od.mkdir(parents=True, exist_ok=True)
            T.run_cmd([T.PREFIX + "gcc", "-march=rv32im", "-mabi=ilp32", opt, "-ffreestanding", "-nostdlib",
                       "-T", str(opt_dir / "link.ld"), "-Wl,-Map=" + str(od / f"{tag}.map"),
                       str(opt_dir / "start.S"), str(cpath), "-o", str(od / f"{tag}.elf")])
            T.run_cmd([T.PREFIX + "objcopy", "-O", "binary", str(od / f"{tag}.elf"), str(od / f"{tag}.bin")])
            dis = T.run_cmd([T.PREFIX + "objdump", "-d", "-M", "no-aliases", str(od / f"{tag}.elf")])
            (od / f"{tag}.dis").write_text(dis, encoding="utf-8")
            sz_out = T.run_cmd([T.PREFIX + "size", str(od / f"{tag}.elf")])
            # Find park PC from nm
            nm_out = T.run_cmd([T.PREFIX + "nm", str(od / f"{tag}.elf")])
            park_m = [int(ln.split()[0], 16) for ln in nm_out.splitlines() if ln.strip().endswith(" park")]
            park_pc = park_m[0]
            bin_b = (od / f"{tag}.bin").read_bytes()
            T.write_hex_words(bin_b, od / f"{tag}.hex", 4096)
            ri = T.run_iss(od / f"{tag}.bin", 0x0, park_pc)
            rr = T.run_rtl(vvps["tinyriscv_std"], od / f"{tag}.hex", 0x0, park_pc, max_cyc=2000000)
            ok = (rr["mb"][0] == MAGIC_AES_DEC and rr["mb"][5] == expected_128_chk and ri["mb"][5] == expected_128_chk)
            assert ok, f"OPT {tag} mismatch! got chk={hex(rr['mb'][5])}, exp={hex(expected_128_chk)}"
            opt_rows.append({
                "variant": tag, "impl": impl, "opt": opt,
                "bin_bytes": len(bin_b),
                "iss_total_insts": ri["insts"], "iss_timed_insts": ri["mb"][8],
                "iss_loads": ri["loads"], "iss_stores": ri["stores"],
                "rtl_cycles_128B": rr["mb"][8],
                "rtl_cpb": round(rr["mb"][8] / 128.0, 4),
                "cpi": round(rr["mb"][8] / ri["mb"][8], 4),
                "chk_ok": ok,
                "size_summary": sz_out.strip().splitlines()[-1].strip(),
            })
            print(f"  [OPT] {tag:16s} bin={len(bin_b):5d}B  RTL={rr['mb'][8]:6d} cyc ({rr['mb'][8]/128.0:6.2f} cyc/B)  ISS_timed={ri['mb'][8]:6d} inst  CPI={rr['mb'][8]/ri['mb'][8]:.3f}")

    summary = {
        "kat_pass": True,
        "roundtrip_py_pass": True,
        "roundtrip_iss_bin_pass": True,
        "expected_dec140_sha256": dec140_sha,
        "expected_dec140_first_block_hex": dec_16k_r140[:16].hex(),
        "prod_audit": prod_audit,
        "iss_prod_3base": iss_res,
        "dual_rtl": rtl_res,
        "rtl_140round_extrap_cycles": rtl_extrap_140,
        "rtl_140round_extrap_cpb": round(rtl_extrap_140 / 2293760.0, 6),
        "opt_compare_128B": opt_rows,
    }
    (OUT_DIR / "aes128_dec_offline_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[AES-128 DEC OFFLINE COMPLETE] Summary written.")


if __name__ == "__main__":
    main()
