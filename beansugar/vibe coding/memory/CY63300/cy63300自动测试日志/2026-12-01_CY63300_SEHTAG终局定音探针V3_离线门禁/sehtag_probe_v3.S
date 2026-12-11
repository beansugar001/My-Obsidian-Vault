/*
 * CY63300 SEHTAG Final-Verdict Probe V3 (Exact 512 B / 128 instructions)
 * Decisively separates H-R2 vs H-R1 on real CY63300 silicon in 1 cold boot:
 *   - Subtest A: WRPLM / LDBNB / WRTAG with full `nop; nop` spacing -> 2 back-to-back in-bounds SWs
 *                (tests H-R2: did missing `nop` drop `bound` in Item 1 Layer-4?)
 *   - Subtest B: WRSPREG (0x5F, bit20=0) redirects CSR 0x800 (PLBR) to SRAM 0x2000F400,
 *                observes whether WRPLM writes SRAM PLM, then seeds 0x2000F400..0x2000F404
 *                and tests whether LDBNB reads PLBR-redirected SRAM to allow 2 in-bounds SWs
 *   - Subtest C: Under restored PLBR=0x70000000, LDBNB + mv s3,0 + WRTAG(1):
 *                C1 pure read-only LW at 0x00000000 (x2) vs C2 pure read-only LW at 0x00000004 (x2).
 *                c1_trap_cnt==0 && c2_trap_cnt==1 (mcause=5) mathematically proves bnbcache loaded [0, 0]!
 *
 * Strict compliance with all 9 CY63300 silicon ironclad rules:
 *   - 0x000: auipc s1, 0 -> 0x004: csrr t0, 0x803 -> 0x008: bnez t0, trap_at_004
 *   - 0x00C: lui s0, 0x2000f -> 0x010: sw zero, 96(s0) (immediate clear of complete)
 *   - 0 sub-word load/store, 0 tp (x4), 0 mcycle (0xB00), only standard ret (0x00008067)
 *   - Custom whitelist: WRPLM (0x7B), LDBNB (0x6B), WRTAG (0x5B, rs1==rd==s3), WRSPREG (0x5F, bit20=0)
 *   - Writes ONLY SRAM 0x2000F000..0x2000F4FF and WRPLM (Subtest C is strictly read-only LW)
 *   - Exact 512 B with 0x1F0..0x1FC = jal ra, park (0x004000EF) + 3x 0x0000006F
 *
 * 25-word (100 B) Mailbox at s0 = 0x2000F000:
 *   [00] +0x00 magic = 0x53455633 ("SEV3")
 *   [01] +0x04 entry (s1)
 *   [02] +0x08 mtvec_orig
 *   [03] +0x0C plbr_orig (CSR 0x800)
 *   [04] +0x10 a_trap_cnt
 *   [05] +0x14 a_mcause
 *   [06] +0x18 a_buf0_after (0x2000F200)
 *   [07] +0x1C a_buf3_after (0x2000F20C)
 *   [08] +0x20 b_plbr_set
 *   [09] +0x24 b_sram_plm0_after_wrplm (0x2000F400)
 *   [10] +0x28 b_sram_plm1_after_wrplm (0x2000F404)
 *   [11] +0x2C b_trap_cnt
 *   [12] +0x30 b_mcause
 *   [13] +0x34 b_buf0_after (0x2000F200)
 *   [14] +0x38 b_buf3_after (0x2000F20C)
 *   [15] +0x3C plbr_restored
 *   [16] +0x40 c1_trap_cnt (read-only addr 0x00000000)
 *   [17] +0x44 c1_mcause
 *   [18] +0x48 c2_trap_cnt (read-only addr 0x00000004)
 *   [19] +0x4C c2_mcause
 *   [20] +0x50 total_mtvec_cnt
 *   [21] +0x54 total_vec004_cnt
 *   [22] +0x58 mtvec_restored
 *   [23] +0x5C csr_803_final
 *   [24] +0x60 complete = 1
 */

    .section .text.init, "ax"
    .option norvc
    .globl _start
    .globl do_wrplm
    .globl do_ldbnb
    .globl run_guarded
    .globl after_g
    .globl sehtag_trap
    .globl trap_at_004
    .globl trap_common
    .globl park_entry
    .globl park

_start:
    /* Ironclad #4 & #9: PIC base + 0x004 hardcoded violation catcher */
    auipc   s1, 0                       /* 0x000: 97 04 00 00 */
    csrr    t0, 0x803                   /* 0x004: if violation jumped to 0x004, 0x803==1 */
    bnez    t0, trap_at_004             /* 0x008: safe catcher without clobbering s* */
    lui     s0, 0x2000f                 /* 0x00C: s0 = 0x2000F000 (untagged mailbox base) */
    sw      zero, 96(s0)                /* 0x010: immediately clear [24] complete */

    /* Header, mtvec setup, PLBR snapshot */
    li      t0, 0x53455633              /* "SEV3" */
    sw      t0, 0(s0)                   /* [00] magic */
    sw      s1, 4(s0)                   /* [01] entry */
    csrr    s2, mtvec
    sw      s2, 8(s0)                   /* [02] mtvec_orig */
    addi    t0, s1, %lo(sehtag_trap)
    csrw    mtvec, t0
    csrr    s4, 0x800                   /* plbr_orig (expected 0x70000000) */
    sw      s4, 12(s0)                  /* [03] plbr_orig */

    mv      t6, zero                    /* total_mtvec_cnt */
    mv      s10, zero                   /* total_vec004_cnt */
    addi    s3, s0, 0x200               /* s3 = 0x2000F200 (object base, 16 B) */
    addi    a2, s3, 15                  /* a2 = 0x2000F20F (object bound, inclusive) */
    mv      a4, zero                    /* a4 = 0 -> Subtest A/B SW-pair mode */

    /* Subtest A: WRPLM/LDBNB/WRTAG with nop; nop spacing -> 2 back-to-back in-bounds SWs */
    jal     ra, do_wrplm
    lui     t0, 0x11110                 /* prefill buf0=0x11110000, buf3=0x1111000C */
    li      a5, 0x41414141
    li      t1, 0x44444444
    addi    a3, s0, 16                  /* [04..07] a_trap_cnt, a_mcause, a_buf0, a_buf3 */
    jal     ra, run_guarded

    /* Subtest B: Redirect CSR 0x800 (PLBR) to SRAM 0x2000F400 via WRSPREG (0x5F) */
    li      t0, 0xAAAAAAAA
    sw      t0, 0x400(s0)               /* sentinel SRAM PLM[0] */
    li      t0, 0xBBBBBBBB
    sw      t0, 0x404(s0)               /* sentinel SRAM PLM[1] */
    addi    t0, s0, 0x400               /* t0 = 0x2000F400 */
    .word   0x0002805F                  /* WRSPREG(rs1=t0, bit20=0) -> CSR_PLBR */
    nop
    csrr    t0, 0x800
    sw      t0, 32(s0)                  /* [08] b_plbr_set */

    jal     ra, do_wrplm                /* test whether WRPLM writes PLBR-pointed SRAM */
    lw      t0, 0x400(s0)
    sw      t0, 36(s0)                  /* [09] b_sram_plm0_after_wrplm */
    lw      t0, 0x404(s0)
    sw      t0, 40(s0)                  /* [10] b_sram_plm1_after_wrplm */

    /* Explicitly seed SRAM PLM[0..1] to isolate LDBNB read path from WRPLM */
    sw      s3, 0x400(s0)               /* 0x2000F200 */
    sw      a2, 0x404(s0)               /* 0x2000F20F */
    lui     t0, 0x22220                 /* prefill buf0=0x22220000, buf3=0x2222000C */
    li      a5, 0x51515151
    li      t1, 0x54545454
    addi    a3, s0, 44                  /* [11..14] b_trap_cnt, b_mcause, b_buf0, b_buf3 */
    jal     ra, run_guarded

    /* Restore PLBR = plbr_orig (0x70000000) */
    mv      t0, s4
    .word   0x0002805F                  /* WRSPREG(rs1=t0, bit20=0) -> CSR_PLBR */
    csrr    t0, 0x800
    sw      t0, 60(s0)                  /* [15] plbr_restored */

    /* Subtest C: Read-only mathematical falsification of bnbcache == [0x0, 0x0] */
    jal     ra, do_ldbnb                /* LDBNB under restored PLBR=0x70000000 */
    mv      s3, zero                    /* s3 = 0x00000000 (keeps bnb_index[s3]) */
    addi    a4, zero, 1                 /* a4 = 1 -> Subtest C pure read-only LW mode */
    addi    a3, s0, 64                  /* [16..17] c1_trap_cnt, c1_mcause */
    jal     ra, run_guarded             /* C1: WRTAG(1) then lw 0(s3) x2 (addr=0x0) */
    addi    s3, zero, 4                 /* s3 = 0x00000004 (keeps bnb_index[s3]) */
    jal     ra, run_guarded             /* C2: [18..19] WRTAG(1) then lw 0(s3) x2 (addr=0x4) */

    /* Cleanup & exit */
    .word   0x000989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=0) clear tag */
    sw      t6, 80(s0)                  /* [20] total_mtvec_cnt */
    sw      s10, 84(s0)                 /* [21] total_vec004_cnt */
    csrw    mtvec, s2
    csrr    t0, mtvec
    sw      t0, 88(s0)                  /* [22] mtvec_restored */
    csrr    t0, 0x803
    sw      t0, 92(s0)                  /* [23] csr_803_final */
    sw      a4, 96(s0)                  /* [24] complete = 1 (a4==1) */
    j       park_entry

do_wrplm:
    .word   0x0130007B                  /* WRPLM(rs1=zero, rs2=s3, bit30=0) -> base */
    nop
    nop
    .word   0x40C0007B                  /* WRPLM(rs1=zero, rs2=a2, bit30=1) -> bound */
    ret                                 /* ret flushes IF/ID (>=2 cycles spacing) */

do_ldbnb:
    .word   0x000009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=0) -> base */
    nop
    nop
    .word   0x400009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=1) -> bound */
    ret                                 /* ret flushes IF/ID (>=2 cycles spacing) */

run_guarded:
    mv      s7, ra
    bnez    a4, g_tag_only
    sw      t0, 0x200(s0)               /* prefill buf0 via untagged s0 */
    addi    t0, t0, 12
    sw      t0, 0x20C(s0)               /* prefill buf3 via untagged s0 */
    jal     ra, do_ldbnb
g_tag_only:
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1) */
    nop
    nop
    mv      s9, zero                    /* per-subtest trap_cnt */
    mv      s8, zero                    /* per-subtest mcause */
    addi    s11, s1, %lo(after_g)
    csrsi   0x803, 1
    bnez    a4, g_lw_pair
    addi    zero, s3, 0                 /* Pre-warm ID stage rs1=s3 */
    sw      a5, 0(s3)                   /* Legal head SW 0x2000F200 */
    sw      t1, 12(s3)                  /* Legal tail SW 0x2000F20C */
    j       after_g
g_lw_pair:
    addi    zero, s3, 0                 /* Pre-warm ID stage rs1=s3 */
    lw      t1, 0(s3)                   /* Pure read-only LW (0x0 or 0x4) */
    lw      t2, 0(s3)                   /* Second read-only LW samples 1-cyc bnbcache */
after_g:
    csrw    0x803, zero
    sw      s9, 0(a3)                   /* *_trap_cnt */
    sw      s8, 4(a3)                   /* *_mcause */
    addi    a3, a3, 8
    bnez    a4, g_done
    lw      t0, 0x200(s0)
    sw      t0, 0(a3)                   /* *_buf0_after */
    lw      t0, 0x20C(s0)
    sw      t0, 4(a3)                   /* *_buf3_after */
g_done:
    mv      ra, s7
    ret

sehtag_trap:
    addi    t6, t6, 1                   /* total_mtvec_cnt++ */
    j       trap_common
trap_at_004:
    addi    s10, s10, 1                 /* total_vec004_cnt++ */
trap_common:
    csrw    0x803, zero                 /* disable safety check before ret */
    addi    s9, s9, 1                   /* per-subtest trap_cnt++ */
    csrr    s8, mcause                  /* capture mcause (expect 5) */
    mv      ra, s11                     /* standard ret to after_g */
    ret

    /* Ironclad #8: exact 512 B page ending with jal ra, park (0x004000EF) + 3x 0x0000006F */
    .org    0x1F0
park_entry:
    jal     ra, park                    /* 0x1F0: 0x004000EF -> ra = entry + 0x1F4 */
park:
    j       .                           /* 0x1F4: 0x0000006F */
    j       .                           /* 0x1F8: 0x0000006F */
    j       .                           /* 0x1FC: 0x0000006F */
