/*
 * CY63300 SEHTAG Split Probe V4B — HAT opcode=0x0B Probe (Exact 512 B / 128 insts)
 * Safety-reordered sequence so UAF (B4) executes BEFORE Double-Free (B5), protecting
 * B1..B4 silicon evidence even if unmodified mcu_memory_security.v:481 ERROR valid_o
 * omission stalls Double-Free (B5 writes stage_reached=6 BEFORE issuing 2nd HFREE):
 *   - stage=1: header + mtvec installed + HAT INIT wait loop (120 iters)
 *   - stage=2: B1 SET_HBR (0x0000550B)
 *   - stage=3: B2 HALLOC(256, 1) (0x00C5950B)
 *   - stage=4: B3 1st HFREE(b2_halloc_addr) (0x0005A50B)
 *   - stage=5: B4 UAF test (range-guarded 0x20000000 <= addr < 0x2000F000 && aligned, else "SKIP" 0x534B4950)
 *   - stage=6: pre-committed BEFORE B5 Double-Free (2nd HFREE 0x0005A50B)
 *   - stage=7: cleanup (mtvec_restored, csr_803_final, total_mtvec_cnt, total_vec004_cnt, complete=1) -> park
 *
 * 24-word (96 B) Mailbox at s0 = 0x2000F000:
 *   [00] +0x00 magic = 0x56344231 ("V4B1")
 *   [01] +0x04 entry (s1)
 *   [02] +0x08 stage_reached (1..7)
 *   [03] +0x0C mtvec_orig
 *   [04] +0x10 b1_set_hbr_res
 *   [05] +0x14 b1_trap_cnt
 *   [06] +0x18 b1_mcause
 *   [07] +0x1C b2_halloc_addr
 *   [08] +0x20 b2_trap_cnt
 *   [09] +0x24 b2_mcause
 *   [10] +0x28 b3_hfree1_res
 *   [11] +0x2C b3_trap_cnt
 *   [12] +0x30 b3_mcause
 *   [13] +0x34 b4_uaf_mem_after (0x534B4950 "SKIP" if skipped)
 *   [14] +0x38 b4_uaf_trap_cnt
 *   [15] +0x3C b4_uaf_mcause
 *   [16] +0x40 b5_hfree2_res
 *   [17] +0x44 b5_trap_cnt
 *   [18] +0x48 b5_mcause
 *   [19] +0x4C mtvec_restored
 *   [20] +0x50 csr_803_final
 *   [21] +0x54 total_mtvec_cnt
 *   [22] +0x58 total_vec004_cnt
 *   [23] +0x5C complete = 1
 */

    .section .text.init, "ax"
    .option norvc
    .globl _start
    .globl hat_wait
    .globl b1_after
    .globl b2_after
    .globl b3_after
    .globl b4_after
    .globl b4_skip
    .globl b5_after
    .globl b_prep
    .globl b_store
    .globl sehtag_trap
    .globl trap_at_004
    .globl trap_common
    .globl park_entry
    .globl park

_start:
    /* Ironclad #4 & #9: PIC base + 0x004 hardcoded violation catcher */
    auipc   s1, 0                       /* 0x000: 0x00000497 */
    csrr    t0, 0x803                   /* 0x004: 0x803022F3 */
    bnez    t0, trap_at_004             /* 0x008 */
    lui     s0, 0x2000f                 /* 0x00C: s0 = 0x2000F000 */
    sw      zero, 92(s0)                /* 0x010: clear [23] complete immediately */

    li      t0, 0x56344231              /* "V4B1" */
    sw      t0, 0(s0)                   /* [00] magic */
    sw      s1, 4(s0)                   /* [01] entry */
    addi    s6, zero, 1
    sw      s6, 8(s0)                   /* [02] stage_reached = 1 */
    csrr    s2, mtvec
    sw      s2, 12(s0)                  /* [03] mtvec_orig */
    addi    t0, s1, %lo(sehtag_trap)
    csrw    mtvec, t0

    mv      t6, zero                    /* total_mtvec_cnt */
    mv      s10, zero                   /* total_vec004_cnt */
    li      s5, 0xDEADBEEF              /* HAT return sentinel */
    addi    a3, s0, 16                  /* mailbox cursor -> [04] */

    /* HAT INIT wait loop (~500+ cycles > 256-cycle INIT) */
hat_wait:
    addi    t0, zero, 120
1:
    addi    t0, t0, -1
    bnez    t0, 1b

    /* B1: SET_HBR (rd=a0, rs1=x0, rs2=x0, funct3=5, op=0x0B) */
    jal     ra, b_prep
    addi    s11, s1, %lo(b1_after)
    .word   0x0000550B
    nop
    nop
b1_after:
    jal     ra, b_store                 /* [04..06], stage=2 */

    /* B2: HALLOC(256, 1) (rd=a0, rs1=a1=256, rs2=a2=1, funct3=1, op=0x0B) */
    jal     ra, b_prep
    addi    a1, zero, 256
    addi    a2, zero, 1
    addi    s11, s1, %lo(b2_after)
    .word   0x00C5950B
    nop
    nop
b2_after:
    mv      s4, a0                      /* save b2_halloc_addr */
    jal     ra, b_store                 /* [07..09], stage=3 */

    /* B3: 1st HFREE(b2_halloc_addr) (rd=a0, rs1=a1, rs2=x0, funct3=2, op=0x0B) */
    jal     ra, b_prep
    mv      a1, s4
    addi    s11, s1, %lo(b3_after)
    .word   0x0005A50B
    nop
    nop
b3_after:
    jal     ra, b_store                 /* [10..12], stage=4 */

    /* B4: Range-guarded UAF test BEFORE Double-Free (0x20000000 <= s4 < 0x2000F000 && aligned) */
    lui     t0, 0x20000
    bltu    s4, t0, b4_skip
    bgeu    s4, s0, b4_skip
    andi    t0, s4, 3
    bnez    t0, b4_skip
    li      t0, 0x33334444
    sw      t0, 0(s4)
    li      t1, 0xBAD05555
    mv      s9, zero
    mv      s8, zero
    addi    s11, s1, %lo(b4_after)
    csrsi   0x803, 1
    sw      t1, 0(s4)
b4_after:
    csrw    0x803, zero
    lw      a0, 0(s4)
    j       b4_commit
b4_skip:
    mv      s9, zero
    mv      s8, zero
    li      a0, 0x534B4950              /* "SKIP" */
b4_commit:
    jal     ra, b_store                 /* [13..15], stage=5 */

    /* B5: Double-Free (2nd HFREE) LAST — pre-commit stage=6 BEFORE issuing 0x0005A50B! */
    addi    s6, zero, 6
    sw      s6, 8(s0)                   /* stage_reached = 6 (pre-Double-Free marker) */
    jal     ra, b_prep
    mv      a1, s4
    addi    s11, s1, %lo(b5_after)
    .word   0x0005A50B
    nop
    nop
b5_after:
    sw      a0, 0(a3)                   /* [16] b5_hfree2_res */
    sw      s9, 4(a3)                   /* [17] b5_trap_cnt */
    sw      s8, 8(a3)                   /* [18] b5_mcause */

    /* Cleanup & exit */
    csrw    mtvec, s2
    csrr    t0, mtvec
    sw      t0, 76(s0)                  /* [19] mtvec_restored */
    csrr    t0, 0x803
    sw      t0, 80(s0)                  /* [20] csr_803_final */
    sw      t6, 84(s0)                  /* [21] total_mtvec_cnt */
    sw      s10, 88(s0)                 /* [22] total_vec004_cnt */
    addi    s6, zero, 7
    sw      s6, 8(s0)                   /* stage_reached = 7 */
    addi    t0, zero, 1
    sw      t0, 92(s0)                  /* [23] complete = 1 */
    j       park_entry

b_prep:
    mv      a0, s5                      /* 0xDEADBEEF sentinel */
    mv      s9, zero
    mv      s8, zero
    ret

b_store:
    sw      a0, 0(a3)
    sw      s9, 4(a3)
    sw      s8, 8(a3)
    addi    a3, a3, 12
    addi    s6, s6, 1
    sw      s6, 8(s0)                   /* stage_reached++ */
    ret

sehtag_trap:
    addi    t6, t6, 1
    j       trap_common
trap_at_004:
    addi    s10, s10, 1
trap_common:
    csrw    0x803, zero
    addi    s9, s9, 1
    csrr    s8, mcause
    mv      ra, s11
    ret

    /* Exact 14 NOP pads to align park_entry at 0x1F0 (128 insts = 512 B, 0 zero-fill words) */
    .rept 14
    nop
    .endr

park_entry:
    jal     ra, park                    /* 0x1F0: 0x004000EF -> ra = entry + 0x1F4 */
park:
    j       .                           /* 0x1F4: 0x0000006F */
    j       .                           /* 0x1F8: 0x0000006F */
    j       .                           /* 0x1FC: 0x0000006F */
