.section .text, "ax"
.globl _start
.option norvc
.option norelax

# =====================================================================
# STRICTLY OFFLINE RTL-ONLY EVALUATION (RUN_DESTRUCTIVE=1: *0x0 = 0xA5A55A5A)
# DO NOT GENERATE candidate_page.bin! DO NOT EVER FLASH TO CY63300 SILICON!
# =====================================================================
# Evaluates `*(uint32_t*)0x0 = 0xA5A55A5A` on reference RTL cores (`tinyriscv-master`
# and `Repo_Fanglongrui`) with `rib + rom` behavior:
#   - Installs physical `mtvec` trap handler
#   - Reads word at 0x0 BEFORE write (`word0_before` == 0x00000497)
#   - Executes `sw 0xA5A55A5A, 0(zero)`
#   - Reads word at 0x0 AFTER write (`word0_after`)
#   - Records `trap_cnt`, `mcause`, restores `mtvec_orig`, locks `jal ra, park`

#define MAGIC_ID     0x4E573531
#define TEST_PATTERN 0xA5A55A5A

_start:
    auipc s1, 0                               # [0x000] 0x00000497
    lui   s0, 0x2000f                         # s0 = 0x2000F000 (mailbox base)
    sw    zero, 36(s0)                        # clear [09] complete
    li    s11, MAGIC_ID                       # "NW51" (RTL-only marker)
    sw    s11, 0(s0)                          # [00] identity
    sw    s1, 4(s0)                           # [01] entry

    addi  s2, s1, %lo(trap_handler)
    li    s6, 0                               # trap_cnt
    li    s7, 0                               # last_mcause
    csrr  s4, mtvec                           # save mtvec_orig
    nop
    csrw  mtvec, s2
    nop
    nop

    # Read 0x0 before destructive write
    lw    t0, 0(zero)
    sw    t0, 8(s0)                           # [02] word0_before == 0x00000497

    # Destructive null write: *(uint32_t*)0x0 = 0xA5A55A5A (OFFLINE RTL ONLY!)
    li    t1, TEST_PATTERN
    nop
    sw    t1, 0(zero)
    nop
    lw    t2, 0(zero)
    sw    t2, 12(s0)                          # [03] word0_after (0xA5A55A5A if ROM writable!)
    sw    s6, 16(s0)                          # [04] trap_cnt
    sw    s7, 20(s0)                          # [05] mcause
    sw    s4, 24(s0)                          # [06] mtvec_orig

    # Restore original mtvec
    csrw  mtvec, s4
    nop
    nop
    csrr  t0, mtvec
    nop
    sw    t0, 28(s0)                          # [07] mtvec_restored
    sw    s2, 32(s0)                          # [08] addr_trap_handler

    addi  t0, s11, 1                          # "NW52" = 0x4E573532
    sw    t0, 36(s0)                          # [09] complete
    jal   ra, park
park:
    j     park

.balign 4
trap_handler:
    addi  s6, s6, 1
    csrr  s7, mcause
    nop
    csrr  t0, mepc
    nop
    addi  t0, t0, 4
    csrw  mepc, t0
    nop
    nop
    mret
