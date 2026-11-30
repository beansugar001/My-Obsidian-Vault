/* CY63300 Memory Safety Item 1 — Image 1 (<=512 B single page):
 * 1a: Normal stack frame baseline + Unprotected return-slot overflow (vuln_tests.c L84-123)
 *     vs Software write-length bounds defense (`safe_stack_copy`, len <= 16 B).
 *
 * Silicon redlines:
 *   - RV32IM, .option norvc, .option norelax, <=512 B
 *   - ZERO sub-word loads/stores (no sb/sh/lb/lh/lbu/lhu)
 *   - 0x000: `auipc s1, 0` (3-base AUIPC relocation: 0x0 / 0x80000 / 0x100000)
 *   - Real stack sp = 0x2001FF00, mailbox s0 = 0x2000F000 (30 words = 120 B)
 *   - Physical mtvec trap counter installed & restored before exit
 *   - Mandatory `jal ra, park` (0x004000EF) immediately before `park: j park` (0x0000006F)
 */

    .option norvc
    .option norelax
    .section .text
    .globl _start

_start:
    auipc s1, 0                     # 0x000: capture runtime entry base
    lui   s0, 0x2000f               # mailbox base = 0x2000F000
    lui   sp, 0x20020
    addi  sp, sp, -256              # sp = 0x2001FF00 (matches V2C baseline)

    # [00] identity = "S1A1" (0x53314131), [01] entry, [04] sp_init
    li    s11, 0x53314131
    sw    s11, 0(s0)
    sw    s1,  4(s0)
    sw    sp,  16(s0)

    # [02] ordinary SRAM sentinel @ 0x2000F130 & [03] stack sentinel @ 0x2001FEFC
    li    t0, 0x11223344
    sw    t0, 0x130(s0)
    lw    t1, 0x130(s0)
    sw    t1, 8(s0)
    sw    t0, -4(sp)
    lw    t1, -4(sp)
    sw    t1, 12(s0)

    # AUIPC-relocated runtime addresses
    addi  s3, s1, %lo(target_normal)
    addi  s4, s1, %lo(target_hijacked)
    addi  s5, s1, %lo(trap_handler)
    sw    s3, 20(s0)                # [05] addr_target_normal
    sw    s4, 24(s0)                # [06] addr_target_hijacked
    sw    s5, 28(s0)                # [07] addr_trap_handler

    # Constants & counters
    li    s6, 0x13579BDF            # MAGIC_OK (frame_cookie)
    li    s7, 0xDEADBEEF            # MAGIC_BAD (overflow cookie)
    mv    s8, zero                  # sink
    mv    s9, zero                  # normal_cnt
    mv    s10, zero                 # hijack_cnt
    mv    gp, zero                  # block_cnt
    mv    t6, zero                  # hw_trap_cnt

    # Save mtvec_orig & install physical trap_handler
    csrr  s2, mtvec
    sw    s2, 32(s0)                # [08] mtvec_orig
    csrw  mtvec, s5
    nop
    csrr  t0, mtvec
    sw    t0, 36(s0)                # [09] mtvec_installed

    # Prepare 24 B payload @ 0x2000F100..0x2000F117:
    #   words 0..3 = 0x64636261 ('a','b','c','d'), word 4 = target_hijacked, word 5 = 0xDEADBEEF
    li    t0, 0x64636261
    sw    t0, 0x100(s0)
    sw    t0, 0x104(s0)
    sw    t0, 0x108(s0)
    sw    t0, 0x10c(s0)
    sw    s4, 0x110(s0)
    sw    s7, 0x114(s0)

    # ------------------------------------------------------------------
    # Baseline: 24 B stack frame { local_buf[16], saved_ra_shadow, frame_cookie }
    # Legal 16 B copy -> verify cookie & call target_normal
    # ------------------------------------------------------------------
    addi  sp, sp, -24
    sw    s3, 16(sp)                # saved_ra_shadow = target_normal
    sw    s6, 20(sp)                # frame_cookie    = MAGIC_OK
    li    a2, 4                     # 4 words = 16 B (legal)
    jal   ra, copy_words
    lw    t0, 20(sp)
    sw    t0, 40(s0)                # [10] base_cookie == 0x13579BDF
    lw    t0, 16(sp)
    sw    t0, 56(s0)                # [14] a1a_ra_before == target_normal
    jalr  ra, t0, 0                 # calls target_normal
    sw    s8, 44(s0)                # [11] base_sink == 0x01020304
    sw    s9, 48(s0)                # [12] base_normal_cnt == 1
    sw    s10, 52(s0)               # [13] base_hijack_cnt == 0

    # ------------------------------------------------------------------
    # Scenario A (1a Unprotected): 24 B unchecked overflow -> overwrites
    # saved_ra_shadow & frame_cookie -> JALR diverts to target_hijacked
    # ------------------------------------------------------------------
    li    a2, 6                     # 6 words = 24 B (overflow!)
    jal   ra, copy_words
    lw    t0, 16(sp)
    lw    t1, 20(sp)
    sw    t0, 60(s0)                # [15] a1a_ra_after == target_hijacked
    sw    t1, 64(s0)                # [16] a1a_cookie_after == 0xDEADBEEF
    jalr  ra, t0, 0                 # control flow diverted to target_hijacked!
    sw    s10, 68(s0)               # [17] a1a_hijack_cnt == 1
    addi  sp, sp, 24

    # ------------------------------------------------------------------
    # Scenario B (1a Software Bounds Check): timed safe_stack_copy(24 B)
    # blocked, zero corruption; then legit 16 B copy + target_normal pass
    # ------------------------------------------------------------------
    addi  sp, sp, -24
    sw    s3, 16(sp)                # reset clean frame
    sw    s6, 20(sp)
    li    a2, 6                     # same 24 B overflow payload
    rdcycle t2
    jal   ra, safe_stack_copy
    rdcycle t3
    sw    t2, 104(s0)               # [26] cyc_b1a_start
    sw    t3, 108(s0)               # [27] cyc_b1a_end
    sub   t4, t3, t2
    sw    t4, 112(s0)               # [28] cyc_b1a_delta

    lw    t0, 16(sp)
    lw    t1, 20(sp)
    sw    t0, 72(s0)                # [18] b1a_ra_after == target_normal
    sw    t1, 76(s0)                # [19] b1a_cookie_after == 0x13579BDF
    sw    gp, 80(s0)                # [20] b1a_block_cnt == 1

    li    a2, 4                     # legal 16 B copy via same safe_stack_copy
    jal   ra, safe_stack_copy
    lw    t0, 16(sp)
    jalr  ra, t0, 0                 # legit target_normal still allowed
    sw    s9, 84(s0)                # [21] b1a_normal_cnt == 2
    sw    s10, 88(s0)               # [22] b1a_hijack_cnt == 1 (0 new hijacks)
    addi  sp, sp, 24

    # ------------------------------------------------------------------
    # Restore mtvec, record sp_final / hw_trap_cnt / complete, jal ra, park
    # ------------------------------------------------------------------
    sw    sp, 92(s0)                # [23] sp_final == 0x2001FF00
    sw    t6, 96(s0)                # [24] hw_trap_cnt == 0
    csrw  mtvec, s2
    nop
    csrr  t0, mtvec
    sw    t0, 100(s0)               # [25] mtvec_restored == mtvec_orig
    addi  t0, s11, 1                # complete = 0x53314132 ("S1A2")
    sw    t0, 116(s0)               # [29] complete
    jal   ra, park                  # mandatory 0x004000EF guard

park:
    j     park                      # 0x0000006F

safe_stack_copy:
    li    t1, 4                     # max 4 words (16 B)
    bgtu  a2, t1, safe_copy_block
copy_words:                         # copies a2 words from (s0+0x100) -> sp
    mv    a0, sp
    addi  a1, s0, 0x100
1:  lw    t0, 0(a1)
    sw    t0, 0(a0)
    addi  a0, a0, 4
    addi  a1, a1, 4
    addi  a2, a2, -1
    bnez  a2, 1b
    ret
safe_copy_block:
    addi  gp, gp, 1
    ret

target_normal:
    li    t0, 0x01020304
    xor   s8, s8, t0
    addi  s9, s9, 1
    ret

target_hijacked:
    addi  s10, s10, 1
    ret

    .balign 4
trap_handler:
    addi  t6, t6, 1
    csrr  t5, mepc
    addi  t5, t5, 4
    csrw  mepc, t5
    nop
    nop
    mret
