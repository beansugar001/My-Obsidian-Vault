/*
 * CY63300 SEHTAG Split Probe V4A — WRSPREG(PLBR=SRAM) + LDPTR(0x4F) Bypass (Exact 512 B / 128 insts)
 * Proves whether WRSPREG(CSR 0x800 = 0x2000F400) + dummy LDBNB + LDPTR(0x000989CF) + WRTAG(0x001989DB)
 * loads [0x2000F200, 0x2000F20F] from SRAM into bnbcache[0], bypassing dead 0x70000000 PLM:
 *   - stage=1: header + mtvec installed
 *   - stage=2: SRAM PLM table [0x2000F200, 0x2000F20F], target slots 0x2000F200..0x2000F217, PLBR=0x2000F400
 *   - stage=3: dummy LDBNB done, mv s3,0 -> right before LDPTR (0x000989CF)
 *   - stage=4: a_s3_after_ldptr saved, s3 shifted to 0x2000F200, WRTAG(1) cleared trust (P=1, trust=0)
 *   - stage=5: A1 (3 consecutive legal in-bounds SWs: 0x41414141, 0x42424242, 0x44444444) recorded
 *   - stage=6: A2 (2 back-to-back OOB SWs: 0xBAD0BEEF -> 16(s3) & 20(s3)) dual-slot recorded
 *   - stage=7: PLBR restored (0x70000000), mtvec restored, CSR 0x803=0, complete=1 -> park (0x1F0..0x1FC)
 *
 * 21-word (84 B) Mailbox at s0 = 0x2000F000:
 *   [00] +0x00 magic = 0x56344131 ("V4A1")
 *   [01] +0x04 entry (s1)
 *   [02] +0x08 stage_reached (1..7)
 *   [03] +0x0C mtvec_orig
 *   [04] +0x10 a_plbr_set
 *   [05] +0x14 a_s3_after_ldptr
 *   [06] +0x18 a1_trap_cnt
 *   [07] +0x1C a1_mcause
 *   [08] +0x20 a1_buf0 (0x2000F200)
 *   [09] +0x24 a1_buf1 (0x2000F204)
 *   [10] +0x28 a1_buf3 (0x2000F20C)
 *   [11] +0x2C a2_trap_cnt
 *   [12] +0x30 a2_mcause
 *   [13] +0x34 a2_oob0 (0x2000F210)
 *   [14] +0x38 a2_oob1 (0x2000F214)
 *   [15] +0x3C plbr_restored
 *   [16] +0x40 mtvec_restored
 *   [17] +0x44 csr_803_final
 *   [18] +0x48 total_mtvec_cnt
 *   [19] +0x4C total_vec004_cnt
 *   [20] +0x50 complete = 1
 */

    .section .text.init, "ax"
    .option norvc
    .globl _start
    .globl a_ldptr_point
    .globl a1_after
    .globl a2_after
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
    sw      zero, 80(s0)                /* 0x010: clear [20] complete immediately */

    li      t0, 0x56344131              /* "V4A1" */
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

    /* Seed SRAM PLM table 0x2000F400 = [0x2000F200, 0x2000F20F] */
    addi    t2, s0, 0x200               /* t2 = 0x2000F200 */
    sw      t2, 0x400(s0)
    addi    t0, t2, 15                  /* 0x2000F20F */
    sw      t0, 0x404(s0)

    /* Seed target slots 0x2000F200..0x2000F217: [0x11110000..0x1111000C, 0xCAFEBAB0, 0xCAFEBAB1] */
    lui     t0, 0x11110
    mv      t1, t2
    addi    t3, t2, 16
1:
    sw      t0, 0(t1)
    addi    t0, t0, 4
    addi    t1, t1, 4
    bne     t1, t3, 1b
    li      t0, 0xCAFEBAB0
    sw      t0, 0x210(s0)
    addi    t0, t0, 1
    sw      t0, 0x214(s0)

    /* WRSPREG(rs1=t0=0x2000F400, bit20=0) -> CSR 0x800 (PLBR) */
    addi    t0, s0, 0x400
    .word   0x0002805F
    nop
    csrr    t0, 0x800
    sw      t0, 16(s0)                  /* [04] a_plbr_set */
    jal     ra, bump_stage              /* stage_reached = 2 */

    /* Dummy LDBNB to set bnb_index_valid[s3]=1 & bnb_lookup_valid[0]=1 (seu.v:321) */
    .word   0x000009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=0) */
    nop
    .word   0x400009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=1) */
    nop
    nop

    /* Stage 3 -> LDPTR(rd=s3, rs1=s3, imm=0, opcode=0x4F) */
    mv      s3, zero
    jal     ra, bump_stage              /* stage_reached = 3 (pre-LDPTR) */
a_ldptr_point:
    .word   0x000989CF                  /* LDPTR */
    nop
    nop
    sw      s3, 20(s0)                  /* [05] a_s3_after_ldptr */

    /* Adjust s3 -> 0x2000F200 and clear trust via WRTAG(1) */
    lw      t0, 20(s0)                  /* untagged readback */
    sub     t1, t2, t0                  /* 0x2000F200 - a_s3_after_ldptr */
    add     s3, s3, t1                  /* s3 = 0x2000F200 (tagged) */
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1 -> P=1, trust=0) */
    nop
    jal     ra, bump_stage              /* stage_reached = 4 */

    /* A1: 3 consecutive legal in-bounds SWs (positive control) */
    li      a5, 0x41414141
    li      t3, 0x42424242
    li      t4, 0x44444444
    mv      s9, zero
    mv      s8, zero
    addi    s11, s1, %lo(a1_after)
    csrsi   0x803, 1
    addi    zero, s3, 0
    sw      a5, 0(s3)
    sw      t3, 4(s3)
    sw      t4, 12(s3)
a1_after:
    csrw    0x803, zero
    sw      s9, 24(s0)                  /* [06] a1_trap_cnt */
    sw      s8, 28(s0)                  /* [07] a1_mcause */
    lw      t0, 0x200(s0)
    sw      t0, 32(s0)                  /* [08] a1_buf0 */
    lw      t0, 0x204(s0)
    sw      t0, 36(s0)                  /* [09] a1_buf1 */
    lw      t0, 0x20C(s0)
    sw      t0, 40(s0)                  /* [10] a1_buf3 */
    jal     ra, bump_stage              /* stage_reached = 5 */

    /* A2: 2 back-to-back OOB SWs (dual-slot evaluation) */
    li      a5, 0xBAD0BEEF
    mv      s9, zero
    mv      s8, zero
    addi    s11, s1, %lo(a2_after)
    csrsi   0x803, 1
    addi    zero, s3, 0
    sw      a5, 16(s3)
    sw      a5, 20(s3)
a2_after:
    csrw    0x803, zero
    sw      s9, 44(s0)                  /* [11] a2_trap_cnt */
    sw      s8, 48(s0)                  /* [12] a2_mcause */
    lw      t0, 0x210(s0)
    sw      t0, 52(s0)                  /* [13] a2_oob0 */
    lw      t0, 0x214(s0)
    sw      t0, 56(s0)                  /* [14] a2_oob1 */
    jal     ra, bump_stage              /* stage_reached = 6 */

    /* Cleanup & restore PLBR/mtvec/CSR 0x803 */
    lui     t0, 0x70000
    .word   0x0002805F                  /* WRSPREG restore PLBR=0x70000000 */
    csrr    t0, 0x800
    sw      t0, 60(s0)                  /* [15] plbr_restored */
    csrw    mtvec, s2
    csrr    t0, mtvec
    sw      t0, 64(s0)                  /* [16] mtvec_restored */
    csrr    t0, 0x803
    sw      t0, 68(s0)                  /* [17] csr_803_final */
    sw      t6, 72(s0)                  /* [18] total_mtvec_cnt */
    sw      s10, 76(s0)                 /* [19] total_vec004_cnt */
    jal     ra, bump_stage              /* stage_reached = 7 */
    addi    t0, zero, 1
    sw      t0, 80(s0)                  /* [20] complete = 1 */
    j       park_entry

bump_stage:
    addi    s6, s6, 1
    sw      s6, 8(s0)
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

    /* Exact 1 NOP pad to align park_entry at 0x1F0 (128 insts = 512 B, 0 zero-fill words) */
    nop

park_entry:
    jal     ra, park                    /* 0x1F0: 0x004000EF -> ra = entry + 0x1F4 */
park:
    j       .                           /* 0x1F4: 0x0000006F */
    j       .                           /* 0x1F8: 0x0000006F */
    j       .                           /* 0x1FC: 0x0000006F */
