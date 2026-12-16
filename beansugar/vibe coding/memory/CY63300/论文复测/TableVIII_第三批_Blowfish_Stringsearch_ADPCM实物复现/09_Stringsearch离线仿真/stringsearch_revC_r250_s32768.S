
    .section .text
    .globl _start
_start:
    auipc s1, 0
    mv    s9, ra
    lui   s0, 0x2000F         # MB = 0x2000F000
    addi  s2, s0, 0x100       # EX = 0x2000F100
    lui   t6, 0x20000

    sw    zero, 0(s0)
    sw    zero, 60(s0)
    sw    zero, 60(s2)
    lw    t0, 36(s0)
    addi  t0, t0, 1
    sw    t0, 36(s0)          # boot_seq
    sw    s1, 4(s0)           # entry_base
    li    t0, 32768
    sw    t0, 8(s0)           # text_len (32768)
    li    t0, 250
    sw    t0, 12(s0)          # rounds_target (250)
    sw    zero, 16(s0)        # rounds_done
    li    t0, 1
    sw    t0, 44(s0)          # stage=1
    sw    s9, 52(s0)          # start_ra

    # SRAM layout (zero subword stores!):
    #   s3 = 0x20000100 : skip[256] (1024 B)
    #   s4 = 0x20000500 : pat_bytes[32] (128 B, 1 byte per word for fast lw!)
    #   s5 = 0x20000600 : lps[32] (128 B)
    #   s6 = 0x20001000 : text_w[tlen/4] (32 KiB word-packed)
    addi  s3, t6, 0x100
    addi  s4, t6, 0x500
    addi  s5, t6, 0x600
    lui   s6, 0x20001

    # 1) Unpack 32 B pattern into s4 (32 words, 1 byte/word)
    lla   t0, pat_const
    mv    t1, s4
    li    t2, 8
1:
    lw    t3, 0(t0)
    andi  t4, t3, 0xFF
    sw    t4, 0(t1)
    srli  t4, t3, 8
    andi  t4, t4, 0xFF
    sw    t4, 4(t1)
    srli  t4, t3, 16
    andi  t4, t4, 0xFF
    sw    t4, 8(t1)
    srli  t4, t3, 24
    sw    t4, 12(t1)
    addi  t0, t0, 4
    addi  t1, t1, 16
    addi  t2, t2, -1
    bnez  t2, 1b

    # 2) Generate deterministic 32 KiB printable ASCII corpus (LCG s=0x13572468) into s6 (word-packed)
    #    Match gen_lcg_ascii(tlen): s = s*1664525 + 1013904223; byte = 0x20 + ((s>>24) % 95)
    mv    t0, s6
    li    t1, 8192
    li    a0, 0x13572468
    li    a1, 1664525
    li    a2, 1013904223
    li    a3, 95
gen_w_loop:
    li    a4, 0
    li    t6, 0
gen_b_loop:
    mul   a0, a0, a1
    add   a0, a0, a2
    srli  t3, a0, 24
    remu  t3, t3, a3
    addi  t3, t3, 0x20
    sll   t3, t3, t6
    or    a4, a4, t3
    addi  t6, t6, 8
    li    t4, 32
    blt   t6, t4, gen_b_loop
    sw    a4, 0(t0)
    addi  t0, t0, 4
    addi  t1, t1, -1
    bnez  t1, gen_w_loop

    # 3) Embed 32 B pattern at 16 evenly spaced 4-byte-aligned offsets: 1024 + k*2048 (while off+32 <= tlen)
    lla   a0, pat_const
    li    t1, 1024
    li    t2, 32736
embed_loop:
    bgt   t1, t2, embed_done
    add   t0, s6, t1
    mv    t3, a0
    li    t4, 8
2:
    lw    t5, 0(t3)
    sw    t5, 0(t0)
    addi  t3, t3, 4
    addi  t0, t0, 4
    addi  t4, t4, -1
    bnez  t4, 2b
    li    t6, 2048
    add   t1, t1, t6
    j     embed_loop
embed_done:

    # Compute rolling checksum of text (verify exact corpus)
    mv    t0, s6
    li    t1, 8192
    li    a4, 0
3:
    lw    t3, 0(t0)
    slli  t4, a4, 1
    srli  t5, a4, 31
    or    a4, t4, t5
    xor   a4, a4, t3
    addi  t0, t0, 4
    addi  t1, t1, -1
    bnez  t1, 3b
    sw    a4, 56(s2)          # EX[14] text_chk

    li    t0, 2
    sw    t0, 44(s0)          # stage=2

    # =========================================================================
    # ALGO 1 (PRIMARY): Boyer-Moore-Horspool (MiBench / Repo standard)
    #   Includes skip[256] build per round, scans ENTIRE 32 KiB for ALL matches
    # =========================================================================
    rdcycle s8                # bmh_full_start
    li    s10, 0              # round = 0
    li    s11, 250
    li    a7, 32736     # max_pos = tlen - 32
    lw    a6, 124(s4)         # last_pat_char = pat[31]
    li    a5, 0               # acc_total_matches across all rounds (prevents dead-code elim)

bmh_round_loop:
    # Build skip[256] = 32
    mv    t0, s3
    li    t1, 256
    li    t2, 32
4:
    sw    t2, 0(t0)
    addi  t0, t0, 4
    addi  t1, t1, -1
    bnez  t1, 4b
    # Fill skip[pat[i]] = 31 - i for i = 0..30
    mv    t0, s4
    li    t1, 31
5:
    lw    t3, 0(t0)
    slli  t3, t3, 2
    add   t3, s3, t3
    sw    t1, 0(t3)
    addi  t0, t0, 4
    addi  t1, t1, -1
    bnez  t1, 5b

    # Scan full text (pos = 0 .. tlen-32)
    li    t0, 0               # pos = 0
    li    a0, 0               # round_matches = 0
    li    a1, 0               # round_pos_hash = 0
    li    a2, 0               # round_comparisons = 0
    li    a3, -1              # first_pos
    li    a4, -1              # last_pos

bmh_scan_loop:
    bgt   t0, a7, bmh_round_done
    addi  t1, t0, 31          # idx = pos + 31
    srli  t2, t1, 2
    slli  t2, t2, 2
    add   t2, s6, t2
    lw    t3, 0(t2)
    andi  t4, t1, 3
    slli  t4, t4, 3
    srl   t3, t3, t4
    andi  t3, t3, 0xFF        # lc = text[pos + 31]
    addi  a2, a2, 1           # cmp++
    bne   t3, a6, bmh_skip

    # Match on last char: verify j = 30 down to 0
    li    t5, 30
bmh_inner:
    add   t1, t0, t5
    srli  t2, t1, 2
    slli  t2, t2, 2
    add   t2, s6, t2
    lw    t4, 0(t2)
    andi  t6, t1, 3
    slli  t6, t6, 3
    srl   t4, t4, t6
    andi  t4, t4, 0xFF        # text[pos + j]
    slli  t2, t5, 2
    add   t2, s4, t2
    lw    t6, 0(t2)           # pat[j]
    addi  a2, a2, 1           # cmp++
    bne   t4, t6, bmh_skip
    addi  t5, t5, -1
    bgez  t5, bmh_inner

    # Full 32-byte match at pos!
    bgez  a3, 6f
    mv    a3, t0
6:
    mv    a4, t0
    addi  a0, a0, 1
    slli  t4, a1, 5
    srli  t5, a1, 27
    xor   a1, t4, t5
    addi  t6, t0, 1
    xor   a1, a1, t6
    addi  t0, t0, 1
    j     bmh_scan_loop

bmh_skip:
    slli  t3, t3, 2
    add   t3, s3, t3
    lw    t4, 0(t3)
    add   t0, t0, t4
    j     bmh_scan_loop

bmh_round_done:
    add   a5, a5, a0
    addi  s10, s10, 1
    blt   s10, s11, bmh_round_loop
    rdcycle t0                # bmh_full_end
    sub   t1, t0, s8          # bmh_full_delta

    # Save BMH (with per-round skip init) into MB & EX[0..7]
    sw    s10, 16(s0)         # MB[4] rounds_done (250)
    sw    a1,  20(s0)         # MB[5] result_word = pos_hash
    sw    s8,  24(s0)         # MB[6] cyc_start
    sw    t0,  28(s0)         # MB[7] cyc_end
    sw    t1,  32(s0)         # MB[8] cyc_delta
    sw    a0,  0(s2)          # EX[0] matches_per_round
    sw    a5,  4(s2)          # EX[1] total_matches (matches * rounds)
    sw    a1,  8(s2)          # EX[2] pos_hash
    sw    a2,  12(s2)         # EX[3] bmh_comparisons_per_round
    sw    a3,  16(s2)         # EX[4] first_pos
    sw    a4,  20(s2)         # EX[5] last_pos
    sw    t1,  24(s2)         # EX[6] bmh_full_delta (incl skip build)

    # =========================================================================
    # ALGO 2 (CONTROL): BMH Core Only (skip[256] already built once, 250 rounds)
    # =========================================================================
    li    t0, 3
    sw    t0, 44(s0)          # stage=3
    rdcycle s8
    li    s10, 0
    li    a5, 0
bmh_core_round:
    li    t0, 0
    li    a0, 0
    li    a1, 0
bmh_core_scan:
    bgt   t0, a7, bmh_core_rdone
    addi  t1, t0, 31
    srli  t2, t1, 2
    slli  t2, t2, 2
    add   t2, s6, t2
    lw    t3, 0(t2)
    andi  t4, t1, 3
    slli  t4, t4, 3
    srl   t3, t3, t4
    andi  t3, t3, 0xFF
    bne   t3, a6, bmh_core_skip
    li    t5, 30
bmh_core_inner:
    add   t1, t0, t5
    srli  t2, t1, 2
    slli  t2, t2, 2
    add   t2, s6, t2
    lw    t4, 0(t2)
    andi  t6, t1, 3
    slli  t6, t6, 3
    srl   t4, t4, t6
    andi  t4, t4, 0xFF
    slli  t2, t5, 2
    add   t2, s4, t2
    lw    t6, 0(t2)
    bne   t4, t6, bmh_core_skip
    addi  t5, t5, -1
    bgez  t5, bmh_core_inner
    addi  a0, a0, 1
    slli  t4, a1, 5
    srli  t5, a1, 27
    xor   a1, t4, t5
    addi  t6, t0, 1
    xor   a1, a1, t6
    addi  t0, t0, 1
    j     bmh_core_scan
bmh_core_skip:
    slli  t3, t3, 2
    add   t3, s3, t3
    lw    t4, 0(t3)
    add   t0, t0, t4
    j     bmh_core_scan
bmh_core_rdone:
    add   a5, a5, a0
    addi  s10, s10, 1
    blt   s10, s11, bmh_core_round
    rdcycle t0
    sub   t1, t0, s8
    sw    s8,  28(s2)         # EX[7] bmh_core_start
    sw    t0,  32(s2)         # EX[8] bmh_core_end
    sw    t1,  36(s2)         # EX[9] bmh_core_delta
    sw    a5,  40(s2)         # EX[10] bmh_core_total_matches
    sw    a1,  44(s2)         # EX[11] bmh_core_pos_hash
    sw    s10, 48(s2)         # EX[12] bmh_core_rounds

    # Finalize RevC mailbox
    lw    t0, 36(s0)
    sw    t0, 40(s0)          # result_seq == boot_seq
    li    t0, 4
    sw    t0, 44(s0)          # stage=4
    li    t0, 0x5F4
    add   t0, s1, t0
    sw    t0, 48(s0)          # park_addr
    rdcycle t0
    sw    t0, 56(s0)          # pre_park_cyc
    li    t0, 0x53533238      # "SS28"
    sw    t0, 60(s0)          # mirror_magic
    sw    t0, 60(s2)          # EX[15]
    sw    t0, 0(s0)           # complete_magic

    j     park_entry

    .balign 4
pat_const:
    .word 0x69687053, 0x6F20786E, 0x6C622066, 0x206B6361, 0x72617571, 0x6A207A74, 0x65676475, 0x20796D20

    .org 0x5F0
park_entry:
    jal   ra, .+4
    j     .
    j     .
    j     .
