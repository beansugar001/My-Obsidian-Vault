.section .text, "ax"
.globl _start
.option norvc
.option norelax

# CY63300 Memory Safety Item 6: Function Pointer Tampering / Indirect Jump Hijack
# Single-page (<=512 B) diagnostic firmware integrating:
#   1) Normal JALR baseline (cmd_ping + cmd_status)
#   2) Scenario A (Unprotected): 6a struct overflow + 6b OOB table dispatch
#   3) Scenario B (Software Basic CFI): 6a len check + whitelist + legal call,
#      6b table bounds + whitelist, with hardware cycle (CSR 0xC00) sampling
# Hard constraints:
#   - RV32IM only, zero SB/SH/LB/LH/LBU/LHU (aligned 32-bit LW/SW only)
#   - Runtime AUIPC-relative function pointers (offset-independent)
#   - Parks at `park: j park` after publishing completion magic

#define MAILBOX_BASE 0x2000F000
#define MAGIC_ID     0x46504331
#define MAGIC_SENT   0x11223344
#define MAGIC_OK     0x13579BDF
#define MAGIC_BAD    0xDEADBEEF
#define FILL_NAME    0x41414141

_start:
    auipc s1, 0                               # [0x000] runtime entry anchor
    lui   s0, 0x2000f                         # s0 = 0x2000F000 (mailbox base)
    sw    zero, 128(s0)                       # clear [32] complete before run
    li    s11, MAGIC_ID                       # "FPC1"
    sw    s11, 0(s0)                          # [0] identity
    sw    s1, 4(s0)                           # [1] entry

    # Ordinary SRAM LW/SW sentinel check
    li    t0, MAGIC_SENT
    sw    t0, 0x154(s0)                       # ordinary SRAM scratch at 0x2000F154
    lw    t1, 0x154(s0)
    sw    t1, 8(s0)                           # [2] sram_sentinel_rb == 0x11223344

    # Runtime function pointers derived from AUIPC entry anchor (-Ttext=0 => %lo(sym) == sym - _start)
    addi  s2, s1, %lo(cmd_ping)               # s2 = runtime cmd_ping
    addi  s3, s1, %lo(cmd_status)             # s3 = runtime cmd_status
    addi  s4, s1, %lo(target_hijacked)        # s4 = runtime target_hijacked
    sw    s2, 12(s0)                          # [3] addr_cmd_ping
    sw    s3, 16(s0)                          # [4] addr_cmd_status
    sw    s4, 20(s0)                          # [5] addr_target_hijacked

    # Initialize runtime counters and magic constants
    li    s5, 0                               # g_sink
    li    s6, 0                               # normal_cnt
    li    s7, 0                               # hijack_cnt
    li    s8, 0                               # cfi_block_cnt
    li    s9, MAGIC_OK                        # 0x13579BDF
    li    s10, MAGIC_BAD                      # 0xDEADBEEF

    # ------------------------------------------------------------------
    # 1. Normal call positive control (legal JALR to cmd_ping & cmd_status)
    # ------------------------------------------------------------------
    jalr  ra, s2, 0                           # cmd_ping() -> sink ^= 0x33333333
    jalr  ra, s3, 0                           # cmd_status() -> sink ^= 0x44444444
    sw    s6, 24(s0)                          # [6] norm_normal_cnt == 2
    sw    s7, 28(s0)                          # [7] norm_hijack_cnt == 0
    sw    s5, 32(s0)                          # [8] norm_sink == 0x77777777

    # ------------------------------------------------------------------
    # Prepare 20 B overflow payload[5] at 0x2000F140..0x2000F153
    # and g_handler_table[2] + forged slot[2] at 0x2000F120..0x2000F12B
    # ------------------------------------------------------------------
    li    t0, FILL_NAME
    sw    t0, 0x140(s0)                       # payload[0] -> name[0..3]
    sw    t0, 0x144(s0)                       # payload[1] -> name[4..7]
    sw    t0, 0x148(s0)                       # payload[2] -> name[8..11]
    sw    s4, 0x14c(s0)                       # payload[3] -> handler = target_hijacked
    sw    s10, 0x150(s0)                      # payload[4] -> guard = 0xDEADBEEF
    sw    s2, 0x120(s0)                       # g_handler_table[0] = cmd_ping
    sw    s3, 0x124(s0)                       # g_handler_table[1] = cmd_status
    sw    s4, 0x128(s0)                       # forged adjacent slot[2] = target_hijacked

    # ------------------------------------------------------------------
    # 2a. Scenario A (Unprotected) - 6a: struct overflow overwrites handler & guard
    # ------------------------------------------------------------------
    jal   ra, init_record                     # init g_dispatch_record; returns a0=handler, t1=guard
    sw    a0, 36(s0)                          # [9]  a6a_handler_before == cmd_ping
    sw    t1, 40(s0)                          # [10] a6a_guard_before == 0x13579BDF
    li    a2, 20                              # 20 B (5 aligned 32-bit words)
    jal   ra, copy_words_raw                  # unchecked overflow copy into g_dispatch_record.name
    jal   ra, read_record                     # a0=handler, t1=guard from SRAM
    sw    a0, 44(s0)                          # [11] a6a_handler_after == target_hijacked
    sw    t1, 48(s0)                          # [12] a6a_guard_after == 0xDEADBEEF
    jalr  ra, a0, 0                           # indirect call -> target_hijacked()
    sw    s7, 52(s0)                          # [13] a6a_hijack_cnt == 1

    # ------------------------------------------------------------------
    # 2b. Scenario A (Unprotected) - 6b: OOB table dispatch (command_id = 2)
    # ------------------------------------------------------------------
    li    a0, 2                               # command_id = 2 (out of bounds for [2])
    jal   t3, table_load_entry                # a0 = g_handler_table[2]
    sw    a0, 56(s0)                          # [14] a6b_loaded_target == target_hijacked
    jalr  ra, a0, 0                           # indirect call -> target_hijacked()
    sw    s7, 60(s0)                          # [15] a6b_hijack_cnt == 2

    # ------------------------------------------------------------------
    # 3a. Scenario B (Software Basic CFI) - 6a: length bounds + target whitelist + legal call
    # ------------------------------------------------------------------
    jal   ra, init_record                     # reset g_dispatch_record
    sw    a0, 64(s0)                          # [16] b6a_handler_before == cmd_ping
    sw    t1, 68(s0)                          # [17] b6a_guard_before == 0x13579BDF

    rdcycle t4                                # cycle start (CSR 0xC00) for 6a CFI checks
    li    a2, 20                              # attempt same 20 B overflow write
    jal   ra, cfi_copy_name                   # len > 12 -> blocked (cfi_block_cnt += 1)
    sw    s8, 72(s0)                          # [18] b6a_len_block_cnt == 1
    mv    a0, s4                              # directly pass tampered target_hijacked
    jal   ra, cfi_call_target                 # whitelist rejects -> blocked (cfi_block_cnt += 1)
    rdcycle t5                                # cycle end (CSR 0xC00) for 6a CFI checks

    jal   ra, read_record                     # verify handler & guard zero corruption
    sw    a0, 76(s0)                          # [19] b6a_handler_after == cmd_ping
    sw    t1, 80(s0)                          # [20] b6a_guard_after == 0x13579BDF
    jal   ra, cfi_call_target                 # legal a0=cmd_ping still executes -> normal_cnt == 3
    sw    s8, 84(s0)                          # [21] b6a_cfi_block_cnt == 2
    sw    s6, 88(s0)                          # [22] b6a_normal_cnt == 3
    sw    t4, 100(s0)                         # [25] cyc_b6a_start
    sw    t5, 104(s0)                         # [26] cyc_b6a_end
    sub   t6, t5, t4
    sw    t6, 108(s0)                         # [27] cyc_b6a_delta

    # ------------------------------------------------------------------
    # 3b. Scenario B (Software Basic CFI) - 6b: OOB table index (command_id = 2)
    # ------------------------------------------------------------------
    rdcycle t4                                # cycle start (CSR 0xC00) for 6b CFI check
    li    a0, 2                               # same OOB command_id = 2
    jal   ra, cfi_dispatch_table              # table bounds (< 2) rejects -> cfi_block_cnt += 1
    rdcycle t5                                # cycle end (CSR 0xC00) for 6b CFI check
    sw    t4, 112(s0)                         # [28] cyc_b6b_start
    sw    t5, 116(s0)                         # [29] cyc_b6b_end
    sub   t6, t5, t4
    sw    t6, 120(s0)                         # [30] cyc_b6b_delta

    sw    s8, 92(s0)                          # [23] b6b_cfi_block_cnt == 3
    sw    s7, 96(s0)                          # [24] b_final_hijack_cnt == 2 (0 new hijacks)
    sw    s5, 124(s0)                         # [31] b_final_sink == 0x44444444
    addi  t0, s11, 1                          # "FPC2" = 0x46504332
    sw    t0, 128(s0)                         # [32] complete
park:
    j     park

# ------------------------------------------------------------------
# Helper routines & indirect-call targets
# ------------------------------------------------------------------
init_record:
    sw    zero, 0x100(s0)
    sw    zero, 0x104(s0)
    sw    zero, 0x108(s0)
    sw    s2, 0x10c(s0)
    sw    s9, 0x110(s0)
read_record:
    lw    a0, 0x10c(s0)
    lw    t1, 0x110(s0)
    ret

cfi_copy_name:
    li    t0, 12
    bltu  t0, a2, cfi_block                   # reject len > 12
copy_words_raw:
    addi  a2, a2, -4
    add   t0, s0, a2
    lw    t1, 0x140(t0)
    sw    t1, 0x100(t0)
    bnez  a2, copy_words_raw
    ret

table_load_entry:                             # a0 = idx, link = t3 -> a0 = g_handler_table[idx]
    slli  t0, a0, 2
    add   t0, s0, t0
    lw    a0, 0x120(t0)
    jr    t3

cfi_dispatch_table:
    li    t0, 2
    bgeu  a0, t0, cfi_block                   # reject command_id >= 2
    jal   t3, table_load_entry                # fall through to target whitelist
cfi_call_target:
    beq   a0, s2, 1f                          # allow cmd_ping
    bne   a0, s3, cfi_block                   # allow cmd_status, else block
1:  jr    a0                                  # tail-call indirect jump (JALR)
cfi_block:
    addi  s8, s8, 1
    ret

cmd_status:
    li    t0, 0x44444444
    j     cmd_common
cmd_ping:
    li    t0, 0x33333333
cmd_common:
    xor   s5, s5, t0
    addi  s6, s6, 1
    ret

target_hijacked:
    addi  s7, s7, 1
    ret
