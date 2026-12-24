.section .text, "ax"
.option norvc
.option norelax
.globl _start, park_entry, park

# Exact Batch 1 CRC32 RevC (32 KiB x 250 rounds, IEEE 0xEDB88320, input 0x04030201^0xA55A1234)
# Executed sequentially under A1 (Default) -> B (Volatile 16 MHz Trim 0x1E/0x05) -> A2 (Restored Default 0x00/0x01)
# Toggles GPIOC0 (0x40000204 -> STM32 PB8) at exact START & END of A1, B, A2 (6 clean edges!).
#
# Memory map:
#   MB = 0x2000F000 (20 words):
#     [0] magic (0x43524333 "CRC3"), [1] entry_base, [2] size (32768), [3] rounds (250), [4] rounds_done (A1)
#     [5] crc_A1, [6] cyc_start_A1, [7] cyc_end_A1, [8] cyc_delta_A1
#     [9] boot_seq, [10] result_seq, [11] stage (1..4), [12] park_addr, [13] start_ra, [14] pre_park_cyc, [15] mirror_magic
#   EX = 0x2000F100 (24 words):
#     [0..4]   A1: crc, cyc_start, cyc_end, cyc_delta, rounds
#     [5..9]   B:  crc, cyc_start, cyc_end, cyc_delta, rounds
#     [10..14] A2: crc, cyc_start, cyc_end, cyc_delta, rounds
#     [15]     mirror_magic (0x43524333)
#     [16..17] PRE_A1:  cp, reg24
#     [18..19] PRE_B:   cp, reg24
#     [20..21] POST_B:  cp, reg24
#     [22..23] POST_A2: cp, reg24

.macro upd_call offset, keep, set=0
    addi a0, s4, \offset
    li a1, \keep
    li a2, \set
    jal ra, upd_word
.endm

_start:
    auipc s1, 0
    li s0, 0x2000f000
    addi s11, s0, 0x100         # EX = 0x2000F100
    sw zero, 0(s0)
    sw zero, 60(s0)
    sw zero, 60(s11)
    sw ra, 52(s0)
    lw s10, 36(s0)
    addi s10, s10, 1
    sw s10, 36(s0)              # boot_seq++
    sw s1, 4(s0)
    li t0, 1
    sw t0, 44(s0)               # stage = 1
    addi t0, s1, 0x7f4
    sw t0, 48(s0)               # park_addr
    li s2, 0x20000400           # CRC table (1024 B)
    li s3, 0x20001000           # 32 KiB input buffer
    li t0, 32768
    sw t0, 8(s0)
    add s6, s3, t0              # end of 32 KiB buffer
    li s5, 250
    sw s5, 12(s0)

    # Enable GPIO clock & configure GPIOC0 (0x40000200 -> STM32 PB8)
    lui s4, 0x40022
    upd_call -2036, -1, 1
    li s4, 0x40000200
    upd_call 0x04, -2, 0
    upd_call 0x68, -8, 0
    upd_call 0x6c, -4, 0
    upd_call 0x00, -2, 0
    upd_call 0x58, -1, 1
    upd_call 0x5c, -66, 0x40

    # Save LOW/HIGH ODR in s7 (bit0=0) & t6 (wait: keep ODR_NEXT in sp! sp is unused in pure asm!)
    lw t0, 4(s4)
    nop
    nop
    andi t0, t0, -2
    sw t0, 4(s4)                # Start LOW
    ori sp, t0, 1               # sp = next ODR toggle value (Edge 0 = HIGH)

    # Build exact IEEE 802.3 CRC32 table at 0x20000400
    li t0, 0
    li t1, 0xedb88320
    mv t2, s2
table:
    mv t3, t0
    li t4, 8
bitloop:
    andi t5, t3, 1
    srli t3, t3, 1
    beqz t5, skip
    xor t3, t3, t1
skip:
    addi t4, t4, -1
    bnez t4, bitloop
    sw t3, 0(t2)
    addi t2, t2, 4
    addi t0, t0, 1
    li t6, 256
    bne t0, t6, table

    # Fill exact 32 KiB input buffer at 0x20001000
    li t0, 0
    li t1, 0x04030201
    li t2, 0xa55a1234
    mv t3, s3
fill:
    xor t4, t0, t2
    sw t4, 0(t3)
    add t0, t0, t1
    addi t3, t3, 4
    bne t3, s6, fill

    li t0, 2
    sw t0, 44(s0)               # stage = 2 (ready)

    # Snapshot PRE_A1 trim regs -> EX[16..17]
    jal ra, read_trim
    sw a0, 64(s11)
    sw a1, 68(s11)

    li a0, 131072
    jal ra, dwell
    li t0, 3
    sw t0, 44(s0)               # stage = 3 (running)

    # === A1: Default CRC32 (Edges 0 -> 1) ===
    jal ra, run_crc32
    sw a0, 0(s11)               # EX[0] = crc_A1
    sw s8, 4(s11)               # EX[1] = start_A1
    sw s9, 8(s11)               # EX[2] = end_A1
    sub t0, s9, s8
    sw t0, 12(s11)              # EX[3] = delta_A1
    sw s7, 16(s11)              # EX[4] = rounds_A1
    # Mirror A1 into main MB[4..8]
    sw s7, 16(s0)
    sw a0, 20(s0)
    sw s8, 24(s0)
    sw s9, 28(s0)
    sw t0, 32(s0)

    # === Switch to Volatile 16 MHz Trim (CP=0x1E, reg24=0x05) ===
    li a0, 0x1e
    li a1, 0x05
    jal ra, set_trim
    sw a0, 72(s11)              # EX[18] = PRE_B_cp
    sw a1, 76(s11)              # EX[19] = PRE_B_reg24
    li a0, 131072
    jal ra, dwell

    # === B: Volatile 16 MHz Trim CRC32 (Edges 2 -> 3) ===
    jal ra, run_crc32
    sw a0, 20(s11)              # EX[5] = crc_B
    sw s8, 24(s11)              # EX[6] = start_B
    sw s9, 28(s11)              # EX[7] = end_B
    sub t0, s9, s8
    sw t0, 32(s11)              # EX[8] = delta_B
    sw s7, 36(s11)              # EX[9] = rounds_B

    # Readback POST_B trim -> EX[20..21]
    jal ra, read_trim
    sw a0, 80(s11)
    sw a1, 84(s11)

    # === Restore Default (CP=0x00, reg24=0x01) ===
    li a0, 0x00
    li a1, 0x01
    jal ra, set_trim
    li a0, 131072
    jal ra, dwell

    # === A2: Restored Default CRC32 (Edges 4 -> 5) ===
    jal ra, run_crc32
    sw a0, 40(s11)              # EX[10] = crc_A2
    sw s8, 44(s11)              # EX[11] = start_A2
    sw s9, 48(s11)              # EX[12] = end_A2
    sub t0, s9, s8
    sw t0, 52(s11)              # EX[13] = delta_A2
    sw s7, 56(s11)              # EX[14] = rounds_A2

    # Readback POST_A2 trim -> EX[22..23]
    jal ra, read_trim
    sw a0, 88(s11)
    sw a1, 92(s11)

    # Finalize mailbox
    sw s10, 40(s0)              # result_seq = boot_seq
    li t0, 4
    sw t0, 44(s0)               # stage = 4
    rdcycle t1
    sw t1, 56(s0)               # pre_park_cyc
    li t1, 0x43524333           # "CRC3"
    sw t1, 0(s0)
    sw t1, 60(s0)
    sw t1, 60(s11)
    j park_entry

# Exact identical CRC32 IEEE inner loop from Batch 1 crc32_revC_r250.S
# Toggles GPIOC0 right before rdcycle s8 and right after rdcycle s9!
run_crc32:
    li a0, -1
    li s7, 0
    sw sp, 4(s4)                # Start Edge on GPIOC0 -> STM32 PB8!
    xori sp, sp, 1
    rdcycle s8
rounds:
    mv a1, s3
wordloop:
    lw a2, 0(a1)
    xor a0, a0, a2
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    lw a5, 4(a1)
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    xor a0, a0, a5
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    lw a2, 8(a1)
    xor a0, a0, a2
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    lw a5, 12(a1)
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    xor a0, a0, a5
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    andi a3, a0, 255
    slli a3, a3, 2
    add a3, s2, a3
    lw a4, 0(a3)
    srli a0, a0, 8
    xor a0, a0, a4
    addi a1, a1, 16
    bne a1, s6, wordloop
    addi s7, s7, 1
    bne s7, s5, rounds
    rdcycle s9
    sw sp, 4(s4)                # End Edge on GPIOC0 -> STM32 PB8!
    xori sp, sp, 1
    not a0, a0
    ret

set_trim:
    li t0, 0x4002102c
    lw zero, 0(t0)
    nop
    nop
    li t1, 0x40021800
    sw zero, 0(t1)
    nop
    nop
    li t0, 0x4002101c
    sw a0, 0(t0)
    nop
    nop
    sw a0, 0(t0)
    nop
    nop
    sw a1, 8(t0)
    nop
    nop
    sw a1, 8(t0)
    nop
    nop
read_trim:
    li t0, 0x4002101c
    lw a0, 0(t0)
    nop
    nop
    lw a1, 8(t0)
    nop
    nop
    ret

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
