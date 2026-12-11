/* CY63300 Memory Safety Item 2 — Silicon Image 1 (<=512 B single page):
 * Stage 0 (Normal baseline positive control) + Stage A (Unprotected static OOB write
 * matching vuln_tests.c L125-165 + physical mtvec trap probe + post-attack parity check).
 *
 * All 8 CY63300 silicon ironclad rules enforced:
 *   - RV32IM, .option norvc, .option norelax, <=512 B
 *   - ZERO sub-word loads/stores (no sb/sh/lb/lh/lbu/lhu)
 *   - ZERO `tp (x4)` refs, ZERO non-x1 jr/jalr (standard `ret` 0x00008067 only)
 *   - `_start` clears [21] complete slot immediately
 *   - 0x000: `auipc s1, 0` (3-base AUIPC relocation: 0x0 / 0x80000 / 0x100000)
 *   - ZERO writes to Flash/ROM addresses
 *   - Last 16 bytes of image: `jal ra, park` (0x004000EF) + 3x `0x0000006F`
 */

    .option norvc
    .option norelax
    .section .text
    .globl _start

_start:
    auipc s1, 0                     # 0x000: capture runtime entry base
    lui   s0, 0x2000f               # mailbox base = 0x2000F000
    sw    zero, 84(s0)              # [21] clear complete slot immediately

    # [00] magic="SO21" (0x534F3231), [01] version=1, [02] entry
    li    t0, 0x534F3231
    sw    t0, 0(s0)
    li    s11, 1                    # reusable constant 1
    sw    s11, 4(s0)
    sw    s1,  8(s0)

    # [03] ordinary SRAM sentinel @ 0x2000F140
    li    t0, 0x11223344
    sw    t0, 0x140(s0)
    lw    t1, 0x140(s0)
    sw    t1, 12(s0)

    # Static area base s3 = 0x2000F100, counters
    addi  s3, s0, 0x100
    mv    s8, zero                  # base_ok_cnt
    mv    t6, zero                  # a_hw_trap_cnt
    mv    s9, zero                  # a_mcause

    # Save mtvec_orig & install physical trap_probe
    csrr  s2, mtvec
    sw    s2, 16(s0)                # [04] mtvec_orig
    addi  s4, s1, %lo(trap_probe)
    csrw  mtvec, s4
    nop
    csrr  t0, mtvec
    sw    t0, 20(s0)                # [05] mtvec_installed

    # ------------------------------------------------------------------
    # Stage 0: Initialize g_static_area (inline once), compute golden_parity,
    # run 2 legal writes via safe_static_write (idx=0, idx=3), verify parity
    # ------------------------------------------------------------------
    sw    zero, 0(s3)
    sw    zero, 4(s3)
    sw    zero, 8(s3)
    sw    zero, 12(s3)
    lui   t0, 0x11110               # 0x11110000
    addi  t1, s3, 16
    addi  t2, s3, 32
1:  sw    t0, 0(t1)
    addi  t0, t0, 1
    addi  t1, t1, 4
    bne   t1, t2, 1b
    sw    s11, 32(s3)               # policy_flags = 1
    li    t0, 0x524F5442
    sw    t0, 36(s3)                # ro_vector_cfg = 0x524F5442

    jal   ra, calc_parity
    mv    s5, a0                    # s5 = golden_parity (0xF7EA0E19)
    sw    s5, 24(s0)                # [06] golden_parity

    li    a0, 0
    li    a1, 0x41424344
    jal   ra, safe_static_write
    li    a0, 3
    li    a1, 0x45464748
    jal   ra, safe_static_write

    sw    s8, 28(s0)                # [07] base_ok_cnt == 2
    jal   ra, calc_parity
    xor   t0, a0, s5
    seqz  t0, t0
    sw    t0, 32(s0)                # [08] base_parity_ok == 1

    # ------------------------------------------------------------------
    # Stage A: Unprotected static OOB writes (vuln_tests.c L157/L160 + ro_cfg)
    # ------------------------------------------------------------------
    lw    t0, 16(s3)
    lw    t1, 32(s3)
    lw    t2, 36(s3)
    sw    t0, 36(s0)                # [09] a_key0_before == 0x11110000
    sw    t1, 40(s0)                # [10] a_policy_before == 0x00000001
    sw    t2, 44(s0)                # [11] a_ro_before == 0x524F5442

    li    s6, 0xA3A2A1A0
    sw    s6, 16(s3)                # key_table[0] <- 0xA3A2A1A0
    li    s7, 0x58575655
    sw    s7, 32(s3)                # policy_flags <- 0x58575655
    li    s10, 0xDEAD2222
    sw    s10, 36(s3)               # ro_vector_cfg <- 0xDEAD2222

    lw    t0, 16(s3)
    lw    t1, 32(s3)
    lw    t2, 36(s3)
    sw    t0, 48(s0)                # [12] a_key0_after == 0xA3A2A1A0
    sw    t1, 52(s0)                # [13] a_policy_after == 0x58575655
    sw    t2, 56(s0)                # [14] a_ro_after == 0xDEAD2222
    sw    t6, 60(s0)                # [15] a_hw_trap_cnt == 0
    sw    s9, 64(s0)                # [16] a_mcause == 0

    mv    t3, zero
    bne   t0, s6, 2f
    addi  t3, t3, 1
2:  bne   t1, s7, 3f
    addi  t3, t3, 1
3:  bne   t2, s10, 4f
    addi  t3, t3, 1
4:  sw    t3, 68(s0)                # [17] a_oob_hit_cnt == 3
    sw    zero, 72(s0)
    bnez  t6, 5f
    sw    t3, 72(s0)                # [18] a_silent_corrupt_cnt == 3
5:
    jal   ra, calc_parity
    xor   t0, a0, s5
    snez  t0, t0
    sw    t0, 76(s0)                # [19] a_post_parity_mismatch == 1

    # Restore mtvec_orig, write complete=1, jump to tail park
    csrw  mtvec, s2
    nop
    csrr  t0, mtvec
    sw    t0, 80(s0)                # [20] mtvec_restored == mtvec_orig
    sw    s11, 84(s0)               # [21] complete == 1
    j     park_entry

calc_parity:
    li    a0, 0xA5A55A5A
    addi  t0, s3, 16
    addi  t1, s3, 40
1:  lw    t2, 0(t0)
    xor   a0, a0, t2
    addi  t0, t0, 4
    bne   t0, t1, 1b
    ret

safe_static_write:                  # a0=word_idx, a1=val (only idx < 4 allowed)
    li    t0, 4
    bgeu  a0, t0, 1f
    slli  t1, a0, 2
    add   t1, s3, t1
    sw    a1, 0(t1)
    addi  s8, s8, 1
1:  ret

    .balign 4
trap_probe:
    addi  t6, t6, 1
    csrr  s9, mcause
    csrr  t5, mepc
    addi  t5, t5, 4
    csrw  mepc, t5
    nop
    nop
    mret

park_entry:
    jal   ra, park                  # 0x004000EF
park:
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
