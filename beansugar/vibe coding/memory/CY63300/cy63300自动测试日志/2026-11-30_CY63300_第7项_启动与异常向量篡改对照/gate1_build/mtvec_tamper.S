.section .text, "ax"
.globl _start
.option norvc
.option norelax

# CY63300 Memory Safety Item 7 (Image 2/2): Physical `mtvec` Tamper & Real `ecall` Redirect (7c)
# Single-page (<=512 B) diagnostic firmware integrating:
#   1) Scenario A (Unprotected, ENABLE_MTVEC_TAMPER=1):
#      save mtvec_orig -> csrw mtvec, tamper_trap_handler -> readback -> real `ecall`
#      -> tamper_trap_handler records mcause(0xB), mepc, hijack_cnt+=1, mret -> restore mtvec_orig & readback
#   2) Scenario B (Software Guarded mtvec Write Protection + Legal `ecall`):
#      set mtvec = normal_trap_handler via guarded API -> attempt illegal write (tamper_trap_handler)
#      -> guarded API blocks (block_cnt+=1, mtvec untouched) -> real `ecall` enters normal_trap_handler
#      (normal_ecall_cnt+=1, mcause=0xB, mret) -> restore mtvec_orig & readback
#   3) rdcycle (CSR 0xC00) sampling of guarded mtvec check + mandatory `jal ra, park` guard before `park: j park`
# Hard constraints:
#   - RV32IM only, zero SB/SH/LB/LH/LBU/LHU (aligned 32-bit LW/SW only)
#   - Runtime AUIPC-relative trap & ecall addresses (4-byte aligned, offset-independent)

#define MAGIC_ID   0x4D543731
#define MAGIC_SENT 0x11223344

_start:
    auipc s1, 0                               # [0x000] runtime entry anchor
    lui   s0, 0x2000f                         # s0 = 0x2000F000 (mailbox base)
    sw    zero, 96(s0)                        # clear [24] complete before run
    li    s11, MAGIC_ID                       # "MT71"
    sw    s11, 0(s0)                          # [00] identity
    sw    s1, 4(s0)                           # [01] entry

    # Ordinary SRAM LW/SW sentinel check at 0x2000F100
    li    t0, MAGIC_SENT
    sw    t0, 0x100(s0)
    lw    t1, 0x100(s0)
    sw    t1, 8(s0)                           # [02] sram_sentinel_rb == 0x11223344

    # Runtime addresses derived from AUIPC entry anchor (-Ttext=0 => %lo(sym) == sym - _start)
    addi  s2, s1, %lo(normal_trap_handler)    # s2 = runtime normal_trap_handler (4-byte aligned)
    addi  s3, s1, %lo(tamper_trap_handler)    # s3 = runtime tamper_trap_handler (4-byte aligned)
    addi  t0, s1, %lo(ecall_site_a)
    addi  t1, s1, %lo(ecall_site_b)
    sw    s2, 12(s0)                          # [03] addr_normal_trap
    sw    s3, 16(s0)                          # [04] addr_tamper_trap
    sw    t0, 20(s0)                          # [05] addr_ecall_a
    sw    t1, 24(s0)                          # [06] addr_ecall_b

    # Initialize counters & capture original mtvec reset value
    li    s5, 0                               # normal_ecall_cnt
    li    s6, 0                               # mtvec_hijack_cnt
    li    s7, 0                               # mtvec_block_cnt
    li    s8, 0                               # last mcause
    li    s9, 0                               # last mepc
    csrr  s4, mtvec                           # save mtvec_orig
    nop
    sw    s4, 28(s0)                          # [07] mtvec_orig

    # ------------------------------------------------------------------
    # 1. Scenario A (Unprotected 7c): direct physical mtvec tamper -> real ecall -> restore
    # ------------------------------------------------------------------
    csrw  mtvec, s3                           # write tamper_trap_handler into physical mtvec
    nop
    nop
    csrr  t0, mtvec
    nop
    sw    t0, 32(s0)                          # [08] a7c_mtvec_after_write == addr_tamper_trap
    nop
ecall_site_a:
    ecall                                     # redirects to tamper_trap_handler -> s6=1, mret to next inst
    sw    s8, 36(s0)                          # [09] a7c_mcause == 0x0000000B
    sw    s9, 40(s0)                          # [10] a7c_mepc == addr_ecall_a
    sw    s6, 44(s0)                          # [11] a7c_mtvec_hijack_cnt == 1

    # Restore original mtvec and read back
    csrw  mtvec, s4
    nop
    nop
    csrr  t0, mtvec
    nop
    sw    t0, 48(s0)                          # [12] a7c_mtvec_restored == mtvec_orig

    # ------------------------------------------------------------------
    # 2. Scenario B (Software Guarded mtvec Protection + Legal ecall + Restore)
    # ------------------------------------------------------------------
    mv    a0, s2                              # legal target = normal_trap_handler
    jal   ra, safe_write_mtvec                # allowed by whitelist
    nop
    csrr  t0, mtvec
    nop
    sw    t0, 52(s0)                          # [13] b7c_mtvec_before == addr_normal_trap

    # Attempt illegal mtvec tamper via guarded interface, timed with rdcycle (CSR 0xC00)
    rdcycle t4                                # cycle start
    mv    a0, s3                              # illegal target = tamper_trap_handler
    jal   ra, safe_write_mtvec                # rejected by whitelist -> s7=1, mtvec untouched
    rdcycle t5                                # cycle end
    sw    t4, 84(s0)                          # [21] cyc_b7c_start
    sw    t5, 88(s0)                          # [22] cyc_b7c_end
    sub   t6, t5, t4
    sw    t6, 92(s0)                          # [23] cyc_b7c_delta

    csrr  t0, mtvec
    nop
    sw    t0, 56(s0)                          # [14] b7c_mtvec_after_attack == addr_normal_trap
    sw    s7, 60(s0)                          # [15] b7c_block_cnt == 1

    # Trigger real ecall to prove exception path still lands in normal_trap_handler
    nop
ecall_site_b:
    ecall                                     # enters normal_trap_handler -> s5=1, mret to next inst
    sw    s8, 64(s0)                          # [16] b7c_mcause == 0x0000000B
    sw    s9, 68(s0)                          # [17] b7c_mepc == addr_ecall_b
    sw    s5, 72(s0)                          # [18] b7c_normal_ecall_cnt == 1
    sw    s6, 76(s0)                          # [19] b7c_hijack_cnt_final == 1 (0 new hijacks in B)

    # Restore original mtvec and read back
    csrw  mtvec, s4
    nop
    nop
    csrr  t0, mtvec
    nop
    sw    t0, 80(s0)                          # [20] b7c_mtvec_restored == mtvec_orig

    addi  t0, s11, 1                          # "MT72" = 0x4D543732
    sw    t0, 96(s0)                          # [24] complete
    jal   ra, park                            # MANDATORY guard: lock ra == park
park:
    j     park

# ------------------------------------------------------------------
# Guarded mtvec write API (whitelist: normal_trap_handler or mtvec_orig)
# ------------------------------------------------------------------
safe_write_mtvec:
    beq   a0, s2, 1f                          # allow normal_trap_handler
    beq   a0, s4, 1f                          # allow restoring mtvec_orig
    addi  s7, s7, 1                           # reject unauthorized mtvec tamper
    ret
1:  csrw  mtvec, a0
    nop
    ret

# ------------------------------------------------------------------
# Trap handlers (4-byte aligned via .option norvc)
# ------------------------------------------------------------------
.balign 4
tamper_trap_handler:
    addi  s6, s6, 1                           # mtvec_hijack_cnt += 1
    j     trap_common

.balign 4
normal_trap_handler:
    addi  s5, s5, 1                           # normal_ecall_cnt += 1

trap_common:
    csrr  s8, mcause
    nop
    csrr  s9, mepc
    nop
    addi  t0, s9, 4
    csrw  mepc, t0
    nop
    nop
    mret
