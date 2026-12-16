.section .text, "ax"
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
    li s6, 8192       # number of 32-bit words
    sw s6, 8(s0)            # words_per_round
    li s8, 1200       # rounds_target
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
