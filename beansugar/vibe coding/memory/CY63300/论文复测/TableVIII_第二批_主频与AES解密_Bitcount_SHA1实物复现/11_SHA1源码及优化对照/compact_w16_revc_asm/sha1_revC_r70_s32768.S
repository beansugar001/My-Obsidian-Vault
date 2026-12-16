.section .text, "ax"
.option norvc
.option norelax
.globl _start, park_entry, park

.macro ROL32 dst, src, n
    slli t4, \src, \n
    srli t5, \src, (32 - \n)
    or \dst, t4, t5
.endm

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

    li s5, 0x20004000       # message buffer base (32 KiB + 64 B pad = 0x20004000..0x2000C03F)
    li s6, 32768       # message length in bytes (32768)
    sw s6, 8(s0)
    li s8, 70       # rounds_target (70)
    sw s8, 12(s0)

    # 1. Generate deterministic 32 KiB message (big-endian 32-bit words) + 64-byte FIPS-180-4 padding block at end
    mv t0, s5
    add t6, s5, s6          # end of data = start of padding block
    li t1, 0x12345678
    li t2, 0x01020304
    li t3, 0x55aa33cc
fill_msg:
    add t1, t1, t2
    xor t4, t1, t3
    sw t4, 0(t0)
    addi t0, t0, 4
    bne t0, t6, fill_msg

    # Write 64-byte FIPS-180-4 padding block at t6: [0]=0x80000000, [1..14]=0, [15]=NBYTES*8
    li t1, 0x80000000
    sw t1, 0(t6)
    addi t0, t6, 4
    addi t2, t6, 60
zero_pad:
    sw zero, 0(t0)
    addi t0, t0, 4
    bne t0, t2, zero_pad
    slli t1, s6, 3          # bit length (for NBYTES=32768 -> 262144 = 0x40000)
    sw t1, 60(t6)

    addi s6, t6, 64         # s6 = end pointer including padding block (513 blocks total)
    li s2, 0x20001000       # rolling W[16] scratchpad in SRAM (64 B)

    # Load SHA-1 IV & K constants pointer (PIC via s1)
    li s11, %lo(sha1_consts)
    add s11, s1, s11

    li t0, 2
    sw t0, 44(s0)           # stage = 2 (ready)
    li s7, 0                # round counter
    li t0, 3
    sw t0, 44(s0)           # stage = 3 (running)

    rdcycle s9              # cyc_start

round_loop:
    # Reset SHA-1 state H0..H4 in s3, s4, a4, a5, a6? Keep H0..H4 in SRAM 0x20001040 (5 words) so regs stay free!
    addi t0, s2, 64         # state ptr = 0x20001040
    lw t1, 0(s11)
    lw t2, 4(s11)
    lw t3, 8(s11)
    lw t4, 12(s11)
    lw t5, 16(s11)
    sw t1, 0(t0)
    sw t2, 4(t0)
    sw t3, 8(t0)
    sw t4, 12(t0)
    sw t5, 16(t0)

    mv s10, s5              # block pointer

block_loop:
    # Load H0..H4 into a0..a4 (A, B, C, D, E)
    addi t0, s2, 64
    lw a0, 0(t0)
    lw a1, 4(t0)
    lw a2, 8(t0)
    lw a3, 12(t0)
    lw a4, 16(t0)

    # Copy 16 input words into W[0..15] at s2
    mv t0, s10
    mv t1, s2
    addi t2, s2, 64
copy_w:
    lw t3, 0(t0)
    sw t3, 0(t1)
    addi t0, t0, 4
    addi t1, t1, 4
    bne t1, t2, copy_w

    # 80 compression rounds: t6 = i (0..79)
    li t6, 0
    li a7, 80
comp_loop:
    # If i < 16: w = W[i]; else compute rolling W[i&15] = rol1(W[(i-3)&15]^W[(i-8)&15]^W[(i-14)&15]^W[i&15])
    andi t0, t6, 15
    slli t0, t0, 2
    add t0, s2, t0          # &W[i&15]
    lw a5, 0(t0)            # W[i&15] (also W[(i-16)&15])
    li t1, 16
    bltu t6, t1, have_w

    addi t1, t6, 13         # (i-3) mod 16
    andi t1, t1, 15
    slli t1, t1, 2
    add t1, s2, t1
    lw t2, 0(t1)
    xor a5, a5, t2

    addi t1, t6, 8          # (i-8) mod 16
    andi t1, t1, 15
    slli t1, t1, 2
    add t1, s2, t1
    lw t2, 0(t1)
    xor a5, a5, t2

    addi t1, t6, 2          # (i-14) mod 16
    andi t1, t1, 15
    slli t1, t1, 2
    add t1, s2, t1
    lw t2, 0(t1)
    xor a5, a5, t2

    # rol32(a5, 1)
    slli t4, a5, 1
    srli t5, a5, 31
    or a5, t4, t5
    sw a5, 0(t0)

have_w:
    # Select f(B,C,D) and K based on i (t6): 0..19, 20..39, 40..59, 60..79
    li t1, 20
    bltu t6, t1, phase0
    li t1, 40
    bltu t6, t1, phase1
    li t1, 60
    bltu t6, t1, phase2
    # phase 3 (60..79): f = B ^ C ^ D, K = K3
    xor t0, a1, a2
    xor t0, t0, a3
    lw t1, 32(s11)
    j do_round
phase0:
    # (B & C) | ((~B) & D) == D ^ (B & (C ^ D))
    xor t0, a2, a3
    and t0, t0, a1
    xor t0, t0, a3
    lw t1, 20(s11)
    j do_round
phase1:
    xor t0, a1, a2
    xor t0, t0, a3
    lw t1, 24(s11)
    j do_round
phase2:
    # (B & C) | (D & (B | C))
    or t2, a1, a2
    and t2, t2, a3
    and t0, a1, a2
    or t0, t0, t2
    lw t1, 28(s11)

do_round:
    # temp = rol32(A, 5) + f + E + K + w
    ROL32 t2, a0, 5
    add t2, t2, t0
    add t2, t2, a4
    add t2, t2, t1
    add t2, t2, a5
    # E=D; D=C; C=rol32(B,30); B=A; A=temp
    mv a4, a3
    mv a3, a2
    ROL32 a2, a1, 30
    mv a1, a0
    mv a0, t2

    addi t6, t6, 1
    bne t6, a7, comp_loop

    # Update H0..H4
    addi t0, s2, 64
    lw t1, 0(t0)
    lw t2, 4(t0)
    lw t3, 8(t0)
    lw t4, 12(t0)
    lw t5, 16(t0)
    add t1, t1, a0
    add t2, t2, a1
    add t3, t3, a2
    add t4, t4, a3
    add t5, t5, a4
    sw t1, 0(t0)
    sw t2, 4(t0)
    sw t3, 8(t0)
    sw t4, 12(t0)
    sw t5, 16(t0)

    addi s10, s10, 64
    bne s10, s6, block_loop

    addi s7, s7, 1
    sw s7, 16(s0)           # rounds_done
    bne s7, s8, round_loop

    rdcycle t6              # cyc_end
    sub t5, t6, s9          # cyc_delta

    # Save 20-byte digest H0..H4 to mailbox[16..20] (0x2000F040..0x2000F050) and EX[0..4] (0x2000F100..0x2000F110)
    addi t0, s2, 64
    lw a0, 0(t0)
    lw a1, 4(t0)
    lw a2, 8(t0)
    lw a3, 12(t0)
    lw a4, 16(t0)
    sw a0, 20(s0)           # result_word = H0
    sw s9, 24(s0)           # cyc_start
    sw t6, 28(s0)           # cyc_end
    sw t5, 32(s0)           # cyc_delta
    lw t1, 36(s0)
    sw t1, 40(s0)           # result_seq = boot_seq
    sw a0, 64(s0)           # H0
    sw a1, 68(s0)           # H1
    sw a2, 72(s0)           # H2
    sw a3, 76(s0)           # H3
    addi t2, s0, 0x100
    sw a0, 0(t2)
    sw a1, 4(t2)
    sw a2, 8(t2)
    sw a3, 12(t2)
    sw a4, 16(t2)           # H4 (complete 20-byte digest!)

    li t0, 4
    sw t0, 44(s0)           # stage = 4
    rdcycle t1
    sw t1, 56(s0)           # pre_park_cyc
    li t2, 0x53484132       # "SHA2"
    sw t2, 0(s0)
    sw t2, 60(s0)
    j park_entry

    .p2align 2
sha1_consts:
    .word 0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0
    .word 0x5A827999, 0x6ED9EBA1, 0x8F1BBCDC, 0xCA62C1D6
