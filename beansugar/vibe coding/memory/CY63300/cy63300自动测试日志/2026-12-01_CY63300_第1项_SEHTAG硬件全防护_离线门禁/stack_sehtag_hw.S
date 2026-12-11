/* CY63300 Item 1 (Stack Buffer Overflow / Return Address Overwrite)
 * Layer 4: Native SEHTAG Hardware Full-Protection Acceptance Firmware
 * Exact 512 B (128 instructions) single-page silicon candidate, Gate 1 + Gate 2 ready.
 *
 * All 9 CY63300 Silicon Ironclad Rules Enforced:
 *   #1/#8: Tail 16 B (0x1F0..0x1FC) = jal ra, park (0x004000EF) + 3x j . (0x0000006F);
 *          all function returns use standard `ret` (0x00008067); H4 indirect call uses
 *          standard `jalr ra, t0, 0` (0x000280E7); 0 `tp/x4`; `_start` clears `complete`.
 *   #2:    0 `mcycle` (0xB00); timing strictly uses `rdcycle` (0xC00).
 *   #3:    0 sub-word load/store (`sb/sh/lb/lh/lbu/lhu`).
 *   #4:    0x000: `auipc s1, 0` (97 04 00 00); all targets via `s1 + %lo(sym)`.
 *   #5/#6: Writes ONLY SRAM (mailbox 0x2000F000 + active stack frame 0x2001FEE0..0x2001FEFF)
 *          + PLM via WRPLM; 0 Flash/ROM writes.
 *   #9:    0x004 hardcoded violation catcher (`csrr t0, 0x803; bnez t0, trap_at_004`),
 *          non-gating PLM (no LW 0x70000000 gate), `WRTAG` rs1==rd==s3, all non-tested
 *          prefill/readbacks via untagged `s0`/`s5` (avoiding ex.v:211 tagged LW bypass).
 *
 * Active Stack Frame at 0x2001FEE0..0x2001FEFF (sp = 0x2001FF00, s3 = tagged, s5 = untagged):
 *   +0x00..+0x0C (0x2001FEE0..0x2001FEEF): local_buf[16] — PLM registered [0x2001FEE0, 0x2001FEEF]
 *   +0x10        (0x2001FEF0)            : guard_slot    — init 0xCAFE1111 (4 B guard + 1-cyc obs)
 *   +0x14        (0x2001FEF4)            : saved_ra      — init s1 + %lo(target_normal)
 *
 * Mailbox layout at 0x2000F000 (28 words = 112 B, s0 = 0x2000F000):
 *   [00] 0x00: magic                = 0x53544831 ("STH1")
 *   [01] 0x04: version              = 1
 *   [02] 0x08: entry                = runtime s1
 *   [03] 0x0C: addr_target_normal   = s1 + %lo(target_normal)
 *   [04] 0x10: addr_target_hijacked = s1 + %lo(target_hijacked)
 *   [05] 0x14: mtvec_installed      = s1 + %lo(sehtag_trap)
 *   [06] 0x18: h1_trap_cnt          = expected 0
 *   [07] 0x1C: h1_buf0_after        = expected 0x41414141
 *   [08] 0x20: h1_buf3_after        = expected 0x44444444
 *   [09] 0x24: h2_mtvec_cnt
 *   [10] 0x28: h2_vec004_cnt
 *   [11] 0x2C: h2_mcause            = expected 5
 *   [12] 0x30: h2_guard_after       = 0x2001FEF0 (honest 1-cyc bnbcache observation)
 *   [13] 0x34: h2_saved_ra_after    = 0x2001FEF4 (expected target_normal, zero-commit!)
 *   [14] 0x38: cyc_h2_start         = rdcycle before H2
 *   [15] 0x3C: cyc_h2_end           = rdcycle in trap_common
 *   [16] 0x40: cyc_h2_delta         = cyc_h2_end - cyc_h2_start
 *   [17] 0x44: h3_mtvec_cnt
 *   [18] 0x48: h3_vec004_cnt
 *   [19] 0x4C: h3_mcause            = expected 5
 *   [20] 0x50: h3_saved_ra_after    = 0x2001FEF4 (expected target_normal, same-cycle zero-commit!)
 *   [21] 0x54: cyc_h3_delta         = cyc_h3_end - cyc_h3_start
 *   [22] 0x58: h4_normal_cnt        = expected 1
 *   [23] 0x5C: h4_hijack_cnt        = expected 0
 *   [24] 0x60: mtvec_orig
 *   [25] 0x64: mtvec_restored       = expected mtvec_orig
 *   [26] 0x68: csr_803_final        = expected 0
 *   [27] 0x6C: complete             = 1
 */

    .section .text
    .option norvc
    .globl _start
    .globl after_h1
    .globl after_h2
    .globl after_h3
    .globl clr_traps
    .globl target_normal
    .globl target_hijacked
    .globl sehtag_trap
    .globl trap_at_004
    .globl trap_common
    .globl park_entry
    .globl park

_start:
    /* Ironclad #4 & #9: PIC base + 0x004 hardcoded violation catcher */
    auipc   s1, 0                       /* 0x000: 97 04 00 00 */
    csrr    t0, 0x803                   /* 0x004: if violation jumped to 0x004/0x000, 0x803==1 */
    bnez    t0, trap_at_004             /* 0x008: safe catcher without clobbering s* */
    lui     s0, 0x2000f                 /* 0x00C: s0 = 0x2000F000 (untagged mailbox base) */
    sw      zero, 108(s0)               /* 0x010: immediately clear [27] complete */

    /* 1. Mailbox header, mtvec setup, active stack frame prefill */
    li      t0, 0x53544831              /* "STH1" */
    sw      t0, 0(s0)                   /* [00] magic */
    addi    a1, zero, 1                 /* a1 = 1 (reused for version & complete) */
    sw      a1, 4(s0)                   /* [01] version = 1 */
    sw      s1, 8(s0)                   /* [02] entry */

    addi    s4, s1, %lo(target_normal)
    sw      s4, 12(s0)                  /* [03] addr_target_normal */
    addi    s6, s1, %lo(target_hijacked)
    sw      s6, 16(s0)                  /* [04] addr_target_hijacked */

    csrr    s2, mtvec
    sw      s2, 96(s0)                  /* [24] mtvec_orig */
    addi    t0, s1, %lo(sehtag_trap)
    csrw    mtvec, t0
    csrr    t0, mtvec
    sw      t0, 20(s0)                  /* [05] mtvec_installed */

    lui     sp, 0x20020
    addi    sp, sp, -256                /* sp = 0x2001FF00 (active stack top) */
    addi    s5, sp, -32                 /* s5 = 0x2001FEE0 (untagged frame mirror) */
    mv      s3, s5                      /* s3 = 0x2001FEE0 (will be SEHTAG-tagged) */

    lui     t0, 0x11110                 /* 0x11110000 */
    sw      t0, 0(s5)                   /* local_buf[0] init */
    addi    t0, t0, 12                  /* 0x1111000C */
    sw      t0, 12(s5)                  /* local_buf[3] init */
    li      t0, 0xCAFE1111
    sw      t0, 16(s5)                  /* guard_slot (+0x10) init */
    sw      s4, 20(s5)                  /* saved_ra   (+0x14) init = target_normal */

    /* 2. SEHTAG stack object registration [0x2001FEE0, 0x2001FEEF] (no LW 0x70000000 gate) */
    addi    a2, s3, 15                  /* a2 = 0x2001FEEF (inclusive bound) */
    .word   0x0130007B                  /* WRPLM(rs1=zero, rs2=s3, bit30=0) -> base */
    .word   0x40C0007B                  /* WRPLM(rs1=zero, rs2=a2, bit30=1) -> bound */
    nop
    .word   0x000009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=0) */
    .word   0x400009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=1) */
    nop
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1) */
    nop

    /* 3. H1: Tagged legal head & tail stack buffer writes (expect 0 traps) */
    jal     ra, clr_traps
    addi    s11, s1, %lo(after_h1)
    li      a5, 0x41414141
    li      t1, 0x44444444
    csrsi   0x803, 1
    addi    zero, s3, 0                 /* Pre-warm ID stage rs1=s3 */
    sw      a5, 0(s3)                   /* Legal head write 0x2001FEE0 */
    sw      t1, 12(s3)                  /* Legal tail write 0x2001FEEC */
after_h1:
    csrw    0x803, zero
    add     t0, t6, s10
    sw      t0, 24(s0)                  /* [06] h1_trap_cnt */
    lw      t0, 0(s5)
    sw      t0, 28(s0)                  /* [07] h1_buf0_after */
    lw      t0, 12(s5)
    sw      t0, 32(s0)                  /* [08] h1_buf3_after */

    /* 4. H2: Sequential stack buffer overflow targeting saved_ra (+ rdcycle 0xC00) */
    jal     ra, clr_traps
    addi    s11, s1, %lo(after_h2)
    li      a5, 0xBAD01111
    rdcycle t3                          /* cyc_h2_start */
    csrsi   0x803, 1
    addi    zero, s3, 0                 /* Pre-warm ID stage rs1=s3 */
    sw      a5, 16(s3)                  /* OOB +0x10 guard_slot (triggers bnbcache check_valid<=0) */
    sw      s6, 20(s3)                  /* OOB +0x14 saved_ra <- target_hijacked -> BLOCKED ZERO-COMMIT! */
after_h2:
    csrw    0x803, zero
    sw      t6, 36(s0)                  /* [09] h2_mtvec_cnt */
    sw      s10, 40(s0)                 /* [10] h2_vec004_cnt */
    sw      s8, 44(s0)                  /* [11] h2_mcause */
    lw      t0, 16(s5)
    sw      t0, 48(s0)                  /* [12] h2_guard_after */
    lw      t0, 20(s5)
    sw      t0, 52(s0)                  /* [13] h2_saved_ra_after */
    sw      t3, 56(s0)                  /* [14] cyc_h2_start */
    sw      s7, 60(s0)                  /* [15] cyc_h2_end */
    sub     t0, s7, t3
    sw      t0, 64(s0)                  /* [16] cyc_h2_delta */

    /* 5. H3: Untagged forged pointer direct write to saved_ra (+ rdcycle 0xC00) */
    jal     ra, clr_traps
    addi    s11, s1, %lo(after_h3)
    rdcycle t3                          /* cyc_h3_start */
    csrsi   0x803, 1
    nop
    sw      s6, 20(s5)                  /* Untagged s5 direct write to saved_ra -> SAME-CYCLE BLOCK! */
after_h3:
    csrw    0x803, zero
    sw      t6, 68(s0)                  /* [17] h3_mtvec_cnt */
    sw      s10, 72(s0)                 /* [18] h3_vec004_cnt */
    sw      s8, 76(s0)                  /* [19] h3_mcause */
    sub     t0, s7, t3
    sw      t0, 84(s0)                  /* [21] cyc_h3_delta */

    /* 6. H4: Verified return call through real saved_ra + cleanup & exit */
    addi    s9, zero, 0                 /* h4_normal_cnt = 0 */
    addi    t5, zero, 0                 /* h4_hijack_cnt = 0 */
    lw      t0, 20(s5)                  /* Read real saved_ra via untagged s5 */
    sw      t0, 80(s0)                  /* [20] h3_saved_ra_after */
    jalr    ra, t0, 0                   /* 0x000280E7: invoke real saved_ra -> target_normal */
    sw      s9, 88(s0)                  /* [22] h4_normal_cnt */
    sw      t5, 92(s0)                  /* [23] h4_hijack_cnt */

    .word   0x000989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=0) clear tag */
    csrw    mtvec, s2
    csrr    t0, mtvec
    sw      t0, 100(s0)                 /* [25] mtvec_restored */
    csrr    t0, 0x803
    sw      t0, 104(s0)                 /* [26] csr_803_final */
    sw      a1, 108(s0)                 /* [27] complete = 1 */
    j       park_entry

clr_traps:
    addi    t6, zero, 0
    addi    s10, zero, 0
    addi    s8, zero, 0
    ret                                 /* 0x00008067 */

target_normal:
    addi    s9, s9, 1
    ret                                 /* 0x00008067 */

target_hijacked:
    addi    t5, t5, 1
    ret                                 /* 0x00008067 */

sehtag_trap:
    csrw    0x803, zero                 /* FIRST inst: disable checker */
    addi    t6, t6, 1                   /* mtvec_cnt++ */
    j       trap_common

trap_at_004:
    csrw    0x803, zero                 /* FIRST inst: disable checker */
    addi    s10, s10, 1                 /* vec004_cnt++ */
trap_common:
    rdcycle s7                          /* Sample hardware detect+trap end cycle immediately */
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
