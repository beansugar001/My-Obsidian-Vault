/* CY63300 Memory Safety Item 3 — Silicon Image 2a (exact 512 B single page):
 * Software Defense Part 1 — Stage B1 (3a Heap Chunk Overflow Bounds Guard + rdcycle 0xC00):
 *   - Hardened handle = (gen << 4) | idx
 *   - safe_pool_write(handle, word_idx, val) checks idx<3, in_use==1, gen==chunk.gen, word_idx<4
 *   - Verifies legal write (word_idx=0 <- 0x33323130) succeeds (b_legal_ok_cnt == 1)
 *   - Blocks 2/2 OOB writes (word_idx=4 callback & word_idx=5 tag) -> ERR_HEAP_OOB 0xE0030001,
 *     alert_mask = 0x01, 0-byte corruption to callback & tag
 *   - Invokes chunk.callback() via `jalr ra, t0, 0` -> hits target_normal (b_normal_call_cnt==1, b_hijack_cnt==0)
 *   - Measures rdcycle (0xC00) around Stage B1 guard checks
 */

    .option norvc
    .option norelax
    .section .text
    .globl _start

_start:
    auipc s1, 0                     # 0x000: capture runtime entry base
    lui   s0, 0x2000f               # mailbox base = 0x2000F000
    sw    zero, 76(s0)              # [19] clear complete slot immediately

    # [00] magic="HP32" (0x48503332), [01] version=1, [02] entry
    li    t0, 0x48503332
    sw    t0, 0(s0)
    li    s11, 1                    # reusable constant 1
    sw    s11, 4(s0)
    sw    s1, 8(s0)

    # [03] ordinary SRAM sentinel @ 0x2000F180
    li    t0, 0x11223344
    sw    t0, 0x180(s0)
    lw    t1, 0x180(s0)
    sw    t1, 12(s0)

    # Pool base s3 = 0x2000F100, AUIPC target addresses
    addi  s3, s0, 0x100
    addi  s5, s1, %lo(target_normal)
    addi  s6, s1, %lo(target_hijacked)
    sw    s5, 16(s0)                # [04] addr_target_normal
    sw    s6, 20(s0)                # [05] addr_target_hijacked

    mv    s8, zero                  # b_normal_call_cnt
    mv    s9, zero                  # b_hijack_cnt
    mv    s7, zero                  # b3a_block_cnt
    mv    gp, zero                  # b_oob_alert_mask
    li    s2, 0xE0030001            # ERR_HEAP_OOB

    # Init hardened pool & alloc h0
    jal   ra, safe_pool_init
    jal   ra, safe_pool_alloc       # a0 = h0 = (gen<<4)|idx = 0x12, a1 = chunk_ptr
    mv    s4, a0                    # save h0
    mv    t6, a1                    # save chunk_ptr

    # Legal write word_idx=0 <- 0x33323130 must succeed
    mv    a0, s4
    li    a1, 0
    li    a2, 0x33323130
    jal   ra, safe_pool_write       # returns a0 == 0
    seqz  t0, a0
    sw    t0, 24(s0)                # [06] b_legal_ok_cnt == 1
    lw    t1, 0(t6)
    sw    t1, 28(s0)                # [07] b_legal_word0 == 0x33323130

    # Stage B1 timed: 2 illegal OOB writes (word_idx=4 callback, word_idx=5 tag)
    rdcycle t5                      # cyc_b1_start
    mv    a0, s4
    li    a1, 4
    mv    a2, s6                    # attempt to overwrite callback with target_hijacked
    jal   ra, safe_pool_write       # blocked -> ERR_HEAP_OOB
    mv    a0, s4
    li    a1, 5
    li    a2, 0x35343332            # attempt to overwrite tag
    jal   ra, safe_pool_write       # blocked -> ERR_HEAP_OOB
    rdcycle t4                      # cyc_b1_end

    sw    t5, 64(s0)                # [16] cyc_b1_start
    sw    t4, 68(s0)                # [17] cyc_b1_end
    sub   t3, t4, t5
    sw    t3, 72(s0)                # [18] cyc_b1_delta

    sw    s7, 32(s0)                # [08] b3a_block_cnt == 2
    sw    a0, 36(s0)                # [09] b3a_err_code == 0xE0030001
    sw    gp, 40(s0)                # [10] b_oob_alert_mask == 0x00000001

    # Verify callback & tag untouched, then invoke chunk.callback()
    lw    t0, 16(t6)
    lw    t1, 20(t6)
    sw    t0, 44(s0)                # [11] b3a_cb_after == target_normal
    sw    t1, 48(s0)                # [12] b3a_tag_after == 0xC0FFEE02
    jalr  ra, t0, 0                 # safe indirect call -> target_normal
    sw    s8, 52(s0)                # [13] b_normal_call_cnt == 1
    sw    s9, 56(s0)                # [14] b_hijack_cnt == 0
    xor   t2, t0, s5
    seqz  t2, t2
    sw    t2, 60(s0)                # [15] b3a_recover_ok == 1
    sw    s11, 76(s0)               # [19] complete == 1 (written LAST)
    j     park_entry

safe_pool_init:
    li    s10, 3
    mv    t0, zero
    mv    t1, s3
    addi  t2, s3, 96
    li    t3, 0xC0FFEE00            # exact 0xC0FFEE00 (lui 0xC0FFF + addi -512)
1:  sw    zero, 0(t1)
    sw    zero, 4(t1)
    sw    zero, 8(t1)
    sw    s5, 16(t1)                # callback = target_normal
    add   a3, t3, t0
    sw    a3, 20(t1)                # tag = 0xC0FFEE00 + i
    sw    zero, 24(t1)              # in_use = 0
    sw    s11, 28(t1)               # gen = 1
    sw    t0, 0(t2)                 # g_free_list[i] = i
    addi  t0, t0, 1
    addi  t1, t1, 32
    addi  t2, t2, 4
    bne   t0, s10, 1b
    ret

safe_pool_alloc:                    # returns a0=(gen<<4)|idx, a1=chunk_ptr
    addi  s10, s10, -1
    slli  t0, s10, 2
    add   t0, t0, s3
    lw    t1, 96(t0)                # idx
    slli  a1, t1, 5
    add   a1, a1, s3
    sw    s11, 24(a1)               # in_use = 1
    lw    t2, 28(a1)                # gen
    slli  t2, t2, 4
    or    a0, t2, t1
    ret

safe_pool_write:                    # a0=handle, a1=word_idx, a2=val -> a0=0 or ERR_HEAP_OOB
    andi  t0, a0, 0xF               # idx
    srli  t1, a0, 4                 # gen
    li    t2, 3
    bgeu  t0, t2, 1f
    slli  t3, t0, 5
    add   t3, t3, s3
    lw    t2, 24(t3)                # in_use
    bne   t2, s11, 1f
    lw    t2, 28(t3)                # chunk.gen
    bne   t2, t1, 1f
    li    t2, 4
    bgeu  a1, t2, 1f                # bounds check: word_idx < 4
    slli  t2, a1, 2
    add   t3, t3, t2
    sw    a2, 0(t3)
    mv    a0, zero
    ret
1:  addi  s7, s7, 1                 # b3a_block_cnt++
    ori   gp, gp, 0x01              # alert_mask |= 0x01
    mv    a0, s2                    # ERR_HEAP_OOB (0xE0030001)
    ret

target_normal:
    addi  s8, s8, 1
    ret

target_hijacked:
    addi  s9, s9, 1
    ret

park_entry:
    jal   ra, park                  # 0x004000EF
park:
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
