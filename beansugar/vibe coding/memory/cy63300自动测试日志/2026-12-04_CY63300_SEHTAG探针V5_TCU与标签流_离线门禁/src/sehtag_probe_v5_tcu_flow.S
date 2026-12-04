/*
 * CY63300 SEHTAG Probe V5 — Pure-Hardware {P, T, SL} + TCU Pillars (Exact 512 B / 128 insts)
 * Zero software checks, zero dependence on dead 0x70000000 PLM, with full positive controls:
 *   - T1  : Untagged LW read-deny (P=0 -> same-cycle trap, reg_we_o=0, a5 stays 0xCAFE1111)
 *   - T2a : TCU ptr + ptr illegal (add a5, s3, s4 -> trap, a5 stays 0xCAFE2222)
 *   - T2b : TCU ptr - ptr LEGAL positive control (sub a5, s4, s3 -> 0 traps, a5 == 4)
 *   - T2c : TCU ptr * int illegal (mul a5, s3, a4 -> trap, a5 stays 0xCAFE3333)
 *   - T3a : SETRUST(0x5D) untrusted T=0 -> trusted T=1 deny (sw a4, 4(s3) -> trap, mem stays 0x11112222)
 *   - T3b : SETRUST(0x5D) trusted T=1 -> trusted T=1 ALLOW positive control (sw a5, 8(s3) -> 0 traps, mem == 0x55667788)
 *   - T4a : SETSL(0x55) high SL=2 -> low SL=0 deny (sw a6, 12(s3) -> trap, mem stays 0x33334444)
 *   - T4b : SETSL(0x55) low SL=0 -> low SL=0 ALLOW positive control (sw a7, 16(s3) -> 0 traps, mem == 0x778899AA)
 *
 * 31-word (124 B) Mailbox at s0 = 0x2000F000:
 *   [00] +0x00 magic = 0x56355443 ("V5TC")
 *   [01] +0x04 entry (s1)
 *   [02] +0x08 stage_reached (1=header, 2=T1, 3=T2a, 4=T2b, 5=T2c, 6=T3a, 7=T3b, 8=T4a, 9=T4b)
 *   [03] +0x0C mtvec_orig
 *   [04..06] T1  : trap_cnt, mcause, rd_after  (0xCAFE1111)
 *   [07..09] T2a : trap_cnt, mcause, rd_after  (0xCAFE2222)
 *   [10..12] T2b : trap_cnt, mcause, rd_after  (0x00000004)
 *   [13..15] T2c : trap_cnt, mcause, rd_after  (0xCAFE3333)
 *   [16..18] T3a : trap_cnt, mcause, mem_after (0x11112222)
 *   [19..21] T3b : trap_cnt, mcause, mem_after (0x55667788)
 *   [22..24] T4a : trap_cnt, mcause, mem_after (0x33334444)
 *   [25..27] T4b : trap_cnt, mcause, mem_after (0x778899AA)
 *   [28] +0x70 total_mtvec_cnt
 *   [29] +0x74 total_vec004_cnt
 *   [30] +0x78 complete = 1
 */

    .section .text.init, "ax"
    .option norvc
    .globl _start
    .globl arm_trap
    .globl rec_mem
    .globl rec_reg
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
    sw      zero, 120(s0)               /* 0x010: clear [30] complete immediately */

    li      t0, 0x56355443              /* "V5TC" */
    sw      t0, 0(s0)                   /* [00] magic */
    sw      s1, 4(s0)                   /* [01] entry */
    addi    s7, zero, 1
    sw      s7, 8(s0)                   /* [02] stage_reached = 1 */
    addi    t0, s1, %lo(sehtag_trap)
    csrrw   s2, mtvec, t0               /* save mtvec_orig -> s2 & install sehtag_trap */
    sw      s2, 12(s0)                  /* [03] mtvec_orig */
    mv      t6, zero                    /* total_mtvec_cnt */
    mv      s10, zero                   /* total_vec004_cnt */
    mv      s9, zero                    /* per-subtest trap_cnt */
    mv      s8, zero                    /* per-subtest mcause */
    addi    s5, s0, 16                  /* mailbox cursor -> [04] */
    addi    s6, s0, 0x200               /* untagged SRAM target base = 0x2000F200 */
    li      t2, 0x00001111              /* shared constant delta 0x1111 */
    li      t3, 0xCAFE2222              /* center sentinel: -t2=1111, +0=2222, +1=2223, +t2=3333 */

    /* === T1: Untagged LW read-deny (P=0) === */
    li      t0, 0xA5A55A5A
    sw      t0, 0(s6)                   /* SRAM[0x2000F200] = 0xA5A55A5A */
    mv      a4, s6                      /* untagged a4 = 0x2000F200 (P=0) */
    sub     a5, t3, t2                  /* a5 = 0xCAFE1111 */
    jal     ra, arm_trap
    lw      a5, 0(a4)                   /* MUST trap same-cycle, a5 stays 0xCAFE1111 */
    jal     ra, rec_reg                 /* [04..06], stage = 2 */

    /* === T2: TCU pointer arithmetic rules (T2a: ptr+ptr, T2b: ptr-ptr, T2c: ptr*int) === */
    .word   0x000009EB                  /* dummy LDBNB(rd=s3, rs1=zero, bit30=0) */
    addi    a4, zero, 3                 /* untagged integer a4 = 3 (also LDBNB spacing) */
    .word   0x400009EB                  /* dummy LDBNB(rd=s3, rs1=zero, bit30=1) */
    mv      s3, s6                      /* s3 = 0x2000F200 (also LDBNB spacing) */
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1 -> P=1, SL=0, T=0) */
    addi    t0, zero, 4                 /* offset 4 in reg (tinyriscv.v:1218 feeds reg2 to TCU) */
    add     s4, s3, t0                  /* TCU propagates P=1 -> s4 = s3 + 4 */

    /* T2a: ptr + ptr (illegal) */
    mv      a5, t3                      /* a5 = 0xCAFE2222 */
    jal     ra, arm_trap
    add     a5, s3, s4                  /* MUST trap, a5 stays 0xCAFE2222 */
    jal     ra, rec_reg                 /* [07..09], stage = 3 */

    /* T2b: ptr - ptr (LEGAL positive control) */
    addi    a5, t3, 1                   /* a5 = 0xCAFE2223 */
    jal     ra, arm_trap
    sub     a5, s4, s3                  /* MUST succeed, 0 traps, a5 == 4 */
    jal     ra, rec_reg                 /* [10..12], stage = 4 */

    /* T2c: ptr * int (illegal) */
    add     a5, t3, t2                  /* a5 = 0xCAFE3333 */
    jal     ra, arm_trap
    mul     a5, s3, a4                  /* MUST trap, a5 stays 0xCAFE3333 */
    jal     ra, rec_reg                 /* [13..15], stage = 5 */

    /* === T3: SETRUST(0x5D) trust-bit information flow (T3a: T=0->T=1 deny, T3b: T=1->T=1 allow) === */
    mv      s3, zero
    addi    t0, zero, 16                /* preload 16-cycle counter before LDPTR Hold_Id slot */
    .word   0x000989CF                  /* LDPTR(rd=s3, rs1=s3, imm=0) -> ext_tag=4'b1011 (P=1,SL=01,T=1) */
    nop                                 /* absorbed by LDPTR Hold_Id flush */
1:
    addi    t0, t0, -1
    bnez    t0, 1b
    sw      s3, 20(s6)                  /* scratch save at 0x2000F214 */
    lw      t0, 20(s6)                  /* untagged readback */
    sub     t1, s6, t0                  /* 0x2000F200 - s3 */
    add     s3, s3, t1                  /* s3 = 0x2000F200, preserves P=1, SL=01, T=1 */

    li      t0, 0x11112222
    sw      t0, 4(s6)                   /* SRAM[0x2000F204] = 0x11112222 */
    add     t0, t0, t2
    sw      t0, 8(s6)                   /* SRAM[0x2000F208] = 0x11113333 */
    addi    a3, s6, 4                   /* untagged mem readback cursor -> 0x2000F204 (a3 never tagged!) */
    li      a4, 0xBAD01111              /* untrusted data (T=0) */

    /* T3a: untrusted T=0 -> trusted target T=1 (deny, zero-commit) */
    jal     ra, arm_trap
    sw      a4, 4(s3)                   /* MUST trap same-cycle, mem stays 0x11112222 */
    jal     ra, rec_mem                 /* [16..18], stage = 6 */

    /* T3b: trusted T=1 -> trusted target T=1 (ALLOW positive control) */
    li      a5, 0x55667788
    .word   0x001007DD                  /* SETRUST(rd=a5(x15), bit20=1 -> P=0, SL=00, T=1) */
    jal     ra, arm_trap
    sw      a5, 8(s3)                   /* MUST succeed, 0 traps, mem == 0x55667788 */
    jal     ra, rec_mem                 /* [19..21], stage = 7 */

    /* === T4: SETSL(0x55) security-level flow (T4a: SL=2->SL=0 deny, T4b: SL=0->SL=0 allow) === */
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1 -> P=1, SL=00, T=0) */
    li      t0, 0x33334444
    sw      t0, 12(s6)                  /* SRAM[0x2000F20C] = 0x33334444 */
    add     t0, t0, t2
    sw      t0, 16(s6)                  /* SRAM[0x2000F210] = 0x33335555 */
    add     a6, a4, t2                  /* a6 = 0xBAD02222 */
    .word   0x00200855                  /* SETSL(rd=a6(x16), sl=2'b10 [HIGH]) */
    li      a7, 0x778899AA              /* a7 = 0x778899AA (SL=00 [LOW]) */

    /* T4a: high SL=2 -> low SL=0 (deny, zero-commit) */
    jal     ra, arm_trap
    sw      a6, 12(s3)                  /* MUST trap same-cycle, mem stays 0x33334444 */
    jal     ra, rec_mem                 /* [22..24], stage = 8 */

    /* T4b: low SL=0 -> low SL=0 (ALLOW positive control) */
    jal     ra, arm_trap
    sw      a7, 16(s3)                  /* MUST succeed, 0 traps, mem == 0x778899AA */
    jal     ra, rec_mem                 /* [25..27], stage = 9 */

    /* === Cleanup & Park === */
    csrw    mtvec, s2
    sw      t6, 112(s0)                 /* [28] total_mtvec_cnt */
    sw      s10, 116(s0)                /* [29] total_vec004_cnt */
    addi    t0, zero, 1
    sw      t0, 120(s0)                 /* [30] complete = 1 */
    j       park_entry

arm_trap:
    addi    s11, ra, 4                  /* recovery PC = instruction right after single test inst */
    csrsi   0x803, 1                    /* enable SEHTAG safety_check_en */
    ret

rec_mem:
    csrw    0x803, zero
    lw      a5, 0(a3)
    addi    a3, a3, 4
rec_reg:
    csrw    0x803, zero
    sw      s9, 0(s5)
    sw      s8, 4(s5)
    sw      a5, 8(s5)
    addi    s5, s5, 12
    mv      s9, zero
    mv      s8, zero
    addi    s7, s7, 1
    sw      s7, 8(s0)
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

    .org    0x1F0
park_entry:
    jal     ra, park                    /* 0x1F0: 0x004000EF -> ra = entry + 0x1F4 */
park:
    j       .                           /* 0x1F4: 0x0000006F */
    j       .                           /* 0x1F8: 0x0000006F */
    j       .                           /* 0x1FC: 0x0000006F */
