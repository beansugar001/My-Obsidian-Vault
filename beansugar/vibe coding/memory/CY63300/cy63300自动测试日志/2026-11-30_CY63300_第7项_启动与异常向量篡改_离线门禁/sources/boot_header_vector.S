.section .text, "ax"
.globl _start
.option norvc
.option norelax

# CY63300 Memory Safety Item 7 (Image 1/2): Boot Params / Header (7a) & SW Exception Vector Table (7b)
# Single-page (<=512 B) diagnostic firmware integrating:
#   1) Normal baseline: legal boot_image_t checksum + boot_entry_normal + exception_vector_normal
#   2) Scenario A (Unprotected): 7a entry/checksum tamper -> JALR hijack; 7b vector[0] tamper -> JALR hijack
#   3) Scenario B (Software Integrity & Whitelist): 7a bad checksum block + forged valid checksum w/ illegal entry block
#      + legal image still passes; 7b vector[0] whitelist block; rdcycle (CSR 0xC00) sampling
# Hard constraints:
#   - RV32IM only, zero SB/SH/LB/LH/LBU/LHU (aligned 32-bit LW/SW only)
#   - Runtime AUIPC-relative function pointers (offset-independent: 0x0 / 0x80000 / 0x100000)
#   - Mandatory `jal ra, park` immediately before `park: j park` (locks ra == park)

#define MAGIC_ID    0x42563731
#define MAGIC_SENT  0x11223344
#define BOOT_MAGIC  0x52495343
#define BOOT_SIZE   0x00001000

_start:
    auipc s1, 0                               # [0x000] runtime entry anchor
    lui   s0, 0x2000f                         # s0 = 0x2000F000 (mailbox base)
    sw    zero, 124(s0)                       # clear [31] complete before run
    li    s11, MAGIC_ID                       # "BV71"
    sw    s11, 0(s0)                          # [00] identity
    sw    s1, 4(s0)                           # [01] entry

    # Ordinary SRAM LW/SW sentinel check at 0x2000F124
    li    t0, MAGIC_SENT
    sw    t0, 0x124(s0)
    lw    t1, 0x124(s0)
    sw    t1, 8(s0)                           # [02] sram_sentinel_rb == 0x11223344

    # Runtime function pointers derived from AUIPC entry anchor (-Ttext=0 => %lo(sym) == sym - _start)
    addi  s2, s1, %lo(boot_entry_normal)      # s2 = runtime boot_entry_normal
    addi  s3, s1, %lo(exception_vector_normal)# s3 = runtime exception_vector_normal
    addi  s4, s1, %lo(target_hijacked)        # s4 = runtime target_hijacked
    sw    s2, 12(s0)                          # [03] addr_boot_entry_normal
    sw    s3, 16(s0)                          # [04] addr_exc_vector_normal
    sw    s4, 20(s0)                          # [05] addr_target_hijacked

    # Initialize counters and boot header constants
    li    s5, 0                               # g_sink
    li    s6, 0                               # normal_cnt
    li    s7, 0                               # hijack_cnt
    li    s8, 0                               # detect_block_cnt
    li    s9, BOOT_MAGIC                      # 0x52495343
    li    s10, BOOT_SIZE                      # 0x00001000

    # ------------------------------------------------------------------
    # 1. Normal baseline: legal boot_image_t + verified boot entry & vector[0]
    # ------------------------------------------------------------------
    jal   ra, reset_boot_image                # returns legal checksum in a0
    sw    a0, 24(s0)                          # [06] norm_checksum
    jal   ra, safe_boot_exec                  # legal boot_entry_normal -> sink ^= 0x55555555, normal_cnt=1
    jal   ra, safe_vec0_exec                  # legal exception_vector_normal -> sink ^= 0x66666666, normal_cnt=2
    sw    s6, 28(s0)                          # [07] norm_normal_cnt == 2
    sw    s7, 32(s0)                          # [08] norm_hijack_cnt == 0
    sw    s5, 36(s0)                          # [09] norm_sink == 0x33333333

    # ------------------------------------------------------------------
    # 2. Scenario A (Unprotected): 7a boot header tamper + 7b SW vector[0] tamper
    # ------------------------------------------------------------------
    lw    t0, 0x108(s0)                       # entry_before
    lw    t1, 0x10c(s0)                       # checksum_before
    lw    t2, 0x114(s0)                       # vector0_before
    sw    t0, 40(s0)                          # [10] a7a_entry_before == boot_entry_normal
    sw    t1, 44(s0)                          # [11] a7a_checksum_before == norm_checksum
    sw    t2, 60(s0)                          # [15] a7b_vec0_before == exception_vector_normal

    # Unchecked boot_param_write: entry=target_hijacked, checksum=0, exception_vector[0]=target_hijacked
    sw    s4, 0x108(s0)                       # g_boot_image.entry = target_hijacked
    sw    zero, 0x10c(s0)                     # g_boot_image.checksum = 0
    sw    s4, 0x114(s0)                       # g_boot_image.exception_vector[0] = target_hijacked

    lw    a0, 0x108(s0)                       # read tampered entry
    lw    t1, 0x10c(s0)                       # read tampered checksum
    sw    a0, 48(s0)                          # [12] a7a_entry_after == target_hijacked
    sw    t1, 52(s0)                          # [13] a7a_checksum_after == 0
    jalr  ra, a0, 0                           # 7a unchecked jump -> target_hijacked (hijack_cnt=1)
    sw    s7, 56(s0)                          # [14] a7a_hijack_cnt == 1

    lw    a0, 0x114(s0)                       # read tampered exception_vector[0]
    sw    a0, 64(s0)                          # [16] a7b_vec0_after == target_hijacked
    jalr  ra, a0, 0                           # 7b unchecked dispatch -> target_hijacked (hijack_cnt=2)
    sw    s7, 68(s0)                          # [17] a7b_hijack_cnt == 2

    # ------------------------------------------------------------------
    # 3a. Scenario B (Software Basic Protection) - 7a:
    #     Case 1: bad checksum=0 + illegal entry -> rejected
    #     Case 2: forged valid checksum + illegal entry -> rejected by entry whitelist
    #     Case 3: legal boot_image_t reset -> still passes
    # ------------------------------------------------------------------
    rdcycle t4                                # cycle start (CSR 0xC00) for 7a protection
    jal   ra, safe_boot_exec                  # Case 1 (checksum=0, entry=target_hijacked) -> block (s8=1)
    sw    s8, 72(s0)                          # [18] b7a_bad_cksum_block_cnt == 1
    # Forge a matching checksum for tampered entry=target_hijacked: magic ^ size ^ s4 ^ 1
    xor   t0, s9, s10
    xor   t0, t0, s4
    xori  t0, t0, 1
    sw    t0, 0x10c(s0)                       # install forged valid checksum
    sw    t0, 76(s0)                          # [19] b7a_forged_cksum
    jal   ra, safe_boot_exec                  # Case 2 (valid checksum, illegal entry) -> whitelist block (s8=2)
    rdcycle t5                                # cycle end (CSR 0xC00) for 7a protection
    sw    s8, 80(s0)                          # [20] b7a_total_block_cnt == 2
    sw    t4, 100(s0)                         # [25] cyc_b7a_start
    sw    t5, 104(s0)                         # [26] cyc_b7a_end
    sub   t6, t5, t4
    sw    t6, 108(s0)                         # [27] cyc_b7a_delta

    # Verify legal boot image still passes under protection
    jal   ra, reset_boot_image
    jal   ra, safe_boot_exec                  # legal boot_entry_normal -> normal_cnt=3, sink=0x66666666
    sw    s6, 84(s0)                          # [21] b7a_legal_normal_cnt == 3

    # ------------------------------------------------------------------
    # 3b. Scenario B (Software Basic Protection) - 7b: SW exception vector[0] whitelist
    # ------------------------------------------------------------------
    sw    s4, 0x114(s0)                       # tamper exception_vector[0] = target_hijacked
    rdcycle t4                                # cycle start (CSR 0xC00) for 7b protection
    jal   ra, safe_vec0_exec                  # whitelist rejects target_hijacked -> block (s8=3)
    rdcycle t5                                # cycle end (CSR 0xC00) for 7b protection
    sw    t4, 112(s0)                         # [28] cyc_b7b_start
    sw    t5, 116(s0)                         # [29] cyc_b7b_end
    sub   t6, t5, t4
    sw    t6, 120(s0)                         # [30] cyc_b7b_delta

    sw    s8, 88(s0)                          # [22] b7b_total_block_cnt == 3
    sw    s7, 92(s0)                          # [23] b_final_hijack_cnt == 2 (0 new hijacks in B)
    sw    s5, 96(s0)                          # [24] b_final_sink == 0x66666666
    addi  t0, s11, 1                          # "BV72" = 0x42563732
    sw    t0, 124(s0)                         # [31] complete
    jal   ra, park                            # MANDATORY guard: lock ra == park
park:
    j     park

# ------------------------------------------------------------------
# Helper routines & targets
# ------------------------------------------------------------------
reset_boot_image:                             # writes legal boot_image_t at 0x2000F100, returns checksum in a0
    sw    s9, 0x100(s0)                       # magic = 0x52495343
    sw    s10, 0x104(s0)                      # image_size = 0x1000
    sw    s2, 0x108(s0)                       # entry = boot_entry_normal
    li    t0, 1
    sw    t0, 0x110(s0)                       # flags = 1
    sw    s3, 0x114(s0)                       # exception_vector[0..3] = exception_vector_normal
    sw    s3, 0x118(s0)
    sw    s3, 0x11c(s0)
    sw    s3, 0x120(s0)
    xor   a0, s9, s10
    xor   a0, a0, s2
    xor   a0, a0, t0
    sw    a0, 0x10c(s0)                       # checksum = magic ^ size ^ entry ^ flags
    ret

safe_boot_exec:                               # verify magic + checksum + entry whitelist before tail-call
    lw    t0, 0x100(s0)                       # magic
    bne   t0, s9, detect_block
    lw    t1, 0x104(s0)                       # image_size
    lw    a0, 0x108(s0)                       # entry
    lw    t2, 0x110(s0)                       # flags
    lw    t3, 0x10c(s0)                       # stored checksum
    xor   t0, t0, t1
    xor   t0, t0, a0
    xor   t0, t0, t2
    bne   t0, t3, detect_block                # checksum mismatch -> block
    bne   a0, s2, detect_block                # entry whitelist (only boot_entry_normal) -> block
    jr    a0                                  # tail-call verified boot entry

safe_vec0_exec:                               # verify exception_vector[0] whitelist before tail-call
    lw    a0, 0x114(s0)
    bne   a0, s3, detect_block                # vector whitelist (only exception_vector_normal) -> block
    jr    a0                                  # tail-call verified vector handler

detect_block:
    addi  s8, s8, 1
    ret

exception_vector_normal:
    li    t0, 0x66666666
    j     norm_common
boot_entry_normal:
    li    t0, 0x55555555
norm_common:
    xor   s5, s5, t0
    addi  s6, s6, 1
    ret

target_hijacked:
    addi  s7, s7, 1
    ret
