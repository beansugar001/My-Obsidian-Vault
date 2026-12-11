/* CY63300 Memory Safety Item 3 — Silicon Image 2b (exact 512 B single page):
 * Software Defense Part 2 — Stage B2 (3b UAF Generation Handle Guard + Zero-on-Free)
 * + Stage B3 (3c Double Free State Guard + Pool Metadata Integrity & Recovery) + rdcycle 0xC00:
 *   - Hardened handle = (gen << 4) | idx
 *   - safe_pool_free(handle) checks in_use==1 && gen==chunk.gen, zeroes data, sets in_use=0, gen++
 *   - Stage B2: alloc hb(0x12) -> write 0x22222222 -> free hb (zero+gen++) -> alloc hc(0x22) ->
 *     write hc 0x77777777 -> dangling write via hb 0x99999999 blocked (ERR_HEAP_UAF 0xE0030002,
 *     alert bit 0x02), hc data[0] == 0x77777777 intact, rdcycle cyc_b2
 *   - Stage B3 (reuses live hc=0x22 as hd, free_count=2): 1st free ok (err==0) -> 2nd free blocked
 *     (ERR_HEAP_DF 0xE0030003, alert bit 0x04, b_lifecycle_alert_mask == 0x06) ->
 *     2x alloc yield distinct live handles h1=0x32 & h2=0x11 (idx 2 != idx 1), rdcycle cyc_b3
 */

    .option norvc
    .option norelax
    .section .text
    .globl _start

_start:
    auipc s1, 0                     # 0x000: capture runtime entry base
    lui   s0, 0x2000f               # mailbox base = 0x2000F000
    sw    zero, 88(s0)              # [22] clear complete slot immediately

    # [00] magic="HP33" (0x48503333), [01] version=1, [02] entry
    li    t0, 0x48503333
    sw    t0, 0(s0)
    li    s11, 1                    # reusable constant 1
    sw    s11, 4(s0)
    sw    s1, 8(s0)

    # [03] ordinary SRAM sentinel @ 0x2000F180 & [04] AUIPC addr_safe_free
    li    t0, 0x11223344
    sw    t0, 0x180(s0)
    lw    t1, 0x180(s0)
    sw    t1, 12(s0)
    addi  t0, s1, %lo(safe_pool_free)
    sw    t0, 16(s0)                # [04] addr_safe_free (3-base AUIPC check)

    addi  s3, s0, 0x100             # pool base = 0x2000F100
    li    s2, 0xE0030002            # ERR_HEAP_UAF (s2+1 == 0xE0030003 ERR_HEAP_DF)
    mv    s8, zero                  # b3b_uaf_block_cnt
    mv    s9, zero                  # b3c_df_block_cnt
    mv    gp, zero                  # b_lifecycle_alert_mask (expect 0x06)

    # Inline pool init (3 chunks: in_use=0, gen=1, free_list=[0,1,2])
    addi  s10, s3, 96
    mv    t0, zero
    mv    t1, s3
    li    t2, 3
1:  sw    zero, 0(t1)               # zero data[0] on init (aligns image to exact 512 B)
    sw    zero, 24(t1)              # in_use = 0
    sw    s11, 28(t1)               # gen = 1
    sw    t0, 0(s10)                # g_free_list[i] = i
    addi  s10, s10, 4
    addi  t0, t0, 1
    addi  t1, t1, 32
    bne   t0, t2, 1b

    # ------------------------------------------------------------------
    # Stage B2 (3b): UAF generation handle protection + zero-on-free
    # ------------------------------------------------------------------
    jal   ra, safe_pool_alloc       # a0 = hb (gen=1, idx=2 -> 0x12)
    mv    s4, a0
    li    a2, 0x22222222
    jal   ra, safe_pool_write
    mv    a0, s4
    jal   ra, safe_pool_free        # zero data[0], in_use=0, gen: 1->2
    jal   ra, safe_pool_alloc       # a0 = hc (gen=2, idx=2 -> 0x22), a1 = ptr_c
    mv    s5, a0
    mv    s6, a1
    sw    s4, 20(s0)                # [05] b3b_old_handle == 0x00000012
    sw    s5, 24(s0)                # [06] b3b_new_handle == 0x00000022
    li    a2, 0x77777777
    jal   ra, safe_pool_write       # new owner hc writes 0x77777777

    rdcycle t5                      # cyc_b2_start
    mv    a0, s4                    # dangling old handle hb!
    li    a2, 0x99999999
    jal   ra, safe_pool_write       # blocked -> ERR_HEAP_UAF (0xE0030002)
    rdcycle t4                      # cyc_b2_end

    sw    t5, 56(s0)                # [14] cyc_b2_start
    sw    t4, 60(s0)                # [15] cyc_b2_end
    sub   t3, t4, t5
    sw    t3, 64(s0)                # [16] cyc_b2_delta

    sw    s8, 28(s0)                # [07] b3b_uaf_block_cnt == 1
    sw    a0, 32(s0)                # [08] b3b_err_code == 0xE0030002
    lw    t0, 0(s6)                 # read via new owner ptr_c
    sw    t0, 36(s0)                # [09] b3b_owner_word0 == 0x77777777

    # ------------------------------------------------------------------
    # Stage B3 (3c): Double Free state check on live hd=s5(0x22) & pool recovery
    # ------------------------------------------------------------------
    mv    a0, s5
    jal   ra, safe_pool_free        # 1st free(hd) -> returns 0, gen: 2->3
    sw    a0, 40(s0)                # [10] b3c_first_free_err == 0

    rdcycle t5                      # cyc_b3_start
    mv    a0, s5                    # 2nd free(hd) -> blocked!
    jal   ra, safe_pool_free        # returns ERR_HEAP_DF (0xE0030003)
    rdcycle t4                      # cyc_b3_end

    sw    t5, 68(s0)                # [17] cyc_b3_start
    sw    t4, 72(s0)                # [18] cyc_b3_end
    sub   t3, t4, t5
    sw    t3, 76(s0)                # [19] cyc_b3_delta

    sw    s9, 44(s0)                # [11] b3c_df_block_cnt == 1
    sw    a0, 48(s0)                # [12] b3c_err_code == 0xE0030003
    sw    gp, 52(s0)                # [13] b_lifecycle_alert_mask == 0x00000006

    # Pool recovery: 2 consecutive allocs yield distinct live handles h1=0x32, h2=0x11
    jal   ra, safe_pool_alloc       # h1 = (gen=3 << 4) | idx=2 = 0x32
    mv    s4, a0
    jal   ra, safe_pool_alloc       # h2 = (gen=1 << 4) | idx=1 = 0x11
    sw    s4, 80(s0)                # [20] b3c_recover_h1 == 0x00000032
    sw    a0, 84(s0)                # [21] b3c_recover_h2 == 0x00000011
    sw    s11, 88(s0)               # [22] complete == 1 (written LAST)
    j     park_entry

safe_pool_alloc:                    # returns a0=(gen<<4)|idx, a1=chunk_ptr
    addi  s10, s10, -4
    lw    t1, 0(s10)
    slli  a1, t1, 5
    add   a1, a1, s3
    sw    s11, 24(a1)               # in_use = 1
    lw    t2, 28(a1)                # gen
    slli  t2, t2, 4
    or    a0, t2, t1
    ret

safe_pool_write:                    # a0=handle, a2=val -> a0=0 or ERR_HEAP_UAF
    mv    t6, zero                  # op = 0 (write)
    j     safe_pool_common

safe_pool_free:                     # a0=handle -> a0=0 or ERR_HEAP_DF
    mv    t6, s11                   # op = 1 (free)

safe_pool_common:
    andi  t0, a0, 0xF
    srli  t1, a0, 4
    slli  t3, t0, 5
    add   t3, t3, s3
    lw    t2, 24(t3)                # in_use
    bne   t2, s11, 2f
    lw    t2, 28(t3)                # chunk.gen
    bne   t2, t1, 2f
    bnez  t6, 1f
    sw    a2, 0(t3)                 # write data[0] = a2
    j     0f
1:  sw    zero, 0(t3)               # zero data[0] on free
    sw    zero, 24(t3)              # in_use = 0
    addi  t2, t2, 1
    sw    t2, 28(t3)                # chunk.gen++
    sw    t0, 0(s10)                # *s10++ = idx
    addi  s10, s10, 4
0:  mv    a0, zero
    ret
2:  bnez  t6, 3f
    addi  s8, s8, 1                 # b3b_uaf_block_cnt++
    ori   gp, gp, 0x02              # alert_mask |= 0x02
    mv    a0, s2                    # ERR_HEAP_UAF (0xE0030002)
    ret
3:  addi  s9, s9, 1                 # b3c_df_block_cnt++
    ori   gp, gp, 0x04              # alert_mask |= 0x04
    addi  a0, s2, 1                 # ERR_HEAP_DF (0xE0030003)
    ret

park_entry:
    jal   ra, park                  # 0x004000EF
park:
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
