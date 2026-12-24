
    .section .text
    .globl _start
_start:
    auipc s1, 0               # s1 = runtime entry_base (0x0 / 0x80000 / 0x100000)
    mv    s9, ra              # save initial ra snapshot
    lui   s0, 0x2000F         # s0 = 0x2000F000 (MB)
    addi  s2, s0, 0x100       # s2 = 0x2000F100 (EX)
    lui   t6, 0x20000         # base SRAM 0x20000000

    # Clear magic & mirror_magic, increment boot_seq, set stage=1
    sw    zero, 0(s0)
    sw    zero, 60(s0)
    sw    zero, 60(s2)
    lw    t0, 36(s0)
    addi  t0, t0, 1
    sw    t0, 36(s0)          # MB[9] boot_seq
    sw    s1, 4(s0)           # MB[1] entry_base
    li    t1, 8000
    sw    t1, 8(s0)           # MB[2] N_SAMPLES
    li    t1, 80
    sw    t1, 12(s0)          # MB[3] rounds_target
    sw    zero, 16(s0)        # MB[4] rounds_done
    li    t1, 1
    sw    t1, 44(s0)          # MB[11] stage=1
    sw    s9, 52(s0)          # MB[13] start_ra_snapshot

    # 1) Unpack STEP_TABLE[89] from Flash PC-rel to SRAM 0x20000100 (s3)
    addi  s3, t6, 0x100
    lla   t0, step_tbl_packed
    mv    t1, s3
    li    t2, 45
1:
    lw    t3, 0(t0)
    slli  t4, t3, 16
    srli  t4, t4, 16
    srli  t5, t3, 16
    sw    t4, 0(t1)
    sw    t5, 4(t1)
    addi  t0, t0, 4
    addi  t1, t1, 8
    addi  t2, t2, -1
    bnez  t2, 1b

    # 2) Unpack INDEX_TABLE[16] to SRAM 0x20000280 (s4) from 32-bit packed nibble word
    addi  s4, t6, 0x280
    li    t0, 0x97530000
    mv    t1, s4
    li    t2, 8
2:
    andi  t3, t0, 0xF
    addi  t3, t3, -1
    sw    t3, 0(t1)
    sw    t3, 32(t1)          # mirror indices 8..15
    srli  t0, t0, 4
    addi  t1, t1, 4
    addi  t2, t2, -1
    bnez  t2, 2b

    # 3) Generate deterministic 8,000-sample smooth multi-harmonic PCM into SRAM 0x20000400 (s5)
    #    Packed 2 signed 16-bit samples per word (4,000 words = 16,000 B)
    addi  s5, t6, 0x400
    mv    t0, s5
    li    t1, 0               # i = 0..N-1
    li    t2, 8000
    li    a6, 0               # rolling input_pcm_xor_chk
    li    a4, 300
    li    a5, 96
    li    t6, 0xFFFF
gen_loop:
    # sample i -> a0
    andi  t3, t1, 63
    li    t4, 16
    blt   t3, t4, 10f
    li    t4, 48
    blt   t3, t4, 11f
    addi  t3, t3, -64
    j     12f
11:
    li    t4, 32
    sub   t3, t4, t3
10:
12:
    mul   a0, t3, a4
    andi  t3, t1, 255
    li    t4, 64
    blt   t3, t4, 13f
    li    t4, 192
    blt   t3, t4, 14f
    addi  t3, t3, -256
    j     15f
14:
    li    t4, 128
    sub   t3, t4, t3
13:
15:
    mul   t3, t3, a5
    add   a0, a0, t3
    and   a0, a0, t6          # low 16 bits

    # pack even/odd
    andi  t3, t1, 1
    bnez  t3, gen_odd
    mv    a1, a0
    j     gen_next
gen_odd:
    slli  a0, a0, 16
    or    a1, a1, a0
    sw    a1, 0(t0)
    addi  t0, t0, 4
    slli  t3, a6, 1
    srli  t4, a6, 31
    or    a6, t3, t4
    xor   a6, a6, a1
gen_next:
    addi  t1, t1, 1
    blt   t1, t2, gen_loop
    sw    a6, 56(s2)          # EX[14] input_pcm_xor_chk

    # Buffer bases:
    #   s5 = 0x20000400 (PCM in,  16,000 B)
    #   s6 = 0x20004400 (ADPCM,    4,000 B)
    #   s7 = 0x20005400 (PCM out, 16,000 B)
    lui   s6, 0x20004
    addi  s6, s6, 0x400
    lui   s7, 0x20005
    addi  s7, s7, 0x400

    li    t0, 2
    sw    t0, 44(s0)          # stage=2 (Encoding)

    # =========================================================================
    # PHASE 1: STANDARD IMA-ADPCM ENCODING (N_SAMPLES x ROUNDS)
    # =========================================================================
    rdcycle s8                # enc_cyc_start
    li    s10, 0              # enc_round = 0
    li    s11, 80
    li    a7, 32767
    li    a6, -32768
enc_round_loop:
    li    a0, 0               # valpred = 0
    li    a1, 0               # index = 0
    li    a2, 7               # step = STEP_TABLE[0] = 7
    mv    t0, s5              # in_ptr (word-packed 2 samples/word)
    mv    t1, s6              # out_ptr (word-packed 8 nibbles/word)
    li    t2, 1000  # outer count: 8 samples per output word

    li    sp, 88
enc_w8_loop:
    lw    a4, 0(t0)
    slli  t3, a4, 16
    srai  t3, t3, 16
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, a3p0s0_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
a3p0s0_b2:
    srli  a5, a2, 1
    blt   t3, a5, a3p0s0_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
a3p0s0_b1:
    srli  a5, a2, 2
    blt   t3, a5, a3p0s0_vp
    ori   t4, t4, 1
    add   t5, t5, a5
a3p0s0_vp:
    andi  a5, t4, 8
    beqz  a5, a3p0s0_pos
    sub   a0, a0, t5
    blt   a0, a6, a3p0s0_cl_lo
    j     a3p0s0_idx
a3p0s0_pos:
    add   a0, a0, t5
    blt   a7, a0, a3p0s0_cl_hi
a3p0s0_idx:
    andi  a5, t4, 4
    bnez  a5, a3p0s0_iup
    addi  a1, a1, -1
    bltz  a1, a3p0s0_iz
a3p0s0_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    slli  s9, t4, 4
    srai  t3, a4, 16
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, a3p0s1_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
a3p0s1_b2:
    srli  a5, a2, 1
    blt   t3, a5, a3p0s1_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
a3p0s1_b1:
    srli  a5, a2, 2
    blt   t3, a5, a3p0s1_vp
    ori   t4, t4, 1
    add   t5, t5, a5
a3p0s1_vp:
    andi  a5, t4, 8
    beqz  a5, a3p0s1_pos
    sub   a0, a0, t5
    blt   a0, a6, a3p0s1_cl_lo
    j     a3p0s1_idx
a3p0s1_pos:
    add   a0, a0, t5
    blt   a7, a0, a3p0s1_cl_hi
a3p0s1_idx:
    andi  a5, t4, 4
    bnez  a5, a3p0s1_iup
    addi  a1, a1, -1
    bltz  a1, a3p0s1_iz
a3p0s1_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    or    t4, t4, s9
    mv    a3, t4
    lw    a4, 4(t0)
    slli  t3, a4, 16
    srai  t3, t3, 16
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, a3p1s0_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
a3p1s0_b2:
    srli  a5, a2, 1
    blt   t3, a5, a3p1s0_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
a3p1s0_b1:
    srli  a5, a2, 2
    blt   t3, a5, a3p1s0_vp
    ori   t4, t4, 1
    add   t5, t5, a5
a3p1s0_vp:
    andi  a5, t4, 8
    beqz  a5, a3p1s0_pos
    sub   a0, a0, t5
    blt   a0, a6, a3p1s0_cl_lo
    j     a3p1s0_idx
a3p1s0_pos:
    add   a0, a0, t5
    blt   a7, a0, a3p1s0_cl_hi
a3p1s0_idx:
    andi  a5, t4, 4
    bnez  a5, a3p1s0_iup
    addi  a1, a1, -1
    bltz  a1, a3p1s0_iz
a3p1s0_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    slli  s9, t4, 4
    srai  t3, a4, 16
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, a3p1s1_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
a3p1s1_b2:
    srli  a5, a2, 1
    blt   t3, a5, a3p1s1_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
a3p1s1_b1:
    srli  a5, a2, 2
    blt   t3, a5, a3p1s1_vp
    ori   t4, t4, 1
    add   t5, t5, a5
a3p1s1_vp:
    andi  a5, t4, 8
    beqz  a5, a3p1s1_pos
    sub   a0, a0, t5
    blt   a0, a6, a3p1s1_cl_lo
    j     a3p1s1_idx
a3p1s1_pos:
    add   a0, a0, t5
    blt   a7, a0, a3p1s1_cl_hi
a3p1s1_idx:
    andi  a5, t4, 4
    bnez  a5, a3p1s1_iup
    addi  a1, a1, -1
    bltz  a1, a3p1s1_iz
a3p1s1_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    or    t4, t4, s9
    slli  t4, t4, 8
    or    a3, a3, t4
    lw    a4, 8(t0)
    slli  t3, a4, 16
    srai  t3, t3, 16
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, a3p2s0_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
a3p2s0_b2:
    srli  a5, a2, 1
    blt   t3, a5, a3p2s0_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
a3p2s0_b1:
    srli  a5, a2, 2
    blt   t3, a5, a3p2s0_vp
    ori   t4, t4, 1
    add   t5, t5, a5
a3p2s0_vp:
    andi  a5, t4, 8
    beqz  a5, a3p2s0_pos
    sub   a0, a0, t5
    blt   a0, a6, a3p2s0_cl_lo
    j     a3p2s0_idx
a3p2s0_pos:
    add   a0, a0, t5
    blt   a7, a0, a3p2s0_cl_hi
a3p2s0_idx:
    andi  a5, t4, 4
    bnez  a5, a3p2s0_iup
    addi  a1, a1, -1
    bltz  a1, a3p2s0_iz
a3p2s0_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    slli  s9, t4, 4
    srai  t3, a4, 16
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, a3p2s1_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
a3p2s1_b2:
    srli  a5, a2, 1
    blt   t3, a5, a3p2s1_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
a3p2s1_b1:
    srli  a5, a2, 2
    blt   t3, a5, a3p2s1_vp
    ori   t4, t4, 1
    add   t5, t5, a5
a3p2s1_vp:
    andi  a5, t4, 8
    beqz  a5, a3p2s1_pos
    sub   a0, a0, t5
    blt   a0, a6, a3p2s1_cl_lo
    j     a3p2s1_idx
a3p2s1_pos:
    add   a0, a0, t5
    blt   a7, a0, a3p2s1_cl_hi
a3p2s1_idx:
    andi  a5, t4, 4
    bnez  a5, a3p2s1_iup
    addi  a1, a1, -1
    bltz  a1, a3p2s1_iz
a3p2s1_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    or    t4, t4, s9
    slli  t4, t4, 16
    or    a3, a3, t4
    lw    a4, 12(t0)
    slli  t3, a4, 16
    srai  t3, t3, 16
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, a3p3s0_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
a3p3s0_b2:
    srli  a5, a2, 1
    blt   t3, a5, a3p3s0_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
a3p3s0_b1:
    srli  a5, a2, 2
    blt   t3, a5, a3p3s0_vp
    ori   t4, t4, 1
    add   t5, t5, a5
a3p3s0_vp:
    andi  a5, t4, 8
    beqz  a5, a3p3s0_pos
    sub   a0, a0, t5
    blt   a0, a6, a3p3s0_cl_lo
    j     a3p3s0_idx
a3p3s0_pos:
    add   a0, a0, t5
    blt   a7, a0, a3p3s0_cl_hi
a3p3s0_idx:
    andi  a5, t4, 4
    bnez  a5, a3p3s0_iup
    addi  a1, a1, -1
    bltz  a1, a3p3s0_iz
a3p3s0_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    slli  s9, t4, 4
    srai  t3, a4, 16
    sub   t3, t3, a0          # diff = sample - valpred
    srai  a5, t3, 31          # 0 if diff>=0 else -1
    xor   t3, t3, a5
    sub   t3, t3, a5          # diff = abs(diff)
    andi  t4, a5, 8           # delta = 8 if diff<0 else 0
    srli  t5, a2, 3           # vpdiff = step >> 3
    blt   t3, a2, a3p3s1_b2
    ori   t4, t4, 4
    sub   t3, t3, a2
    add   t5, t5, a2
a3p3s1_b2:
    srli  a5, a2, 1
    blt   t3, a5, a3p3s1_b1
    ori   t4, t4, 2
    sub   t3, t3, a5
    add   t5, t5, a5
a3p3s1_b1:
    srli  a5, a2, 2
    blt   t3, a5, a3p3s1_vp
    ori   t4, t4, 1
    add   t5, t5, a5
a3p3s1_vp:
    andi  a5, t4, 8
    beqz  a5, a3p3s1_pos
    sub   a0, a0, t5
    blt   a0, a6, a3p3s1_cl_lo
    j     a3p3s1_idx
a3p3s1_pos:
    add   a0, a0, t5
    blt   a7, a0, a3p3s1_cl_hi
a3p3s1_idx:
    andi  a5, t4, 4
    bnez  a5, a3p3s1_iup
    addi  a1, a1, -1
    bltz  a1, a3p3s1_iz
a3p3s1_st:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    or    t4, t4, s9
    slli  t4, t4, 24
    or    a3, a3, t4
    addi  t0, t0, 16
    sw    a3, 0(t1)
    addi  t1, t1, 4
    addi  t2, t2, -1
    bnez  t2, enc_w8_loop
    j     enc_round_done
a3p0s0_cl_lo:
    mv    a0, a6
    j     a3p0s0_idx
a3p0s0_cl_hi:
    mv    a0, a7
    j     a3p0s0_idx
a3p0s0_iz:
    li    a1, 0
    j     a3p0s0_st
a3p0s0_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, a3p0s0_st
    mv    a1, sp
    j     a3p0s0_st

a3p0s1_cl_lo:
    mv    a0, a6
    j     a3p0s1_idx
a3p0s1_cl_hi:
    mv    a0, a7
    j     a3p0s1_idx
a3p0s1_iz:
    li    a1, 0
    j     a3p0s1_st
a3p0s1_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, a3p0s1_st
    mv    a1, sp
    j     a3p0s1_st

a3p1s0_cl_lo:
    mv    a0, a6
    j     a3p1s0_idx
a3p1s0_cl_hi:
    mv    a0, a7
    j     a3p1s0_idx
a3p1s0_iz:
    li    a1, 0
    j     a3p1s0_st
a3p1s0_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, a3p1s0_st
    mv    a1, sp
    j     a3p1s0_st

a3p1s1_cl_lo:
    mv    a0, a6
    j     a3p1s1_idx
a3p1s1_cl_hi:
    mv    a0, a7
    j     a3p1s1_idx
a3p1s1_iz:
    li    a1, 0
    j     a3p1s1_st
a3p1s1_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, a3p1s1_st
    mv    a1, sp
    j     a3p1s1_st

a3p2s0_cl_lo:
    mv    a0, a6
    j     a3p2s0_idx
a3p2s0_cl_hi:
    mv    a0, a7
    j     a3p2s0_idx
a3p2s0_iz:
    li    a1, 0
    j     a3p2s0_st
a3p2s0_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, a3p2s0_st
    mv    a1, sp
    j     a3p2s0_st

a3p2s1_cl_lo:
    mv    a0, a6
    j     a3p2s1_idx
a3p2s1_cl_hi:
    mv    a0, a7
    j     a3p2s1_idx
a3p2s1_iz:
    li    a1, 0
    j     a3p2s1_st
a3p2s1_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, a3p2s1_st
    mv    a1, sp
    j     a3p2s1_st

a3p3s0_cl_lo:
    mv    a0, a6
    j     a3p3s0_idx
a3p3s0_cl_hi:
    mv    a0, a7
    j     a3p3s0_idx
a3p3s0_iz:
    li    a1, 0
    j     a3p3s0_st
a3p3s0_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, a3p3s0_st
    mv    a1, sp
    j     a3p3s0_st

a3p3s1_cl_lo:
    mv    a0, a6
    j     a3p3s1_idx
a3p3s1_cl_hi:
    mv    a0, a7
    j     a3p3s1_idx
a3p3s1_iz:
    li    a1, 0
    j     a3p3s1_st
a3p3s1_iup:
    andi  a5, t4, 3
    addi  a5, a5, 1
    slli  a5, a5, 1
    add   a1, a1, a5
    ble   a1, sp, a3p3s1_st
    mv    a1, sp
    j     a3p3s1_st

enc_round_done:
    addi  s10, s10, 1
    blt   s10, s11, enc_round_loop
    rdcycle t0                # enc_cyc_end
    sub   t1, t0, s8          # enc_cyc_delta

    # Save Encoding results into MB and EX[0..5]
    sw    s10, 16(s0)         # MB[4] rounds_done (80)
    sw    s8,  24(s0)         # MB[6] enc_cyc_start
    sw    t0,  28(s0)         # MB[7] enc_cyc_end
    sw    t1,  32(s0)         # MB[8] enc_cyc_delta
    sw    s10, 0(s2)          # EX[0] enc_rounds_done
    sw    s8,  4(s2)          # EX[1] enc_cyc_start
    sw    t0,  8(s2)          # EX[2] enc_cyc_end
    sw    t1,  12(s2)         # EX[3] enc_cyc_delta
    sw    a0,  16(s2)         # EX[4] enc_final_valprev
    sw    a1,  20(s2)         # EX[5] enc_final_index

    li    t0, 3
    sw    t0, 44(s0)          # stage=3 (Decoding)

    # =========================================================================
    # PHASE 2: STANDARD IMA-ADPCM DECODING (N_SAMPLES x ROUNDS)
    # =========================================================================
    rdcycle s8                # dec_cyc_start
    li    s10, 0
    li    s11, 80
dec_round_loop:
    li    a0, 0               # valpred = 0
    li    a1, 0               # index = 0
    li    a2, 7               # step = 7
    mv    t0, s6              # in_ptr (ADPCM 1,000 words)
    mv    t1, s7              # out_ptr (PCM 4,000 words)
    li    t2, 1000

dec_w8_loop:
    lw    a3, 0(t0)           # load 8 nibbles (4 bytes)
    addi  t0, t0, 4
    li    t6, 4               # 4 byte pairs
dec_pair_loop:
    # --- Sample 0: high nibble of low byte of a3 ---
    srli  t4, a3, 4
    andi  t4, t4, 0xF
    srli  t5, a2, 3           # vpdiff = step >> 3
    andi  a5, t4, 4
    beqz  a5, 40f
    add   t5, t5, a2
40:
    andi  a5, t4, 2
    beqz  a5, 41f
    srli  a5, a2, 1
    add   t5, t5, a5
41:
    andi  a5, t4, 1
    beqz  a5, 42f
    srli  a5, a2, 2
    add   t5, t5, a5
42:
    andi  a5, t4, 8
    beqz  a5, 43f
    sub   a0, a0, t5
    bge   a0, a6, 44f
    mv    a0, a6
    j     44f
43:
    add   a0, a0, t5
    ble   a0, a7, 44f
    mv    a0, a7
44:
    slli  a5, t4, 2
    add   a5, s4, a5
    lw    a5, 0(a5)
    add   a1, a1, a5
    bgez  a1, 45f
    li    a1, 0
    j     46f
45:
    li    a5, 88
    ble   a1, a5, 46f
    li    a1, 88
46:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)
    slli  s9, a0, 16
    srli  s9, s9, 16          # low 16-bit sample 0

    # --- Sample 1: low nibble of low byte of a3 ---
    andi  t4, a3, 0xF
    srli  a3, a3, 8           # advance to next byte
    srli  t5, a2, 3
    andi  a5, t4, 4
    beqz  a5, 50f
    add   t5, t5, a2
50:
    andi  a5, t4, 2
    beqz  a5, 51f
    srli  a5, a2, 1
    add   t5, t5, a5
51:
    andi  a5, t4, 1
    beqz  a5, 52f
    srli  a5, a2, 2
    add   t5, t5, a5
52:
    andi  a5, t4, 8
    beqz  a5, 53f
    sub   a0, a0, t5
    bge   a0, a6, 54f
    mv    a0, a6
    j     54f
53:
    add   a0, a0, t5
    ble   a0, a7, 54f
    mv    a0, a7
54:
    slli  a5, t4, 2
    add   a5, s4, a5
    lw    a5, 0(a5)
    add   a1, a1, a5
    bgez  a1, 55f
    li    a1, 0
    j     56f
55:
    li    a5, 88
    ble   a1, a5, 56f
    li    a1, 88
56:
    slli  a5, a1, 2
    add   a5, s3, a5
    lw    a2, 0(a5)

    slli  t5, a0, 16
    or    t5, t5, s9
    sw    t5, 0(t1)
    addi  t1, t1, 4
    addi  t6, t6, -1
    bnez  t6, dec_pair_loop

    addi  t2, t2, -1
    bnez  t2, dec_w8_loop

    addi  s10, s10, 1
    blt   s10, s11, dec_round_loop
    rdcycle t0                # dec_cyc_end
    sub   t1, t0, s8          # dec_cyc_delta

    # Save Decoding results into EX[6..11]
    sw    s10, 24(s2)         # EX[6] dec_rounds_done
    sw    s8,  28(s2)         # EX[7] dec_cyc_start
    sw    t0,  32(s2)         # EX[8] dec_cyc_end
    sw    t1,  36(s2)         # EX[9] dec_cyc_delta
    sw    a0,  40(s2)         # EX[10] dec_final_valprev
    sw    a1,  44(s2)         # EX[11] dec_final_index

    # Compute rolling checksums over full ADPCM output (1,000 words) and full decoded PCM (4,000 words)
    mv    t0, s6
    li    t2, 1000
    li    a3, 0
60:
    lw    t3, 0(t0)
    slli  t4, a3, 1
    srli  t5, a3, 31
    or    a3, t4, t5
    xor   a3, a3, t3
    addi  t0, t0, 4
    addi  t2, t2, -1
    bnez  t2, 60b
    sw    a3, 48(s2)          # EX[12] enc_out_xor_chk
    sw    a3, 20(s0)          # MB[5] result_word = enc_out_xor_chk

    mv    t0, s7
    li    t2, 4000
    li    a3, 0
61:
    lw    t3, 0(t0)
    slli  t4, a3, 1
    srli  t5, a3, 31
    or    a3, t4, t5
    xor   a3, a3, t3
    addi  t0, t0, 4
    addi  t2, t2, -1
    bnez  t2, 61b
    sw    a3, 52(s2)          # EX[13] dec_out_xor_chk

    # Finalize RevC mailbox
    lw    t0, 36(s0)          # boot_seq
    sw    t0, 40(s0)          # MB[10] result_seq == boot_seq
    li    t0, 4
    sw    t0, 44(s0)          # MB[11] stage=4
    li    t0, 0x13f4
    add   t0, s1, t0
    sw    t0, 48(s0)          # MB[12] park_addr
    rdcycle t0
    sw    t0, 56(s0)          # MB[14] pre_park_cyc
    li    t0, 0x41445032      # "ADP2"
    sw    t0, 60(s0)          # MB[15] mirror_magic
    sw    t0, 60(s2)          # EX[15] secondary mirror_magic
    sw    t0, 0(s0)           # MB[0] complete_magic

    j     park_entry

    .section .rodata.tbl,"a"
    .balign 4
step_tbl_packed:
    .word 0x00080007, 0x000A0009, 0x000C000B, 0x000E000D, 0x00110010, 0x00150013, 0x00190017, 0x001F001C, 0x00250022, 0x002D0029, 0x00370032, 0x0042003C, 0x00500049, 0x00610058, 0x0076006B, 0x008F0082, 0x00AD009D, 0x00D100BE, 0x00FD00E6, 0x01330117, 0x01730151, 0x01C10198, 0x022001EE, 0x02920256, 0x031C02D4, 0x03C3036C, 0x048E0424, 0x05830502, 0x06AB0610, 0x08120756, 0x09C308E0, 0x0BD00ABD, 0x0E4C0CFF, 0x114C0FBA, 0x14EE1307, 0x19541706, 0x1EA51BDC, 0x251521B6, 0x2CDF28CA, 0x364B315B, 0x41B23BB9, 0x4F7E4844, 0x602F5771, 0x746269CE, 0x00007FFF

    .section .text.park,"ax"
park_entry:
    jal   ra, .+4
    j     .
    j     .
    j     .
