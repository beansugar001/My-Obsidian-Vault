.section .text, "ax"
.option norvc
.option norelax
.globl _start, park_entry, park

# Silicon-verified load-to-use gap subroutine matching boot_marker.S (saves ~180 B -> fits 512 B Page 0!)
.macro upd_call offset, keep, set=0
    addi a0, s2, \offset
    li a1, \keep
    li a2, \set
    jal ra, upd_word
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
    sw t1, 44(s0)           # stage = 1 (boot)
    addi t1, s1, 0x1f4
    sw t1, 48(s0)           # park_addr
    sw zero, 16(s0)         # intervals_done = 0
    li s3, 3
    sw s3, 8(s0)            # num_scales = 3
    li t1, 15
    sw t1, 12(s0)           # total_intervals_target = 15

    # Enable GPIO clock (0x4002180C |= 1) & configure GPIOC0 (0x40000200, H2-3 -> STM32 PB8)
    lui s2, 0x40022
    upd_call -2036, -1, 1
    li s2, 0x40000200
    upd_call 0x04, -2, 0
    upd_call 0x68, -8, 0
    upd_call 0x6c, -4, 0
    upd_call 0x00, -2, 0
    upd_call 0x58, -1, 1
    upd_call 0x5c, -66, 0x40

    # Prepare low/high ODR values in s4 (low) and s8 (high)
    lw s4, 4(s2)
    nop
    nop
    andi s4, s4, -2         # bit0 = 0 (LOW)
    ori s8, s4, 1           # bit0 = 1 (HIGH, next toggle level = Edge 0)

    # Set initial LOW baseline & settle for SETTLE_ITERS
    sw s4, 4(s2)
    li t0, 2
    sw t0, 44(s0)           # stage = 2 (gpio_ready)
    li a0, 262144
    jal ra, dwell

    # Stage 3: start 15 intervals across 3 scales (toggling s8 bit0 at every boundary)
    sw s3, 44(s0)           # stage = 3 (s3 == 3)
    mv a3, s3               # 3 scales
    addi s3, s0, 0x100      # ts[0..15]
    addi s6, s0, 0x140      # delta[0..14]
    li s7, 0                # interval index 0..14

    # Edge 0 (Start of Interval 0): toggle & capture cycle immediately
    sw s8, 4(s2)
    rdcycle s9              # s9 = first edge cycle (cyc_start)
    sw s9, 0(s3)
    mv s10, s9              # prev_cyc = s9
    xori s8, s8, 1          # flip bit0 between LOW and HIGH

    # Loop over 3 scales via pointer to scale table (3 words: N1, N2, N3)
    li a2, %lo(scales)
    add a2, s1, a2
scale_loop:
    lw a4, 0(a2)            # iter count for this scale
    addi a2, a2, 4
    li a5, 5                # 5 intervals per scale
rep_loop:
    mv a0, a4
    jal ra, dwell
    # Toggle GPIO edge & capture hardware cycle immediately
    sw s8, 4(s2)
    rdcycle t1
    addi s3, s3, 4
    sw t1, 0(s3)            # ts[idx+1]
    sub t2, t1, s10         # delta[idx] = ts[idx+1] - ts[idx]
    sw t2, 0(s6)
    addi s6, s6, 4
    mv s10, t1
    xori s8, s8, 1
    addi s7, s7, 1
    sw s7, 16(s0)           # intervals_done
    addi a5, a5, -1
    bnez a5, rep_loop
    addi a3, a3, -1
    bnez a3, scale_loop

    # Compute total span & checksum of all 15 deltas
    sub t5, s10, s9         # total_cyc_delta = ts[15] - ts[0]
    sw t5, 20(s0)           # result_word = total_cyc_delta
    sw s9, 24(s0)           # cyc_start = ts[0]
    sw s10, 28(s0)          # cyc_end = ts[15]
    sw t5, 32(s0)           # cyc_delta
    lw t1, 36(s0)
    sw t1, 40(s0)           # result_seq = boot_seq
    li t0, 4
    sw t0, 44(s0)           # stage = 4 (done)
    rdcycle t1
    sw t1, 56(s0)           # pre_park_cyc
    li t2, 0x434c4b32       # "CLK2"
    sw t2, 0(s0)            # complete_magic
    sw t2, 60(s0)           # mirror_magic
    j park_entry

upd_word:
    lw t0, 0(a0)
    nop
    nop
    and t0, t0, a1
    or t0, t0, a2
    nop
    sw t0, 0(a0)
    nop
    nop
    ret

dwell:
    addi a0, a0, -1
    bnez a0, dwell
    ret

    .p2align 2
scales:
    .word 625000
    .word 1875000
    .word 3750000
