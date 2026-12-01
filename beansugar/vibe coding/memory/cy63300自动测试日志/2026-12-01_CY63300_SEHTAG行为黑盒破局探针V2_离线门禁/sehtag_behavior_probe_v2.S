/* CY63300 SEHTAG Behavior Black-Box Breakthrough Probe V2
 * Exact 512 B (128 instructions) single-page silicon candidate, Gate 1 + Gate 2 ready.
 *
 * V2 Upgrades over V1:
 *   1. Hardcoded 0x004/0x000 violation vector catcher:
 *        0x000: auipc s1, 0
 *        0x004: csrr  t0, 0x803
 *        0x008: bnez  t0, trap_at_004   (catches jumps to 0x00000004 or 0x00000000 while 0x803==1!)
 *      Both `sehtag_trap` (mtvec) and `trap_at_004` immediately `csrw 0x803, zero` and recover
 *      via standard `mv ra, s11; ret (0x00008067)`.
 *   2. Reordered execution with stepping `stage_reached` marker:
 *        Stage 1: Prefill ALL 4 SRAM target slots via untagged s0 -> stage_reached = 1
 *        Stage 2: WRPLM -> B0 LW observe (non-gating) -> LDBNB -> WRTAG(1) -> stage_reached = 2
 *        Stage 3: Probe B1 (tagged in-bounds SW 4(s3)=0x2000F204) -> stage_reached = 3
 *        Stage 4: Probe B2 (tagged back-to-back OOB SW 16(s3) & 20(s3)) -> stage_reached = 4
 *        Stage 5: Probe A  (untagged SW 0(a4)=0x2000F180) -> stage_reached = 5
 *        Cleanup: WRTAG(0), restore mtvec, csr_803_final, complete = 1 -> park_entry (0x1F0)
 *   3. All target prefill/readbacks strictly use untagged s0 (avoiding ex.v:211 tagged LW bypass).
 *
 * Custom SEHTAG encodings (verified against Repo_Fanglongrui/rtl @ 189fff57):
 *   WRPLM(rs1=zero(0), rs2=s3(19), bit30=0) : 0x0130007B
 *   WRPLM(rs1=zero(0), rs2=a2(12), bit30=1) : 0x40C0007B
 *   LDBNB(rd=s3(19),   rs1=zero(0), bit30=0): 0x000009EB
 *   LDBNB(rd=s3(19),   rs1=zero(0), bit30=1): 0x400009EB
 *   WRTAG(rd=s3(19),   rs1=s3(19), bit20=1) : 0x001989DB
 *   WRTAG(rd=s3(19),   rs1=s3(19), bit20=0) : 0x000989DB
 *
 * Mailbox layout at 0x2000F000 (24 words = 96 B, s0 = 0x2000F000):
 *   [00] 0x00: magic            = 0x53454832 ("SEH2")
 *   [01] 0x04: version          = 2
 *   [02] 0x08: entry            = runtime s1
 *   [03] 0x0C: mtvec_installed  = s1 + %lo(sehtag_trap)
 *   [04] 0x10: stage_reached    = 1 -> 2 -> 3 -> 4 -> 5
 *   [05] 0x14: plm_lw_base      = lw 0x70000000 (observational only)
 *   [06] 0x18: plm_lw_bound     = lw 0x70000004 (observational only)
 *   [07] 0x1C: b1_mtvec_cnt
 *   [08] 0x20: b1_vec004_cnt
 *   [09] 0x24: b1_mcause
 *   [10] 0x28: b1_word_after    = lw 0x2000F204 (via untagged s0)
 *   [11] 0x2C: b2_mtvec_cnt
 *   [12] 0x30: b2_vec004_cnt
 *   [13] 0x34: b2_mcause
 *   [14] 0x38: b2_word0_after   = lw 0x2000F210 (via untagged s0)
 *   [15] 0x3C: b2_word1_after   = lw 0x2000F214 (via untagged s0)
 *   [16] 0x40: a_mtvec_cnt
 *   [17] 0x44: a_vec004_cnt
 *   [18] 0x48: a_mcause
 *   [19] 0x4C: a_slot_after     = lw 0x2000F180 (via untagged a4)
 *   [20] 0x50: mtvec_orig
 *   [21] 0x54: mtvec_restored
 *   [22] 0x58: csr_803_final
 *   [23] 0x5C: complete         = 1
 */

    .section .text
    .option norvc
    .globl _start
    .globl after_b1
    .globl after_b2
    .globl after_a
    .globl sehtag_trap
    .globl trap_at_004
    .globl trap_common
    .globl park_entry
    .globl park

_start:
    /* Entry & 0x004 hardcoded violation vector catcher */
    auipc   s1, 0                       /* 0x000: 97 04 00 00 (PIC base) */
    csrr    t0, 0x803                   /* 0x004: if violation jumped to 0x004/0x000, 0x803==1! */
    bnez    t0, trap_at_004             /* 0x008: divert to safe 0x004 catcher without clobbering s* */
    lui     s0, 0x2000f                 /* 0x00C: s0 = 0x2000F000 (untagged mailbox base) */
    sw      zero, 92(s0)                /* 0x010: immediately clear [23] complete */

    /* Stage 1: Init mailbox, install mtvec, prefill ALL 4 SRAM target slots */
    li      t0, 0x53454832              /* "SEH2" */
    sw      t0, 0(s0)                   /* [00] magic */
    addi    t0, zero, 2
    sw      t0, 4(s0)                   /* [01] version = 2 */
    sw      s1, 8(s0)                   /* [02] entry */

    csrr    s2, mtvec                   /* save mtvec_orig in s2 */
    addi    t0, s1, %lo(sehtag_trap)
    csrw    mtvec, t0
    csrr    t0, mtvec
    sw      t0, 12(s0)                  /* [03] mtvec_installed */

    li      t0, 0x11112222
    sw      t0, 0x204(s0)               /* Prefill B1 slot  0x2000F204 */
    li      t0, 0xCAFEBABE
    sw      t0, 0x210(s0)               /* Prefill B2 slot0 0x2000F210 */
    addi    t0, t0, 1                   /* 0xCAFEBABF */
    sw      t0, 0x214(s0)               /* Prefill B2 slot1 0x2000F214 */
    addi    a4, s0, 0x180               /* a4 = 0x2000F180 (untagged Probe A slot) */
    li      t0, 0x11223344
    sw      t0, 0(a4)                   /* Prefill Probe A  0x2000F180 */

    addi    s4, zero, 1
    sw      s4, 16(s0)                  /* [04] stage_reached = 1 */

    /* Stage 2: Registration chain WRPLM -> B0 LW observe -> LDBNB -> WRTAG(1) */
    addi    s3, s0, 0x200               /* s3 = 0x2000F200 (object base, 16 B) */
    addi    a2, s3, 15                  /* a2 = 0x2000F20F (object bound, inclusive) */
    .word   0x0130007B                  /* WRPLM(rs1=zero, rs2=s3, bit30=0) -> base */
    nop
    .word   0x40C0007B                  /* WRPLM(rs1=zero, rs2=a2, bit30=1) -> bound */
    nop
    lui     a3, 0x70000                 /* Probe B0: non-gating LW observation */
    lw      t0, 0(a3)
    sw      t0, 20(s0)                  /* [05] plm_lw_base */
    lw      t0, 4(a3)
    sw      t0, 24(s0)                  /* [06] plm_lw_bound */
    .word   0x000009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=0) */
    nop
    .word   0x400009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=1) */
    nop
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1) */
    nop
    addi    s4, s4, 1
    sw      s4, 16(s0)                  /* [04] stage_reached = 2 */

    /* Stage 3: Probe B1 — tagged in-bounds store 4(s3) = 0x2000F204 */
    addi    t6, zero, 0                 /* mtvec_cnt  = 0 */
    addi    s10, zero, 0                /* vec004_cnt = 0 */
    addi    s8, zero, 0                 /* mcause     = 0 */
    addi    s11, s1, %lo(after_b1)
    li      a5, 0x55667788
    csrsi   0x803, 1
    nop
    addi    zero, s3, 0                 /* Pre-warm ID stage id_reg1_raddr_o = s3 */
    sw      a5, 4(s3)                   /* Tagged in-bounds store -> expect allow */
after_b1:
    csrw    0x803, zero
    sw      t6, 28(s0)                  /* [07] b1_mtvec_cnt */
    sw      s10, 32(s0)                 /* [08] b1_vec004_cnt */
    sw      s8, 36(s0)                  /* [09] b1_mcause */
    lw      t0, 0x204(s0)               /* Read back via untagged s0 */
    sw      t0, 40(s0)                  /* [10] b1_word_after */
    addi    s4, s4, 1
    sw      s4, 16(s0)                  /* [04] stage_reached = 3 */

    /* Stage 4: Probe B2 — tagged back-to-back OOB stores 16(s3) & 20(s3) */
    addi    t6, zero, 0
    addi    s10, zero, 0
    addi    s8, zero, 0
    addi    s11, s1, %lo(after_b2)
    li      a5, 0xBAD0BEEF
    csrsi   0x803, 1
    nop
    addi    zero, s3, 0
    sw      a5, 16(s3)                  /* OOB slot0 (0x2000F210) */
    sw      a5, 20(s3)                  /* OOB slot1 (0x2000F214) */
after_b2:
    csrw    0x803, zero
    sw      t6, 44(s0)                  /* [11] b2_mtvec_cnt */
    sw      s10, 48(s0)                 /* [12] b2_vec004_cnt */
    sw      s8, 52(s0)                  /* [13] b2_mcause */
    lw      t0, 0x210(s0)               /* Read back via untagged s0 */
    sw      t0, 56(s0)                  /* [14] b2_word0_after */
    lw      t0, 0x214(s0)               /* Read back via untagged s0 */
    sw      t0, 60(s0)                  /* [15] b2_word1_after */
    addi    s4, s4, 1
    sw      s4, 16(s0)                  /* [04] stage_reached = 4 */

    /* Stage 5: Probe A — untagged store 0(a4) = 0x2000F180 */
    addi    t6, zero, 0
    addi    s10, zero, 0
    addi    s8, zero, 0
    addi    s11, s1, %lo(after_a)
    li      a5, 0xDEADBEEF
    csrsi   0x803, 1
    nop
    sw      a5, 0(a4)                   /* Untagged store -> expect trap */
after_a:
    csrw    0x803, zero
    sw      t6, 64(s0)                  /* [16] a_mtvec_cnt */
    sw      s10, 68(s0)                 /* [17] a_vec004_cnt */
    sw      s8, 72(s0)                  /* [18] a_mcause */
    lw      t0, 0(a4)                   /* Read back via untagged a4 */
    sw      t0, 76(s0)                  /* [19] a_slot_after */
    addi    s4, s4, 1
    sw      s4, 16(s0)                  /* [04] stage_reached = 5 */

    /* Cleanup & safe exit */
    .word   0x000989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=0) clear tag */
    sw      s2, 80(s0)                  /* [20] mtvec_orig */
    csrw    mtvec, s2
    csrr    t0, mtvec
    sw      t0, 84(s0)                  /* [21] mtvec_restored */
    csrr    t0, 0x803
    sw      t0, 88(s0)                  /* [22] csr_803_final */
    addi    t0, zero, 1
    sw      t0, 92(s0)                  /* [23] complete = 1 */
    j       park_entry

sehtag_trap:
    csrw    0x803, zero                 /* FIRST inst: disable checker */
    addi    t6, t6, 1                   /* mtvec_cnt++ */
    j       trap_common

trap_at_004:
    csrw    0x803, zero                 /* FIRST inst: disable checker */
    addi    s10, s10, 1                 /* vec004_cnt++ */
trap_common:
    nop
    csrr    s8, mcause
    mv      ra, s11                     /* Standard ret recovery (avoids unupdated mepc) */
    ret                                 /* 0x00008067 */

    .org    0x1F0
park_entry:
    jal     ra, park                    /* 0x1F0: 0x004000EF (ra = park = 0x1F4) */
park:
    j       .                           /* 0x1F4: 0x0000006F */
    j       .                           /* 0x1F8: 0x0000006F */
    j       .                           /* 0x1FC: 0x0000006F */
