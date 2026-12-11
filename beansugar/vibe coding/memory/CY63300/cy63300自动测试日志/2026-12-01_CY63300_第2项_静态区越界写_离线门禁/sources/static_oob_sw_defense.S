/* CY63300 Memory Safety Item 2 — Silicon Image 2 (<=512 B single page):
 * Stage B1 (Software unsigned bounds guard x4 + structured alert mask + rdcycle 0xC00)
 * + Stage B2 (Software 32-bit XOR parity detection on 1-bit flip + auto-recovery + rdcycle 0xC00).
 *
 * All 8 CY63300 silicon ironclad rules enforced:
 *   - RV32IM, .option norvc, .option norelax, <=512 B
 *   - ZERO sub-word loads/stores (no sb/sh/lb/lh/lbu/lhu)
 *   - ZERO `tp (x4)` refs, ZERO non-x1 jr/jalr (standard `ret` 0x00008067 only)
 *   - `_start` clears [24] complete slot immediately
 *   - 0x000: `auipc s1, 0` (3-base AUIPC relocation: 0x0 / 0x80000 / 0x100000)
 *   - ZERO writes to Flash/ROM addresses
 *   - Last 16 bytes of 512 B image (0x1F0..0x1FC): `jal ra, park` (0x004000EF) + 3x `0x0000006F`
 */

    .option norvc
    .option norelax
    .section .text
    .globl _start

_start:
    auipc s1, 0                     # 0x000: capture runtime entry base
    lui   s0, 0x2000f               # mailbox base = 0x2000F000
    sw    zero, 96(s0)              # [24] clear complete slot immediately

    # [00] magic="SO22" (0x534F3232), [01] version=1, [02] entry
    li    t0, 0x534F3232
    sw    t0, 0(s0)
    li    s2, 1                     # reusable constant 1
    sw    s2, 4(s0)
    sw    s1, 8(s0)

    # [03] ordinary SRAM sentinel @ 0x2000F140 & [04] AUIPC runtime addr_safe_write
    li    t0, 0x11223344
    sw    t0, 0x140(s0)
    lw    t1, 0x140(s0)
    sw    t1, 12(s0)
    addi  s4, s1, %lo(safe_static_write)
    sw    s4, 16(s0)                # [04] addr_safe_write (3-base AUIPC check)

    # Static area base s3 = 0x2000F100, counters & err base
    addi  s3, s0, 0x100
    mv    s6, zero                  # b_guard_block_cnt
    mv    s7, zero                  # b_alert_mask
    mv    s8, zero                  # b_last_err_code
    mv    s9, zero                  # b_last_bad_idx
    li    s11, 0xE0020001           # ERR_OOB_GUARD (s11+1 == 0xE0020002 ERR_PARITY)

    # Reset g_static_area to clean initial values & compute golden_parity
    jal   ra, reset_static_area
    jal   ra, calc_parity
    mv    s5, a0                    # s5 = golden_parity (0xF7EA0E19)
    sw    s5, 20(s0)                # [05] golden_parity

    # ------------------------------------------------------------------
    # Stage B1: Unsigned bounds guard x4 illegal writes + rdcycle
    #   alert_bit a2 starts at 0x01 and shifts <<1 inside safe_static_write
    # ------------------------------------------------------------------
    li    a2, 0x01
    rdcycle s10                     # cyc_b1_start
    li    a0, 4
    li    a1, 0xA3A2A1A0
    jal   ra, safe_static_write     # bit 0x01
    li    a0, 8
    li    a1, 0x58575655
    jal   ra, safe_static_write     # bit 0x02
    li    a0, 9
    li    a1, 0xDEAD2222
    jal   ra, safe_static_write     # bit 0x04
    li    a0, -1                    # 0xFFFFFFFF (negative/wrap idx)
    li    a1, 0xBEEF2222
    jal   ra, safe_static_write     # bit 0x08
    rdcycle t2                      # cyc_b1_end

    sw    s10, 68(s0)               # [17] cyc_b1_start
    sw    t2,  72(s0)               # [18] cyc_b1_end
    sub   t3, t2, s10
    sw    t3,  76(s0)               # [19] cyc_b1_delta

    sw    s6, 24(s0)                # [06] b_guard_block_cnt == 4
    sw    s8, 28(s0)                # [07] b_last_err_code == 0xE0020001
    sw    s9, 32(s0)                # [08] b_last_bad_idx == 0xFFFFFFFF
    lw    t0, 16(s3)
    lw    t1, 32(s3)
    lw    t2, 36(s3)
    sw    t0, 36(s0)                # [09] b_key0_after == 0x11110000
    sw    t1, 40(s0)                # [10] b_policy_after == 0x00000001
    sw    t2, 44(s0)                # [11] b_ro_after == 0x524F5442
    jal   ra, calc_parity
    xor   t0, a0, s5
    seqz  t0, t0
    sw    t0, 48(s0)                # [12] b_guard_parity_ok == 1

    # ------------------------------------------------------------------
    # Stage B2: 1-bit flip tamper on policy_flags (0x1 -> 0x3) -> timed
    # parity detection + alert bit 0x10 + auto-recovery + re-verify
    # ------------------------------------------------------------------
    li    t0, 3
    sw    t0, 32(s3)                # inject 1-bit flip
    mv    t4, zero                  # b_parity_detect_cnt
    mv    gp, zero                  # b_parity_err_code

    rdcycle s10                     # cyc_b2_start
    jal   ra, calc_parity
    beq   a0, s5, 1f
    addi  t4, t4, 1                 # parity mismatch detected
    ori   s7, s7, 0x10              # alert_mask |= 0x10 -> 0x1F (5/5)
    addi  gp, s11, 1                # 0xE0020002 (ERR_PARITY)
    jal   ra, reset_static_area     # auto-recover protected table
1:  jal   ra, calc_parity
    xor   t0, a0, s5
    seqz  t0, t0                    # b_recovered_ok == 1
    rdcycle t2                      # cyc_b2_end

    sw    s10, 80(s0)               # [20] cyc_b2_start
    sw    t2,  84(s0)               # [21] cyc_b2_end
    sub   t3, t2, s10
    sw    t3,  88(s0)               # [22] cyc_b2_delta

    sw    t4, 52(s0)                # [13] b_parity_detect_cnt == 1
    sw    gp, 56(s0)                # [14] b_parity_err_code == 0xE0020002
    sw    s7, 60(s0)                # [15] b_alert_mask == 0x0000001F
    sw    t0, 64(s0)                # [16] b_recovered_ok == 1

    # Confirm recovered policy_flags == 1 in [23], then write [24] complete=1 LAST
    lw    t1, 32(s3)
    sw    t1, 92(s0)                # [23] b_policy_recovered == 0x00000001
    sw    s2, 96(s0)                # [24] complete == 1 (written LAST!)
    j     park_entry

reset_static_area:                  # Initialize / recover protected table (+16..+36)
    lui   t0, 0x11110               # 0x11110000
    addi  t1, s3, 16
    addi  t2, s3, 32
1:  sw    t0, 0(t1)
    addi  t0, t0, 1
    addi  t1, t1, 4
    bne   t1, t2, 1b
    sw    s2, 32(s3)                # policy_flags = 1
    li    t0, 0x524F5442
    sw    t0, 36(s3)                # ro_vector_cfg = 0x524F5442
    ret

calc_parity:
    li    a0, 0xA5A55A5A
    addi  t0, s3, 16
    addi  t1, s3, 40
1:  lw    t2, 0(t0)
    xor   a0, a0, t2
    addi  t0, t0, 4
    bne   t0, t1, 1b
    ret

safe_static_write:                  # a0=word_idx, a1=val, a2=alert_bit (shifted <<1 on reject)
    li    t0, 4
    bgeu  a0, t0, 1f
    slli  t1, a0, 2
    add   t1, s3, t1
    sw    a1, 0(t1)
    ret
1:  addi  s6, s6, 1                 # b_guard_block_cnt++
    or    s7, s7, a2                # b_alert_mask |= alert_bit
    slli  a2, a2, 1                 # advance alert bit for next call
    mv    s8, s11                   # b_last_err_code = 0xE0020001
    mv    s9, a0                    # b_last_bad_idx = a0
    ret

    nop                             # align park_entry to exact 0x1F0 (last 16 B of 512 B page)

park_entry:
    jal   ra, park                  # 0x004000EF
park:
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
