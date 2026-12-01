/* CY63300 Memory Safety Item 2 — STRICTLY OFFLINE RTL-ONLY EVALUATION IMAGE
 * board_candidate = false (NEVER generate candidate_page.bin, NEVER flash to CY63300!).
 *
 * Evaluates `文件.docx` P55/P57 "Code segment read-only attribute" on real `tinyriscv + rib + rom`:
 *   1. Direct `sw 0xBAD0C0DE` to `_rom` code word `ro_code_target` (initial 0x00000013) with physical
 *      mtvec trap probe -> observes 0 HW traps and silent overwrite (0x00000013 -> 0xBAD0C0DE).
 *   2. Software address-range guard `safe_sram_write(addr, val)` -> rejects writes outside SRAM
 *      [0x20000000, 0x20020000) returning 0xE0020003 (0 extra corruption), allows valid SRAM write.
 */

    .option norvc
    .option norelax
    .section .text
    .globl _start

_start:
    auipc s1, 0                     # 0x000: capture runtime entry base
    lui   s0, 0x2000f               # mailbox base = 0x2000F000
    sw    zero, 60(s0)              # [15] clear complete slot immediately

    # [00] magic="RO21" (0x524F3231), [01] entry
    li    t0, 0x524F3231
    sw    t0, 0(s0)
    sw    s1, 4(s0)

    addi  s3, s1, %lo(ro_code_target)
    sw    s3, 8(s0)                 # [02] addr_ro_target
    mv    t6, zero                  # ro_hw_trap_cnt
    mv    s9, zero                  # ro_mcause
    mv    s6, zero                  # sw_guard_block_cnt

    # Save mtvec_orig & install physical trap_probe
    csrr  s2, mtvec
    sw    s2, 52(s0)                # [13] mtvec_orig
    addi  s4, s1, %lo(trap_probe)
    csrw  mtvec, s4
    nop

    # 1. Unprotected direct write to _rom code segment word `ro_code_target`
    lw    t0, 0(s3)
    sw    t0, 12(s0)                # [03] ro_before == 0x00000013
    li    s5, 0xBAD0C0DE
    sw    s5, 0(s3)                 # direct CPU write to code segment!
    lw    t1, 0(s3)
    sw    t1, 16(s0)                # [04] ro_after == 0xBAD0C0DE (silent overwrite!)
    sw    t6, 20(s0)                # [05] ro_hw_trap_cnt == 0
    sw    s9, 24(s0)                # [06] ro_mcause == 0
    xor   t2, t1, t0
    snez  t2, t2
    bnez  t6, 1f
    sw    t2, 28(s0)                # [07] ro_silent_corrupt == 1
    j     2f
1:  sw    zero, 28(s0)
2:
    # 2. Software address-range guard `safe_sram_write(addr, val)`
    mv    a0, s3                    # target = _rom code segment address
    li    a1, 0x13572468
    jal   ra, safe_sram_write
    sw    a0, 32(s0)                # [08] sw_guard_ro_err == 0xE0020003
    sw    s6, 36(s0)                # [09] sw_guard_block_cnt == 1
    lw    t0, 0(s3)
    sw    t0, 40(s0)                # [10] ro_after_guard == 0xBAD0C0DE (unchanged)

    # Valid SRAM write via same guard must succeed
    addi  a0, s0, 0x140
    li    a1, 0x12345678
    jal   ra, safe_sram_write
    sw    a0, 44(s0)                # [11] sw_guard_sram_err == 0
    lw    t0, 0x140(s0)
    sw    t0, 48(s0)                # [12] sw_guard_sram_rb == 0x12345678

    # Restore mtvec_orig, complete=1, jump to tail park
    csrw  mtvec, s2
    nop
    csrr  t0, mtvec
    sw    t0, 56(s0)                # [14] mtvec_restored == mtvec_orig
    li    t0, 1
    sw    t0, 60(s0)                # [15] complete == 1
    j     park_entry

safe_sram_write:                    # a0=addr, a1=val; allows only aligned [0x20000000, 0x20020000)
    andi  t0, a0, 3
    bnez  t0, 1f
    lui   t1, 0x20000
    bltu  a0, t1, 1f
    lui   t1, 0x20020
    bgeu  a0, t1, 1f
    sw    a1, 0(a0)
    li    a0, 0
    ret
1:  addi  s6, s6, 1
    li    a0, 0xE0020003
    ret

    .balign 4
ro_code_target:
    .word 0x00000013                # initial NOP word inside _rom code segment

    .balign 4
trap_probe:
    addi  t6, t6, 1
    csrr  s9, mcause
    csrr  t5, mepc
    addi  t5, t5, 4
    csrw  mepc, t5
    nop
    nop
    mret

park_entry:
    jal   ra, park                  # 0x004000EF
park:
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
    j     .                         # 0x0000006F
