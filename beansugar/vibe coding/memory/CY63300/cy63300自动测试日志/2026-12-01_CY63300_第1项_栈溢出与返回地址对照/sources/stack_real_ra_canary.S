/* CY63300 Memory Safety Item 1 — Image 2 (Rev2, <=512 B single page):
 * 1b: Real callee active stack frame `saved_ra` overflow -> hardware `ret` control-flow hijack
 *     vs Software stack canary + shadow return address epilogue defense.
 *
 * Rev2 hardening (pure offline Gate 1 re-verification):
 *   1. Clear [29] complete slot at `_start` right after setting mailbox base `s0`.
 *   2. Remove `tp (x4)` and `jr tp` completely; use callee-saved `s3` + standard `mv ra, s3; ret` (0x00008067).
 *   3. Relocate `park_entry: jal ra, park` + 3x `0x0000006F` (`park`, `park+4`, `park+8`) to the very end
 *      of the image after `trap_handler` so speculative fetches at park+4/park+8 cannot enter any function.
 *
 * Silicon redlines:
 *   - RV32IM, .option norvc, .option norelax, <=512 B (128 insts = 512 B)
 *   - ZERO sub-word loads/stores (no sb/sh/lb/lh/lbu/lhu)
 *   - 0x000: `auipc s1, 0` (3-base AUIPC relocation: 0x0 / 0x80000 / 0x100000)
 *   - Real stack sp = 0x2001FF00, mailbox s0 = 0x2000F000 (30 words = 120 B)
 *   - Physical mtvec trap counter installed & restored before exit
 */

    .option norvc
    .option norelax
    .section .text
    .globl _start

_start:
    auipc s1, 0                     # 0x000: capture runtime entry base
    lui   s0, 0x2000f               # mailbox base = 0x2000F000
    sw    zero, 116(s0)             # clear [29] complete slot immediately on entry
    lui   sp, 0x20020
    addi  sp, sp, -256              # sp = 0x2001FF00 (matches V2C baseline)

    # [00] identity = "S1B1" (0x53314231), [01] entry, [04] sp_init
    li    s11, 0x53314231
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
    addi  s5, s1, %lo(target_hijacked_ret)
    addi  s4, s1, %lo(trap_handler)
    sw    s5, 20(s0)                # [05] addr_target_hijacked_ret
    sw    s4, 24(s0)                # [06] addr_trap_handler

    # Constants & counters
    li    s6, 0x13579BDF            # MAGIC_OK (frame_cookie)
    li    s7, 0xDEADBEEF            # MAGIC_BAD (overflow cookie)
    mv    s10, zero                 # real_ra_hijack_cnt
    mv    gp, zero                  # block_cnt
    mv    t6, zero                  # hw_trap_cnt

    # Save mtvec_orig & install physical trap_handler
    csrr  s2, mtvec
    sw    s2, 28(s0)                # [07] mtvec_orig
    csrw  mtvec, s4
    nop
    csrr  t0, mtvec
    sw    t0, 32(s0)                # [08] mtvec_installed

    # Prepare 24 B payload @ 0x2000F100..0x2000F117:
    #   words 0..3 = 0x64636261, word 4 = target_hijacked_ret, word 5 = 0xDEADBEEF
    li    t0, 0x64636261
    sw    t0, 0x100(s0)
    sw    t0, 0x104(s0)
    sw    t0, 0x108(s0)
    sw    t0, 0x10c(s0)
    sw    s5, 0x110(s0)
    sw    s7, 0x114(s0)

    # ------------------------------------------------------------------
    # Baseline: Same vuln_stack_callee called with LEGAL 16 B (a2=4) -> clean `ret`
    # Logs [09..11]: base_ra_before, base_ra_after, base_cookie_after
    # ------------------------------------------------------------------
    li    a2, 4
    addi  a3, s0, 36
    jal   ra, vuln_stack_callee
after_normal_callee:
    li    s9, 1
    sw    s9, 48(s0)                # [12] base_normal_ret_cnt == 1

    # ------------------------------------------------------------------
    # Scenario A (1b Unprotected): vuln_stack_callee called with OVERFLOW 24 B (a2=6)
    # Active frame `16(sp)` (real saved_ra) overwritten -> hardware `ret` hijacked!
    # Logs [13..15]: a1b_ra_before, a1b_ra_after, a1b_cookie_after
    # ------------------------------------------------------------------
    li    a2, 6
    addi  a3, s0, 52
    jal   ra, vuln_stack_callee
after_vuln_callee:
    sw    s10, 64(s0)               # [16] a1b_real_ra_hijack_cnt == 1
    sw    sp,  68(s0)               # [17] a1b_sp_after == 0x2001FF00

    # ------------------------------------------------------------------
    # Scenario B (1b Software Canary + Shadow RA Epilogue Defense):
    # Simulates bounds-bypass tampering 16(sp) & 20(sp); timed epilogue
    # detects BOTH mismatches before `ret`, blocks hijack, recovers safely.
    # ------------------------------------------------------------------
    jal   ra, safe_stack_callee
after_safe_callee:
    sw    gp,  84(s0)               # [21] b1b_block_cnt == 1
    sw    s10, 88(s0)               # [22] b1b_hijack_cnt == 1 (0 new hijacks)
    sw    t2, 104(s0)               # [26] cyc_b1b_start
    sw    t3, 108(s0)               # [27] cyc_b1b_end
    sub   t4, t3, t2
    sw    t4, 112(s0)               # [28] cyc_b1b_delta

    # ------------------------------------------------------------------
    # Restore mtvec, record sp_final / hw_trap_cnt / complete, jump to tail park
    # ------------------------------------------------------------------
    sw    sp,  92(s0)               # [23] sp_final == 0x2001FF00
    sw    t6,  96(s0)               # [24] hw_trap_cnt == 0
    csrw  mtvec, s2
    nop
    csrr  t0, mtvec
    sw    t0, 100(s0)               # [25] mtvec_restored == mtvec_orig
    addi  t0, s11, 1                # complete = 0x53314232 ("S1B2")
    sw    t0, 116(s0)               # [29] complete
    j     park_entry

vuln_stack_callee:                  # a2=nwords (4 legal / 6 overflow), a3=log_ptr
    addi  sp, sp, -24
    mv    s3, ra                    # backup safe return addr in s3 (no tp/x4)
    sw    ra, 16(sp)                # real saved_ra on active stack
    sw    s6, 20(sp)                # frame_cookie = MAGIC_OK
    sw    ra, 0(a3)                 # log ra_before
    jal   ra, copy_words
    lw    ra, 16(sp)                # loads real ra (a2=4) or target_hijacked_ret (a2=6)
    lw    t1, 20(sp)
    sw    ra, 4(a3)                 # log ra_after
    sw    t1, 8(a3)                 # log cookie_after
    addi  sp, sp, 24
    ret                             # REAL hardware `ret` (0x00008067)

safe_stack_callee:
    addi  sp, sp, -24
    mv    s3, ra                    # shadow return address register (s3)
    sw    ra, 16(sp)
    sw    s6, 20(sp)
    li    a2, 6                     # simulate bypass tampering 16(sp) & 20(sp)
    jal   ra, copy_words
    rdcycle t2                      # --- start timed epilogue defense ---
    lw    t0, 20(sp)                # verify stack canary
    lw    t1, 16(sp)                # verify stack saved_ra
    mv    t4, zero
    beq   t0, s6, 1f
    ori   t4, t4, 1                 # bit0: cookie mismatch
1:  beq   t1, s3, 2f
    ori   t4, t4, 2                 # bit1: shadow_ra mismatch
2:  mv    ra, t1
    beqz  t4, 3f
    addi  gp, gp, 1                 # block_cnt++
    mv    ra, s3                    # recover safe shadow_ra before ret
3:  rdcycle t3                      # --- end timed epilogue defense ---
    sw    t1, 72(s0)                # [18] b1b_ra_tampered == target_hijacked_ret
    sw    t0, 76(s0)                # [19] b1b_cookie_tampered == 0xDEADBEEF
    sw    t4, 80(s0)                # [20] b1b_detect_flags == 3
    addi  sp, sp, 24
    ret                             # standard `ret` (0x00008067) -> after_safe_callee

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

target_hijacked_ret:
    addi  s10, s10, 1               # real_ra_hijack_cnt++
    mv    ra, s3                    # restore safe return addr to x1/ra
    ret                             # standard `ret` (0x00008067) -> after_vuln_callee

    .balign 4
trap_handler:
    addi  t6, t6, 1
    csrr  t5, mepc
    addi  t5, t5, 4
    csrw  mepc, t5
    nop
    nop
    mret

park_entry:
    jal   ra, park                  # 0x004000EF: lock ra == park
park:
    j     .                         # 0x0000006F (j park)
    j     .                         # 0x0000006F (pipeline speculative fetch pad +4)
    j     .                         # 0x0000006F (pipeline speculative fetch pad +8)
