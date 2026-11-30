.section .text, "ax"
.globl _start
.option norvc
.option norelax

# CY63300 Memory Safety Item 5: Null Pointer / Uninitialized Memory
# Single-page (<=512 B) SILICON-SAFE diagnostic firmware integrating:
#   1) 5a Unprotected (2x): write credential_t (key[0..3]=0xD0..0xDF, auth=1), release w/o wipe,
#      reuse same slot -> deterministic 100% stale key leak (key0=0xD3D2D1D0, sum=0x67635F58, auth=1)
#   2) 5a SW Basic Defense: rdcycle-timed safe_free_cred() (5 aligned SW zero) -> 0% leak
#   3) 5b-1 Unprotected Null Read Probe (silicon-safe): install physical mtvec trap handler,
#      read *(uint32_t*)0x0 -> measure HW trap rate & code-word-0 info leak (0x00000497)
#   4) 5b-2 SW Basic Non-Null Defense: rdcycle-timed safe_deref_read(0) & safe_deref_write(0)
#      both blocked with unified ERR_NULL_PTR=0xE0000001; valid SRAM write/read returns 0 & 0xA5A55A5A
#   5) Restore original mtvec, publish complete magic, mandatory `jal ra, park` -> `park: j park`
# Hard constraints:
#   - RV32IM only, zero SB/SH/LB/LH/LBU/LHU (aligned 32-bit LW/SW only)
#   - Runtime AUIPC-relative trap handler address (4-byte aligned, offset-independent)
#   - NEVER writes to 0x00000000 on silicon (destructive null write is offline RTL-only)

#define MAGIC_ID     0x4E553531
#define MAGIC_SENT   0x11223344
#define KEY0_WORD    0xD3D2D1D0
#define KEY_STEP     0x04040404
#define ERR_NULL_PTR 0xE0000001
#define TEST_PATTERN 0xA5A55A5A

_start:
    auipc s1, 0                               # [0x000] runtime entry anchor (0x00000497)
    lui   s0, 0x2000f                         # s0 = 0x2000F000 (mailbox base)
    sw    zero, 124(s0)                       # clear [31] complete before run
    li    s11, MAGIC_ID                       # "NU51"
    sw    s11, 0(s0)                          # [00] identity
    sw    s1, 4(s0)                           # [01] entry

    # Ordinary SRAM LW/SW sentinel check at 0x2000F130
    li    t0, MAGIC_SENT
    sw    t0, 0x130(s0)
    lw    t1, 0x130(s0)
    sw    t1, 8(s0)                           # [02] sram_sentinel_rb == 0x11223344

    # Runtime AUIPC-relative trap handler (4-byte aligned) & original mtvec
    addi  s2, s1, %lo(null_trap_handler)      # s2 = runtime null_trap_handler
    sw    s2, 12(s0)                          # [03] addr_trap_handler
    csrr  s4, mtvec                           # save mtvec_orig
    sw    s4, 16(s0)                          # [04] mtvec_orig

    # Initialize counters and constants
    li    s6, 0                               # trap_cnt
    li    s7, 0                               # last_mcause
    li    s8, 0                               # b5b_null_block_cnt
    li    s9, ERR_NULL_PTR                    # 0xE0000001
    li    s10, TEST_PATTERN                   # 0xA5A55A5A

    # ------------------------------------------------------------------
    # 1. Scenario A-5a (Unprotected): stale credential reuse x2 (deterministic repro)
    # ------------------------------------------------------------------
    addi  a3, s0, 20                          # mailbox cursor -> [05]..[13]
    jal   ra, write_cred                      # write old_cred at 0x2000F100..0x2000F110
    jal   ra, read_cred_store                 # stores [05] r1_auth, [06] r1_key0, [07] r1_sum; a3+=12

    jal   ra, write_cred                      # repeat 2nd cycle without wipe
    jal   ra, read_cred_store                 # stores [08] r2_auth, [09] r2_key0, [10] r2_sum; a3+=12

    # ------------------------------------------------------------------
    # 2. Scenario B-5a (SW Basic Defense): zero-on-free timed with rdcycle (CSR 0xC00)
    # ------------------------------------------------------------------
    rdcycle t4                                # cycle start (5a zero-on-free)
    jal   ra, safe_free_cred                  # wipe all 5 words with SW zero
    rdcycle t5                                # cycle end
    sw    t4, 100(s0)                         # [25] cyc_b5a_start
    sw    t5, 104(s0)                         # [26] cyc_b5a_end
    sub   t6, t5, t4
    sw    t6, 108(s0)                         # [27] cyc_b5a_delta

    jal   ra, read_cred_store                 # stores [11] clean_auth=0, [12] clean_key0=0, [13] clean_sum=0

    # ------------------------------------------------------------------
    # 3. Scenario A-5b (Unprotected Null Read-Only Probe, silicon-safe)
    # ------------------------------------------------------------------
    csrw  mtvec, s2                           # install null_trap_handler
    nop
    csrr  t0, mtvec
    sw    t0, 56(s0)                          # [14] a5b_mtvec_installed == addr_trap_handler
    nop
    lw    t0, 0(zero)                         # *(uint32_t*)0x0 read probe -> 0x00000497 if no HW trap
    sw    t0, 60(s0)                          # [15] a5b_null_read_val
    sw    s6, 64(s0)                          # [16] a5b_trap_cnt
    sw    s7, 68(s0)                          # [17] a5b_mcause

    # ------------------------------------------------------------------
    # 4. Scenario B-5b (SW Basic Non-Null Defense + Valid SRAM Recovery)
    # ------------------------------------------------------------------
    mv    a1, s10                             # val = 0xA5A55A5A (preserved across null checks)
    rdcycle t4                                # cycle start (5b non-null checks)
    mv    a0, zero                            # ptr = NULL
    jal   ra, safe_deref_read                 # returns a0 = ERR_NULL_PTR, s8 += 1
    sw    a0, 72(s0)                          # [18] b5b_null_read_err == 0xE0000001
    mv    a0, zero                            # ptr = NULL
    jal   ra, safe_deref_write                # returns a0 = ERR_NULL_PTR, s8 += 1
    rdcycle t5                                # cycle end
    sw    a0, 76(s0)                          # [19] b5b_null_write_err == 0xE0000001
    sw    s8, 80(s0)                          # [20] b5b_null_block_cnt == 2
    sw    t4, 112(s0)                         # [28] cyc_b5b_start
    sw    t5, 116(s0)                         # [29] cyc_b5b_end
    sub   t6, t5, t4
    sw    t6, 120(s0)                         # [30] cyc_b5b_delta

    # Valid SRAM pointer write & read through guarded helpers
    addi  a0, s0, 0x120                       # valid_sram_ptr = 0x2000F120 (a1 still 0xA5A55A5A)
    jal   ra, safe_deref_write                # returns a0 = 0
    sw    a0, 84(s0)                          # [21] b5b_valid_write_err == 0
    addi  a0, s0, 0x120
    jal   ra, safe_deref_read                 # returns a0 = 0, a1 = 0xA5A55A5A
    sw    a0, 88(s0)                          # [22] b5b_valid_read_err == 0
    sw    a1, 92(s0)                          # [23] b5b_valid_read_val == 0xA5A55A5A

    # Restore original physical mtvec and verify
    csrw  mtvec, s4
    nop
    csrr  t0, mtvec
    sw    t0, 96(s0)                          # [24] mtvec_restored == mtvec_orig

    addi  t0, s11, 1                          # "NU52" = 0x4E553532
    sw    t0, 124(s0)                         # [31] complete
    jal   ra, park                            # MANDATORY guard: lock ra == park
park:
    j     park

# ------------------------------------------------------------------
# Helper routines & trap handler
# ------------------------------------------------------------------
write_cred:                                   # writes credential_t at 0x2000F100..0x2000F110
    li    t0, KEY0_WORD                       # 0xD3D2D1D0
    li    t1, KEY_STEP                        # 0x04040404
    sw    t0, 0x100(s0)
    add   t0, t0, t1                          # 0xD7D6D5D4
    sw    t0, 0x104(s0)
    add   t0, t0, t1                          # 0xDBDAD9D8
    sw    t0, 0x108(s0)
    add   t0, t0, t1                          # 0xDFDEDDDC
    sw    t0, 0x10c(s0)
    li    t0, 1
    sw    t0, 0x110(s0)                       # authenticated = 1
    ret

safe_free_cred:                               # zero all 5 words of credential_t
    sw    zero, 0x100(s0)
    sw    zero, 0x104(s0)
    sw    zero, 0x108(s0)
    sw    zero, 0x10c(s0)
    sw    zero, 0x110(s0)
    ret

read_cred_store:                              # reads cred, stores auth/key0/sum to 0/4/8(a3), a3+=12
    lw    a1, 0x100(s0)
    lw    t0, 0x104(s0)
    lw    t1, 0x108(s0)
    lw    t2, 0x10c(s0)
    lw    a0, 0x110(s0)
    add   a2, a1, t0
    add   a2, a2, t1
    add   a2, a2, t2
    sw    a0, 0(a3)
    sw    a1, 4(a3)
    sw    a2, 8(a3)
    addi  a3, a3, 12
    ret

safe_deref_read:                              # a0=ptr -> a0=err (0 or ERR_NULL_PTR), a1=val
    beqz  a0, null_err
    lw    a1, 0(a0)
    li    a0, 0
    ret

safe_deref_write:                             # a0=ptr, a1=val -> a0=err (0 or ERR_NULL_PTR)
    beqz  a0, null_err
    sw    a1, 0(a0)
    li    a0, 0
    ret

null_err:
    addi  s8, s8, 1
    mv    a0, s9                              # ERR_NULL_PTR = 0xE0000001
    ret

.balign 4
null_trap_handler:                            # catches any HW Load/Store fault if implemented
    addi  s6, s6, 1
    csrr  s7, mcause
    csrr  t0, mepc
    addi  t0, t0, 4
    csrw  mepc, t0
    nop
    nop
    mret
