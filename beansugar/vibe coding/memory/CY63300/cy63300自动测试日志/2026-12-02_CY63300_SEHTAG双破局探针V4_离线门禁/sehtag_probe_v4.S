/*
 * CY63300 SEHTAG Dual-Breakthrough Probe V4 (Sub-probe B: HAT 0x0B + Sub-probe A: WRSPREG+LDPTR 0x4F)
 * Preserves 100% of required observations without dropping or relaxing any assertion:
 *   - Sub-probe B (runs first, stage_reached = 2..5):
 *       HAT INIT wait loop (120 iters) -> B1 SET_HBR (0x0000550B) -> B2 HALLOC 256,1 (0x00C5950B) ->
 *       B3 1st HFREE (0x0005A50B) -> B4 2nd HFREE Double-Free (0x0005A50B) ->
 *       B5 range-guarded UAF test (0x20000000 <= addr < 0x2000F000 && aligned, else "SKIP" 0x534B4950)
 *   - Sub-probe A (stage_reached = 6..8):
 *       SRAM PLM table 0x2000F400=[0x2000F200, 0x2000F20F], target slots 0x2000F200..0x2000F217 ->
 *       WRSPREG(PLBR=0x2000F400, 0x0002805F) -> dummy LDBNB (0x000009EB/0x400009EB) ->
 *       mv s3, zero -> stage=6 -> LDPTR (0x000989CF) -> adjust s3=0x2000F200 -> WRTAG(1, 0x001989DB) ->
 *       A1 (3 consecutive legal in-bounds SWs) -> stage=7 ->
 *       A2 (2 back-to-back OOB SWs, both slots recorded) -> stage=8 ->
 *       restore PLBR=0x70000000, mtvec=mtvec_orig, CSR 0x803=0 -> stage=9 -> complete=1 -> park
 *
 * 36-word (144 B) Mailbox at s0 = 0x2000F000:
 *   [00] +0x00 magic = 0x53455634 ("SEV4")
 *   [01] +0x04 entry (s1)
 *   [02] +0x08 stage_reached (1..9)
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
 *   [13] +0x34 b4_hfree2_res
 *   [14] +0x38 b4_trap_cnt
 *   [15] +0x3C b4_mcause
 *   [16] +0x40 b5_uaf_mem_after (0x534B4950 "SKIP" if skipped)
 *   [17] +0x44 b5_uaf_trap_cnt
 *   [18] +0x48 b5_uaf_mcause
 *   [19] +0x4C a_plbr_set
 *   [20] +0x50 a_s3_after_ldptr
 *   [21] +0x54 a1_trap_cnt
 *   [22] +0x58 a1_mcause
 *   [23] +0x5C a1_buf0
 *   [24] +0x60 a1_buf1
 *   [25] +0x64 a1_buf3
 *   [26] +0x68 a2_trap_cnt
 *   [27] +0x6C a2_mcause
 *   [28] +0x70 a2_oob0
 *   [29] +0x74 a2_oob1
 *   [30] +0x78 plbr_restored
 *   [31] +0x7C mtvec_restored
 *   [32] +0x80 csr_803_final
 *   [33] +0x84 total_mtvec_cnt
 *   [34] +0x88 total_vec004_cnt
 *   [35] +0x8C complete = 1
 */

    .section .text.init, "ax"
    .option norvc
    .globl _start
    .globl hat_wait
    .globl subprobe_b_start
    .globl b1_after
    .globl b2_after
    .globl b34_loop
    .globl b34_after
    .globl b5_start
    .globl b5_after
    .globl b5_skip
    .globl subprobe_a_start
    .globl a_ldptr_point
    .globl a1_after
    .globl a2_after
    .globl cleanup_start
    .globl b_prep
    .globl b_store
    .globl sehtag_trap
    .globl trap_at_004
    .globl trap_common
    .globl park_entry
    .globl park

_start:
    /* Ironclad #4 & #9: PIC base + 0x004 hardcoded violation catcher */
    auipc   s1, 0                       /* 0x000: 97 04 00 00 */
    csrr    t0, 0x803                   /* 0x004: violation catcher */
    bnez    t0, trap_at_004             /* 0x008 */
    lui     s0, 0x2000f                 /* 0x00C: s0 = 0x2000F000 */
    sw      zero, 140(s0)               /* 0x010: clear [35] complete immediately */

    li      t0, 0x53455634              /* "SEV4" */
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

    /* HAT INIT wait loop (~360+ cycles > 256-cycle INIT) */
hat_wait:
    addi    t0, zero, 120
1:
    addi    t0, t0, -1
    bnez    t0, 1b

    /* === Sub-probe B: HAT opcode=0x0B (stage_reached = 2..5) === */
subprobe_b_start:
    /* B1: SET_HBR (rd=a0, rs1=x0, rs2=x0, funct3=5, op=0x0B) */
    jal     ra, b_prep
    addi    s11, s1, %lo(b1_after)
    .word   0x0000550B
    nop
    nop
b1_after:
    jal     ra, b_store                 /* [04..06], stage=2 */

    /* B2: HALLOC (rd=a0, rs1=a1=256, rs2=a2=1, funct3=1, op=0x0B) */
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

    /* B3 & B4: 1st HFREE + 2nd HFREE (Double-Free) */
    mv      a1, s4
    addi    t3, zero, 2
b34_loop:
    jal     ra, b_prep
    addi    s11, s1, %lo(b34_after)
    .word   0x0005A50B
    nop
    nop
b34_after:
    jal     ra, b_store                 /* [10..12] B3 (stage=4), [13..15] B4 (stage=5) */
    addi    t3, t3, -1
    bnez    t3, b34_loop

    /* B5: Range-guarded UAF test (0x20000000 <= s4 < 0x2000F000 && aligned) */
b5_start:
    lui     t0, 0x20000
    bltu    s4, t0, b5_skip
    bgeu    s4, s0, b5_skip
    andi    t0, s4, 3
    bnez    t0, b5_skip
    li      t0, 0x33334444
    sw      t0, 0(s4)
    li      t1, 0xBAD05555
    mv      s9, zero
    mv      s8, zero
    addi    s11, s1, %lo(b5_after)
    csrsi   0x803, 1
    sw      t1, 0(s4)
b5_after:
    csrw    0x803, zero
    lw      a0, 0(s4)
    j       b5_commit
b5_skip:
    mv      s9, zero
    mv      s8, zero
    li      a0, 0x534B4950              /* "SKIP" */
b5_commit:
    sw      a0, 0(a3)                   /* [16] b5_uaf_mem_after */
    sw      s9, 4(a3)                   /* [17] b5_uaf_trap_cnt */
    sw      s8, 8(a3)                   /* [18] b5_uaf_mcause */

    /* === Sub-probe A: WRSPREG(PLBR=SRAM) + LDPTR(0x4F) (stage_reached = 6..8) === */
subprobe_a_start:
    /* Seed SRAM PLM table 0x2000F400=[0x2000F200, 0x2000F20F] */
    addi    t2, s0, 0x200               /* t2 = 0x2000F200 */
    sw      t2, 0x400(s0)
    addi    t0, t2, 15                  /* 0x2000F20F */
    sw      t0, 0x404(s0)

    /* Seed target slots 0x2000F200..0x2000F217 */
    lui     t0, 0x11110
    sw      t0, 0x200(s0)
    addi    t0, t0, 4
    sw      t0, 0x204(s0)
    addi    t0, t0, 4
    sw      t0, 0x208(s0)
    addi    t0, t0, 4
    sw      t0, 0x20C(s0)
    li      t0, 0xCAFEBAB0
    sw      t0, 0x210(s0)
    addi    t0, t0, 1
    sw      t0, 0x214(s0)

    /* WRSPREG(rs1=t0=0x2000F400, bit20=0) -> CSR 0x800 (PLBR) */
    addi    t0, s0, 0x400
    .word   0x0002805F
    nop
    csrr    t0, 0x800
    sw      t0, 76(s0)                  /* [19] a_plbr_set */

    /* Dummy LDBNB to set bnb_index_valid[s3]=1 & bnb_lookup_valid[0]=1 (seu.v:321) */
    .word   0x000009EB                  /* LDBNB(rd=s3, rs1=x0, bit30=0) */
    nop
    .word   0x400009EB                  /* LDBNB(rd=s3, rs1=x0, bit30=1) */
    nop
    nop

    /* Execute LDPTR(rd=s3, rs1=s3, imm=0, op=0x4F) */
    mv      s3, zero
    addi    s6, zero, 6
    sw      s6, 8(s0)                   /* [02] stage_reached = 6 */
a_ldptr_point:
    .word   0x000989CF                  /* LDPTR */
    nop
    nop
    sw      s3, 80(s0)                  /* [20] a_s3_after_ldptr */

    /* Shift tagged s3 -> 0x2000F200 and clear trust via WRTAG(1) */
    lw      t0, 80(s0)                  /* untagged readback of a_s3_after_ldptr */
    sub     t1, t2, t0                  /* t1 = 0x2000F200 - a_s3_after_ldptr */
    add     s3, s3, t1                  /* s3 = 0x2000F200 (tagged) */
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1 -> P=1, trust=0) */
    nop

    /* A1: 3 consecutive legal in-bounds SWs */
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
    sw      s9, 84(s0)                  /* [21] a1_trap_cnt */
    sw      s8, 88(s0)                  /* [22] a1_mcause */
    lw      t0, 0x200(s0)
    sw      t0, 92(s0)                  /* [23] a1_buf0 */
    lw      t0, 0x204(s0)
    sw      t0, 96(s0)                  /* [24] a1_buf1 */
    lw      t0, 0x20C(s0)
    sw      t0, 100(s0)                 /* [25] a1_buf3 */
    addi    s6, zero, 7
    sw      s6, 8(s0)                   /* [02] stage_reached = 7 */

    /* A2: 2 back-to-back OOB SWs */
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
    sw      s9, 104(s0)                 /* [26] a2_trap_cnt */
    sw      s8, 108(s0)                 /* [27] a2_mcause */
    lw      t0, 0x210(s0)
    sw      t0, 112(s0)                 /* [28] a2_oob0 */
    lw      t0, 0x214(s0)
    sw      t0, 116(s0)                 /* [29] a2_oob1 */
    addi    s6, zero, 8
    sw      s6, 8(s0)                   /* [02] stage_reached = 8 */

    /* === Cleanup & exit === */
cleanup_start:
    lui     t0, 0x70000
    .word   0x0002805F                  /* WRSPREG restore PLBR=0x70000000 */
    nop
    csrr    t0, 0x800
    sw      t0, 120(s0)                 /* [30] plbr_restored */
    csrw    mtvec, s2
    csrr    t0, mtvec
    sw      t0, 124(s0)                 /* [31] mtvec_restored */
    csrr    t0, 0x803
    sw      t0, 128(s0)                 /* [32] csr_803_final */
    sw      t6, 132(s0)                 /* [33] total_mtvec_cnt */
    sw      s10, 136(s0)                /* [34] total_vec004_cnt */
    addi    s6, zero, 9
    sw      s6, 8(s0)                   /* [02] stage_reached = 9 */
    addi    t0, zero, 1
    sw      t0, 140(s0)                 /* [35] complete = 1 */
    j       park_entry

    /* === Helpers & Trap Handlers === */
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

park_entry:
    jal     ra, park                    /* 0x004000EF -> ra = entry + park */
park:
    j       .                           /* 0x0000006F */
    j       .                           /* 0x0000006F */
    j       .                           /* 0x0000006F */
