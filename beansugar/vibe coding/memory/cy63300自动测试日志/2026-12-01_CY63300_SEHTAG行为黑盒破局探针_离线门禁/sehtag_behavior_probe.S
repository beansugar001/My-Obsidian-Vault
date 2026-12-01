/* CY63300 SEHTAG Behavior Black-Box Breakthrough Probe (Probe A + Probe B0/B1/B2)
 * Exact 512 B (128 instructions) single-page silicon candidate, Gate 1 + Gate 2 ready.
 *
 * Ironclad rules enforced:
 *   #1/#8: Tail 16 B (0x1F0..0x1FC) = jal ra, park (0x004000EF) + 3x j park (0x0000006F);
 *          all indirect returns use standard `ret` (0x00008067); 0 `tp/x4`;
 *          `_start` immediately clears mailbox[25] (`complete`) within first 3 insts.
 *   #2:    0 `mcycle` (0xB00).
 *   #3:    0 sub-word load/store (`sb/sh/lb/lh/lbu/lhu`).
 *   #4:    0x000: `auipc s1, 0` (97 04 00 00); all trap/recovery labels via `s1 + %lo(sym)`.
 *   #5/#6: Writes ONLY SRAM 0x2000F000..0x2000F2FF + PLM via WRPLM; 0 Flash/ROM writes.
 *
 * Custom SEHTAG encodings (verified against Repo_Fanglongrui/rtl @ 189fff57):
 *   WRPLM(rs1=zero(0), rs2=s3(19), bit30=0) : 0x0130007B  (write PLM[0].base  = 0x2000F200)
 *   WRPLM(rs1=zero(0), rs2=a2(12), bit30=1) : 0x40C0007B  (write PLM[0].bound = 0x2000F20F)
 *   LDBNB(rd=s3(19),   rs1=zero(0), bit30=0): 0x000009EB  (load base + bind bnb_index[s3])
 *   LDBNB(rd=s3(19),   rs1=zero(0), bit30=1): 0x400009EB  (load bound + entry_state=2'b11)
 *   WRTAG(rd=s3(19),   rs1=s3(19), bit20=1) : 0x001989DB  (set ext_tags[s3].ptr_tag=1; rs1==rd!)
 *   WRTAG(rd=s3(19),   rs1=s3(19), bit20=0) : 0x000989DB  (clear ext_tags[s3] & bnb_index[s3])
 *
 * Mailbox layout at 0x2000F000 (26 words = 104 B, s0 = 0x2000F000):
 *   [00] 0x00: magic             = 0x53454831 ("SEH1")
 *   [01] 0x04: version           = 1
 *   [02] 0x08: entry             = runtime s1 (0x00000000 / 0x00080000 / 0x00100000)
 *   [03] 0x0C: sram_sentinel_rb  = 0x11223344
 *   [04] 0x10: csr_plbr_init     = csrr 0x800
 *   [05] 0x14: csr_bnbsp_init    = csrr 0x801
 *   [06] 0x18: csr_803_init      = csrr 0x803
 *   [07] 0x1C: mtvec_orig
 *   [08] 0x20: mtvec_installed   = s1 + %lo(sehtag_trap)
 *   [09] 0x24: a_803_on          = csrr 0x803 while enabled in Probe A
 *   [10] 0x28: a_trap_cnt        = Probe A trap count
 *   [11] 0x2C: a_mcause          = Probe A mcause
 *   [12] 0x30: a_mepc            = Probe A mepc
 *   [13] 0x34: a_slot_after      = lw 0x2000F180 after Probe A
 *   [14] 0x38: plm_lw_base       = lw 0x70000000 (Probe B0 observational only)
 *   [15] 0x3C: plm_lw_bound      = lw 0x70000004 (Probe B0 observational only)
 *   [16] 0x40: b1_trap_cnt       = Probe B1 in-bounds trap count
 *   [17] 0x44: b1_mcause         = Probe B1 mcause
 *   [18] 0x48: b1_word_after     = lw 0x2000F204 after Probe B1 (via untagged s0!)
 *   [19] 0x4C: b2_trap_cnt       = Probe B2 back-to-back OOB trap count
 *   [20] 0x50: b2_mcause         = Probe B2 mcause
 *   [21] 0x54: b2_mepc           = Probe B2 mepc
 *   [22] 0x58: b2_word0_after    = lw 0x2000F210 after Probe B2 (via untagged s0!)
 *   [23] 0x5C: b2_word1_after    = lw 0x2000F214 after Probe B2 (via untagged s0!)
 *   [24] 0x60: mtvec_restored
 *   [25] 0x64: complete          = 1
 */

    .section .text
    .option norvc
    .globl _start
    .globl after_probe_a
    .globl after_probe_b1
    .globl after_probe_b2
    .globl sehtag_trap
    .globl park_entry
    .globl park

_start:
    /* 1. Initialization & CSR baseline */
    auipc   s1, 0                       /* 0x000: 97 04 00 00 (PIC base) */
    lui     s0, 0x2000f                 /* s0 = 0x2000F000 (untagged mailbox base) */
    sw      zero, 100(s0)               /* Immediately clear [25] complete */

    li      t0, 0x53454831              /* "SEH1" */
    sw      t0, 0(s0)                   /* [00] magic */
    addi    s4, zero, 1                 /* s4 = 1 (reused for version & complete) */
    sw      s4, 4(s0)                   /* [01] version */
    sw      s1, 8(s0)                   /* [02] entry */

    addi    a4, s0, 0x180               /* a4 = 0x2000F180 (untagged Probe A slot) */
    li      t0, 0x11223344
    sw      t0, 0(a4)                   /* Prefill Probe A slot & sentinel */
    lw      t1, 0(a4)
    sw      t1, 12(s0)                  /* [03] sram_sentinel_rb */

    csrr    t0, 0x800                   /* CSR_PLBR */
    sw      t0, 16(s0)                  /* [04] csr_plbr_init */
    csrr    t0, 0x801                   /* CSR_BNBSP */
    sw      t0, 20(s0)                  /* [05] csr_bnbsp_init */
    csrr    t0, 0x803                   /* CSR_SAFETY_CTRL */
    sw      t0, 24(s0)                  /* [06] csr_803_init */

    csrr    s2, mtvec
    sw      s2, 28(s0)                  /* [07] mtvec_orig */
    addi    t0, s1, %lo(sehtag_trap)
    csrw    mtvec, t0
    csrr    t0, mtvec
    sw      t0, 32(s0)                  /* [08] mtvec_installed */

    /* 2. Probe A: Zero-PLM untagged store hardware rejection */
    addi    t6, zero, 0                 /* trap_cnt = 0 */
    addi    s8, zero, 0                 /* mcause   = 0 */
    addi    s9, zero, 0                 /* mepc     = 0 */
    addi    s11, s1, %lo(after_probe_a)
    li      a5, 0xDEADBEEF
    csrsi   0x803, 1                    /* Enable hardware safety checker */
    nop
    nop
    csrr    t2, 0x803                   /* Read back CSR 0x803 while enabled */
    sw      a5, 0(a4)                   /* Untagged store to 0x2000F180 -> expect trap! */
    nop
after_probe_a:
    csrw    0x803, zero                 /* Guaranteed disable for both fallthrough & trap */
    sw      t2, 36(s0)                  /* [09] a_803_on */
    sw      t6, 40(s0)                  /* [10] a_trap_cnt */
    sw      s8, 44(s0)                  /* [11] a_mcause */
    sw      s9, 48(s0)                  /* [12] a_mepc */
    lw      t0, 0(a4)
    sw      t0, 52(s0)                  /* [13] a_slot_after */

    /* 3. Probe B setup + B0: WRPLM -> non-gating LW observe -> LDBNB -> WRTAG */
    addi    s3, s0, 0x200               /* s3 = 0x2000F200 (object base, 16 B) */
    addi    a2, s3, 15                  /* a2 = 0x2000F20F (object bound, inclusive) */
    .word   0x0130007B                  /* WRPLM(rs1=zero, rs2=s3, bit30=0) -> base */
    nop
    nop
    .word   0x40C0007B                  /* WRPLM(rs1=zero, rs2=a2, bit30=1) -> bound */
    nop
    nop
    lui     a3, 0x70000                 /* Probe B0: observe LW 0x70000000 (DO NOT GATE!) */
    lw      t0, 0(a3)
    sw      t0, 56(s0)                  /* [14] plm_lw_base */
    lw      t0, 4(a3)
    sw      t0, 60(s0)                  /* [15] plm_lw_bound */
    .word   0x000009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=0) */
    nop
    nop
    .word   0x400009EB                  /* LDBNB(rd=s3, rs1=zero, bit30=1) */
    nop
    nop
    .word   0x001989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=1) */
    nop
    nop

    /* 4. Probe B1: Tagged in-bounds store 4(s3) = 0x2000F204 */
    li      t0, 0x11112222
    sw      t0, 0x204(s0)               /* Prefill via untagged s0 */
    addi    t6, zero, 0
    addi    s8, zero, 0
    addi    s11, s1, %lo(after_probe_b1)
    li      a5, 0x55667788
    csrsi   0x803, 1
    nop
    addi    zero, s3, 0                 /* Pre-warm ID stage id_reg1_raddr_o = s3 */
    sw      a5, 4(s3)                   /* Tagged in-bounds store -> expect allow */
    nop
after_probe_b1:
    csrw    0x803, zero
    sw      t6, 64(s0)                  /* [16] b1_trap_cnt */
    sw      s8, 68(s0)                  /* [17] b1_mcause */
    lw      t0, 0x204(s0)               /* Read back via untagged s0 (avoid ex.v use_tcu_result!) */
    sw      t0, 72(s0)                  /* [18] b1_word_after */

    /* 5. Probe B2: Tagged back-to-back OOB stores 16(s3)=0x2000F210 & 20(s3)=0x2000F214 */
    li      t0, 0xCAFEBABE
    sw      t0, 0x210(s0)               /* Prefill slot0 via untagged s0 */
    addi    t0, t0, 1                   /* 0xCAFEBABF */
    sw      t0, 0x214(s0)               /* Prefill slot1 via untagged s0 */
    addi    t6, zero, 0
    addi    s8, zero, 0
    addi    s9, zero, 0
    addi    s11, s1, %lo(after_probe_b2)
    li      a5, 0xBAD0BEEF
    csrsi   0x803, 1
    nop
    addi    zero, s3, 0                 /* Pre-warm ID stage id_reg1_raddr_o = s3 */
    sw      a5, 16(s3)                  /* OOB slot0 (0x2000F210) */
    sw      a5, 20(s3)                  /* OOB slot1 (0x2000F214, catches 1-cycle registered bnbcache) */
    nop
after_probe_b2:
    csrw    0x803, zero
    sw      t6, 76(s0)                  /* [19] b2_trap_cnt */
    sw      s8, 80(s0)                  /* [20] b2_mcause */
    sw      s9, 84(s0)                  /* [21] b2_mepc */
    lw      t0, 0x210(s0)               /* Read back via untagged s0 */
    sw      t0, 88(s0)                  /* [22] b2_word0_after */
    lw      t0, 0x214(s0)               /* Read back via untagged s0 */
    sw      t0, 92(s0)                  /* [23] b2_word1_after */

    /* 6. Cleanup & safe exit */
    .word   0x000989DB                  /* WRTAG(rd=s3, rs1=s3, bit20=0) clear tag & bnb_index */
    csrw    mtvec, s2
    csrr    t0, mtvec
    sw      t0, 96(s0)                  /* [24] mtvec_restored */
    sw      s4, 100(s0)                 /* [25] complete = 1 */
    j       park_entry

sehtag_trap:
    csrw    0x803, zero                 /* FIRST inst: disable checker to prevent re-entrant trap! */
    nop
    addi    t6, t6, 1                   /* trap_cnt++ */
    csrr    s8, mcause
    csrr    s9, mepc
    mv      ra, s11                     /* Standard ret recovery (avoids ex.v unupdated mepc) */
    ret                                 /* 0x00008067 */

    .org    0x1F0
park_entry:
    jal     ra, park                    /* 0x1F0: 0x004000EF (ra = park = 0x1F4) */
park:
    j       .                           /* 0x1F4: 0x0000006F */
    j       .                           /* 0x1F8: 0x0000006F */
    j       .                           /* 0x1FC: 0x0000006F */
