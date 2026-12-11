/* CY63300 Memory Safety Item 3 — Silicon Image 1 (exact 512 B single page):
 * Unprotected deterministic bare-metal pool (vuln_tests.c L167-284):
 *   - Stage 0  : Normal baseline (alloc, legal write, callback -> target_normal, free)
 *   - Stage A1 : 3a Heap chunk overflow (24 B / 6-word write overwrites callback & tag -> hijack)
 *   - Stage A2 : 3b UAF (alloc b, write 0x22222222, free b, alloc c==b, dangling write 0x99999999)
 *   - Stage A3 : 3c Double Free (free d twice -> free_list bytes=16 (4 entries > 3) -> alias alloc a==b)
 *   - Physical mtvec trap_probe installed across A1-A3 and restored before park.
 *
 * All 8 CY63300 silicon ironclad rules enforced (exact 512 B = 128 insts).
 */

    .option norvc
    .option norelax
    .section .text
    .globl _start

_start:
    auipc s1, 0                     # 0x000: capture runtime entry base
    lui   s0, 0x2000f               # mailbox base = 0x2000F000
    sw    zero, 76(s0)              # [19] clear complete slot immediately

    # [00] magic="HP31" (0x48503331), [01] version=1, [02] entry
    li    t0, 0x48503331
    sw    t0, 0(s0)
    li    s11, 1                    # reusable constant 1
    sw    s11, 4(s0)
    sw    s1, 8(s0)

    # [03] ordinary SRAM sentinel @ 0x2000F180
    li    t0, 0x11223344
    sw    t0, 0x180(s0)
    lw    t1, 0x180(s0)
    sw    t1, 12(s0)

    # Pool base s3 = 0x2000F100, free_list base a5 = 0x2000F160, AUIPC targets
    addi  s3, s0, 0x100
    addi  a5, s3, 96
    addi  s5, s1, %lo(target_normal)
    addi  s6, s1, %lo(target_hijacked)

    # Save mtvec_orig & install physical trap_probe
    csrr  s2, mtvec
    sw    s2, 16(s0)                # [04] mtvec_orig
    addi  t0, s1, %lo(trap_probe)
    csrw  mtvec, t0
    nop
    csrr  t0, mtvec
    sw    t0, 20(s0)                # [05] mtvec_installed

    mv    s8, zero                  # base_normal_cnt
    mv    s9, zero                  # a3a_hijack_cnt
    mv    t6, zero                  # a_hw_trap_cnt
    mv    gp, zero                  # a_mcause

    # Inline pool init (3 chunks, callback=target_normal, tag=0xC0FFEE00+i, free_list=[0,1,2])
    mv    s10, a5
    mv    t0, zero
    mv    t1, s3
    li    t2, 3
    li    t3, 0xC0FFEE00            # exact 0xC0FFEE00 (lui 0xC0FFF + addi -512)
1:  sw    zero, 0(t1)
    sw    s5, 16(t1)                # callback = target_normal
    add   t4, t3, t0
    sw    t4, 20(t1)                # tag = 0xC0FFEE00 + i
    sw    t0, 0(s10)                # g_free_list[i] = i
    addi  s10, s10, 4
    addi  t0, t0, 1
    addi  t1, t1, 32
    bne   t0, t2, 1b

    # ------------------------------------------------------------------
    # Stage 0: Normal baseline (alloc -> legal write -> callback -> free)
    # ------------------------------------------------------------------
    jal   ra, demo_alloc            # a0=idx(2), a1=chunk_ptr
    li    a3, 0x33323130
    sw    a3, 0(a1)
    lw    t0, 16(a1)
    jalr  ra, t0, 0                 # legal indirect call -> target_normal
    jal   ra, demo_free             # free(2) -> free_count=3
    sw    s8, 24(s0)                # [06] base_normal_cnt == 1

    # ------------------------------------------------------------------
    # Stage A1 (3a): Unprotected 24 B (6-word) heap chunk overflow -> hijack
    # ------------------------------------------------------------------
    jal   ra, demo_alloc            # a0=idx(2), a1=chunk_ptr (word 0 already 0x33323130)
    lw    t0, 16(a1)
    lw    t1, 20(a1)
    sw    t0, 28(s0)                # [07] a3a_cb_before == entry + target_normal
    sw    t1, 32(s0)                # [08] a3a_tag_before == 0xC0FFEE02

    sw    a3, 4(a1)
    sw    a3, 8(a1)
    sw    a3, 12(a1)
    sw    s6, 16(a1)                # overflow +0x10 callback <- target_hijacked
    li    t1, 0x35343332
    sw    t1, 20(a1)                # overflow +0x14 tag <- 0x35343332

    lw    t0, 16(a1)
    lw    t1, 20(a1)
    sw    t0, 36(s0)                # [09] a3a_cb_after == entry + target_hijacked
    sw    t1, 40(s0)                # [10] a3a_tag_after == 0x35343332
    jalr  ra, t0, 0                 # hijacked indirect call -> target_hijacked
    sw    s9, 44(s0)                # [11] a3a_hijack_cnt == 1
    jal   ra, demo_free             # free(2) -> free_count=3

    # ------------------------------------------------------------------
    # Stage A2 (3b): UAF dangling write after LIFO realloc alias
    # ------------------------------------------------------------------
    jal   ra, demo_alloc            # bi=a0(2), ptr_b=a1
    mv    s4, a0
    mv    s7, a1
    li    t0, 0x22222222
    sw    t0, 0(s7)
    jal   ra, demo_free             # free(bi)
    jal   ra, demo_alloc            # ci=a0(2), ptr_c=a1 (LIFO => ci == bi)
    li    t0, 0x99999999
    sw    t0, 0(s7)                 # dangling write via old ptr b
    xor   t1, a0, s4
    seqz  t1, t1
    sw    t1, 48(s0)                # [12] a3b_uaf_same_chunk == 1
    lw    t2, 0(a1)                 # read via new owner c
    sw    t2, 52(s0)                # [13] a3b_realloc_word0 == 0x99999999

    # ------------------------------------------------------------------
    # Stage A3 (3c): Double Free on currently allocated chunk di=ci=2
    #   1st free -> free_count=3 (12 B); 2nd free -> free_count=4 (16 B > 12 B, corrupted!)
    #   2x alloc -> a_idx == b_idx == 2 (alias alloc!)
    # ------------------------------------------------------------------
    jal   ra, demo_free             # 1st free(di) -> 12 B
    mv    a0, s4
    jal   ra, demo_free             # 2nd free(di) -> 16 B (4 entries > HEAP_CHUNKS=3!)
    sub   t0, s10, a5
    sw    t0, 60(s0)                # [15] a3c_free_bytes_after_df == 16 (4 entries)
    jal   ra, demo_alloc            # a_idx=a0
    mv    s4, a0
    jal   ra, demo_alloc            # b_idx=a0
    xor   t1, a0, s4
    seqz  t1, t1
    sw    t1, 56(s0)                # [14] a3c_df_alias == 1

    # Restore mtvec, record traps, write [19] complete=1 LAST
    sw    t6, 64(s0)                # [16] a_hw_trap_cnt == 0
    sw    gp, 68(s0)                # [17] a_mcause == 0
    csrw  mtvec, s2
    nop
    csrr  t0, mtvec
    sw    t0, 72(s0)                # [18] mtvec_restored == mtvec_orig
    sw    s11, 76(s0)               # [19] complete == 1
    j     park_entry

demo_alloc:                         # returns a0=idx, a1=chunk_ptr
    addi  s10, s10, -4
    lw    a0, 0(s10)
    slli  a1, a0, 5
    add   a1, a1, s3
    ret

demo_free:                          # a0=idx (NO in_use check -> allows Double Free!)
    sw    a0, 0(s10)
    addi  s10, s10, 4
    ret

target_normal:
    addi  s8, s8, 1
    ret

target_hijacked:
    addi  s9, s9, 1
    ret

    .balign 4
trap_probe:
    addi  t6, t6, 1
    csrr  gp, mcause
    csrr  t5, mepc
    addi  t5, t5, 4
    csrw  mepc, t5
    mret

park_entry:
    jal   ra, park                  # 0x004000EF
park:
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
