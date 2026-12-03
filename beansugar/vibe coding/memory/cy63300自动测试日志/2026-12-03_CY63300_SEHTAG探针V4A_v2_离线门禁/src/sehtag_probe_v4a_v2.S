/*
 * CY63300 SEHTAG Probe V4A-v2 — Dual-Descriptor LDPTR Breakthrough (Exact 512 B / 128 words)
 * Tests BOTH SRAM descriptor (P1: 0x2000F300) and Flash descriptor (P2: 0x000001E0) in one 512 B page,
 * covering both direct-addressing and 0x10000000-aliased-Flash LDPTR bus models:
 *   - 0x1E0..0x1E7: Whitelisted .rodata Flash pointer descriptor {0x2000F200, 0x00000000} (unreachable)
 *   - 0x1E8..0x1EC: 2x NOP padding
 *   - 0x1F0..0x1FC: park_entry (0x004000EF) + 3x park (0x0000006F)
 *
 * 31-word (124 B) Mailbox at s0 = 0x2000F000:
 *   [00] +0x00 magic = 0x56344132 ("V4A2")
 *   [01] +0x04 entry (s1)
 *   [02] +0x08 stage_reached (1=header, 2=pre-P1 LDPTR, 3=pre-P2 LDPTR/P1-done, 4=cleanup/complete)
 *   [03] +0x0C mtvec_orig
 *   [04] +0x10 plbr_set (0x2000F400)
 *   [05..15] +0x14..+0x3C P1 (SRAM desc 0x2000F300):
 *     [05] p1_s3_after_ldptr, [06] p1_a1_trap_cnt, [07] p1_a1_mcause,
 *     [08] p1_a2_trap_cnt,    [09] p1_a2_mcause,
 *     [10] p1_a1_buf0, [11] p1_a1_buf1, [12] p1_a1_buf2, [13] p1_a1_buf3,
 *     [14] p1_a2_oob0, [15] p1_a2_oob1
 *   [16..26] +0x40..+0x68 P2 (Flash desc 0x000001E0):
 *     [16] p2_s3_after_ldptr, [17] p2_a1_trap_cnt, [18] p2_a1_mcause,
 *     [19] p2_a2_trap_cnt,    [20] p2_a2_mcause,
 *     [21] p2_a1_buf0, [22] p2_a1_buf1, [23] p2_a1_buf2, [24] p2_a1_buf3,
 *     [25] p2_a2_oob0, [26] p2_a2_oob1
 *   [27] +0x6C plbr_restored (0x70000000)
 *   [28] +0x70 total_mtvec_cnt
 *   [29] +0x74 total_vec004_cnt
 *   [30] +0x78 complete = 1
 */

    .section .text.init, "ax"
    .option norvc
    .globl _start
    .globl test_body
    .globl ldptr_point
    .globl sub_a1_after
    .globl sub_a2_after
    .globl cleanup
    .globl sehtag_trap
    .globl trap_at_004
    .globl trap_common
    .globl flash_desc_1e0
    .globl park_entry
    .globl park

_start:
    /* Ironclad #4 & #9: PIC base + 0x004 hardcoded violation catcher */
    auipc   s1, 0                       /* 0x000: 0x00000497 */
    csrr    t0, 0x803                   /* 0x004: 0x803022F3 */
    bnez    t0, trap_at_004             /* 0x008 */
    lui     s0, 0x2000f                 /* 0x00C: s0 = 0x2000F000 */
    sw      zero, 120(s0)               /* 0x010: clear [30] complete immediately */

    li      t0, 0x56344132              /* "V4A2" */
    sw      t0, 0(s0)                   /* [00] magic */
    sw      s1, 4(s0)                   /* [01] entry */
    addi    s6, zero, 1
    sw      s6, 8(s0)                   /* [02] stage_reached = 1 */
    addi    t0, s1, %lo(sehtag_trap)
    csrrw   s2, mtvec, t0               /* save mtvec_orig -> s2 & install sehtag_trap */
    sw      s2, 12(s0)                  /* [03] mtvec_orig */
    mv      t6, zero                    /* total_mtvec_cnt */
    mv      s10, zero                   /* total_vec004_cnt */

    /* Seed SRAM PLM [0x2000F400..0x2000F407] = [0x2000F200, 0x2000F20F],
     * WRSPREG(PLBR=0x2000F400), SRAM desc [0x2000F300..0x2000F307] = [0x2000F200, 0],
     * and dummy LDBNB(rd=s3, rs1=zero) to assert ptr_valid_i = 1. */
    addi    s4, s0, 0x200               /* s4 = 0x2000F200 */
    sw      s4, 0x400(s0)               /* PLM base  = 0x2000F200 */
    addi    t0, s4, 15
    sw      t0, 0x404(s0)               /* PLM bound = 0x2000F20F */
    addi    t0, s0, 0x400
    .word   0x0002805F                  /* WRSPREG(rs1=t0, bit20=0 -> CSR_PLBR) */
    sw      s4, 0x300(s0)               /* SRAM desc ptr_value = 0x2000F200 (also WRSPREG spacing) */
    csrr    t0, 0x800
    sw      t0, 16(s0)                  /* [04] plbr_set */
    .word   0x000009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=0) */
    sw      zero, 0x304(s0)             /* SRAM desc ptr_id = 0 (also LDBNB spacing) */
    .word   0x400009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=1) */

    /* P1 parameters: SRAM descriptor at 0x2000F300 */
    addi    a0, s0, 0x300               /* desc_addr = 0x2000F300 */
    lui     a1, 0x11110                 /* buf init base = 0x11110000 */
    li      a2, 0xCAFEBAB0              /* oob0 init */
    li      a3, 0x41414141              /* A1 write w0 */
    li      a4, 0xBAD0BEEF              /* A2 OOB poison */
    addi    s5, s0, 20                  /* P1 mailbox block [05..15] */
    li      t5, 0x01010101              /* A1 step (w1=+1, w3=+3) */

test_body:
    /* Seed target slots 0x2000F200..0x2000F217 */
    mv      t1, s4
    addi    t2, s4, 16
1:
    sw      a1, 0(t1)
    addi    a1, a1, 4
    addi    t1, t1, 4
    bne     t1, t2, 1b
    sw      a2, 16(s4)
    addi    a2, a2, 1
    sw      a2, 20(s4)

    /* Load descriptor address -> s3, bump stage (2=pre-P1, 3=pre-P2), run LDPTR + wait loop */
    mv      s3, a0
    addi    s6, s6, 1
    sw      s6, 8(s0)
ldptr_point:
    .word   0x000989CF                  /* LDPTR s3, 0(s3) */
    addi    t0, zero, 16
2:
    addi    t0, t0, -1
    bnez    t0, 2b
    sw      s3, 0(s5)                   /* pX_s3_after_ldptr */

    /* Shift tagged s3 -> 0x2000F200 using untagged readback, then WRTAG(1) -> P=1, trust=0 */
    lw      t0, 0(s5)
    sub     t1, s4, t0
    add     s3, s3, t1
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1) */

    /* A1: 3 consecutive legal in-bounds SWs (0, 4, 12) */
    add     t3, a3, t5
    add     t4, t3, t5
    add     t4, t4, t5
    mv      s9, zero
    mv      s8, zero
    addi    ra, s1, %lo(sub_a1_after)
    csrsi   0x803, 1
    addi    zero, s3, 0
    sw      a3, 0(s3)
    sw      t3, 4(s3)
    sw      t4, 12(s3)
sub_a1_after:
    csrw    0x803, zero
    sw      s9, 4(s5)                   /* pX_a1_trap_cnt */
    sw      s8, 8(s5)                   /* pX_a1_mcause */

    /* A2: 2 back-to-back OOB SWs (16, 20) */
    mv      s9, zero
    mv      s8, zero
    addi    ra, s1, %lo(sub_a2_after)
    csrsi   0x803, 1
    addi    zero, s3, 0
    sw      a4, 16(s3)
    sw      a4, 20(s3)
sub_a2_after:
    csrw    0x803, zero
    sw      s9, 12(s5)                  /* pX_a2_trap_cnt */
    sw      s8, 16(s5)                  /* pX_a2_mcause */

    /* Copy 6 target SRAM words (buf0..buf3, oob0..oob1) into mailbox [20..40](s5) */
    mv      t1, s4
    addi    t2, s4, 24
3:
    lw      t0, 0(t1)
    sw      t0, 20(s5)
    addi    t1, t1, 4
    addi    s5, s5, 4
    bne     t1, t2, 3b

    /* If a0 < 0x2000F000 (i.e. P2 = 0x1E0 just completed), jump to cleanup */
    blt     a0, s0, cleanup

    /* P2 parameters: Flash descriptor at fixed physical 0x000001E0 */
    addi    a0, zero, 0x1E0             /* desc_addr = 0x000001E0 */
    lui     a1, 0x22220                 /* buf init base = 0x22220000 */
    li      a2, 0xD00DBAB0              /* oob0 init */
    li      a3, 0x51515151              /* A1 write w0 */
    addi    a4, a4, 0x1EF               /* 0xBAD0BEEF + 0x1EF = 0xBAD0C0DE */
    addi    s5, s5, 20                  /* advance s5: s0+44 -> s0+64 (P2 block [16..26]) */
    j       test_body

cleanup:
    /* Restore PLBR=0x70000000, mtvec=mtvec_orig (CSR 0x803 already 0 from sub_a2_after) */
    lui     t0, 0x70000
    .word   0x0002805F                  /* WRSPREG restore PLBR=0x70000000 */
    csrr    t0, 0x800
    sw      t0, 108(s0)                 /* [27] plbr_restored */
    csrw    mtvec, s2
    sw      t6, 112(s0)                 /* [28] total_mtvec_cnt */
    sw      s10, 116(s0)                /* [29] total_vec004_cnt */
    addi    s6, s6, 1
    sw      s6, 8(s0)                   /* stage_reached = 4 */
    addi    t0, zero, 1
    sw      t0, 120(s0)                 /* [30] complete = 1 */
    j       park_entry

sehtag_trap:
    addi    t6, t6, 1
    j       trap_common
trap_at_004:
    addi    s10, s10, 1
trap_common:
    csrw    0x803, zero
    addi    s9, s9, 1
    csrr    s8, mcause
    ret

    /* Whitelisted .rodata Flash pointer descriptor at exact 0x1E0..0x1E7 (unreachable) */
    .org    0x1E0
flash_desc_1e0:
    .word   0x2000F200                  /* 0x1E0: ptr_value */
    .word   0x00000000                  /* 0x1E4: ptr_id = 0 */
    nop                                 /* 0x1E8 */
    nop                                 /* 0x1EC */

park_entry:
    jal     ra, park                    /* 0x1F0: 0x004000EF -> ra = entry + 0x1F4 */
park:
    j       .                           /* 0x1F4: 0x0000006F */
    j       .                           /* 0x1F8: 0x0000006F */
    j       .                           /* 0x1FC: 0x0000006F */
