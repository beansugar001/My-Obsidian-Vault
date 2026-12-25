# R15.3 Independent Coexistence Test:
#   16 KiB Dynamic HAT Pool [0x20000000, 0x20004000) + 32 KiB Static RO Input [0x20004000, 0x2000C000)
#   + Output [0x2000C000, 0x2000C800) + Mask RO [0x2000C800, 0x2000CC00)
#   + Stack [0x2000D000, 0x2000E000) + Mailbox [0x2000F000, 0x2000F400)

.macro REGOBJ_RW rd, rs1, rs2
    .insn r 0x0b, 4, 1, \rd, \rs1, \rs2
.endm
.macro REGOBJ_RO rd, rs1, rs2
    .insn r 0x0b, 4, 0, \rd, \rs1, \rs2
.endm
.macro HALLOC rd, rs1, rs2
    .insn r 0x0b, 1, 0, \rd, \rs1, \rs2
.endm
.macro HFREE rs1
    .insn r 0x0b, 2, 0, x0, \rs1, x0
.endm

.section .init, "ax"
.global _start
_start:
    # Pre-init 32 KiB Static RO Input [0x20004000, 0x2000C000) sentinels before lock
    li t0, 0x20004000
    li t1, 0xC0E40000
    sw t1, 0(t0)
    li t0, 0x20007FFC
    li t1, 0xC0E7FFFC
    sw t1, 0(t0)
    li t0, 0x20008000
    li t1, 0xC0E80000
    sw t1, 0(t0)
    li t0, 0x2000BFFC
    li t1, 0xC0EBFFFC
    sw t1, 0(t0)

    # Mask RO sentinel at 0x2000C800
    li t0, 0x2000C800
    li t1, 0xC0EC8000
    sw t1, 0(t0)

    # Install mtvec
    la t0, trap_handler
    csrw mtvec, t0

    # Register static regions before lock
    li t0, 0x2000F000
    li t1, 0x0400
    REGOBJ_RW s10, t0, t1       # Mailbox

    li t0, 0x20004000
    li t1, 0x8000
    REGOBJ_RO s1, t0, t1        # 32 KiB Static Input [0x20004000, 0x2000C000)

    li t0, 0x2000C000
    li t1, 0x0800
    REGOBJ_RW s2, t0, t1        # 2 KiB Output [0x2000C000, 0x2000C800)

    li t0, 0x2000C800
    li t1, 0x0400
    REGOBJ_RO s3, t0, t1        # 1 KiB Mask RO [0x2000C800, 0x2000CC00)

    li t0, 0x2000D000
    li t1, 0x1000
    REGOBJ_RW sp, t0, t1        # 4 KiB Stack [0x2000D000, 0x2000E000)
    li t2, 0x1000
    add sp, sp, t2

    sw zero, 0(s10)
    sw zero, 4(s10)
    sw zero, 8(s10)
    sw zero, 12(s10)
    li s11, 0

#ifndef BASE_ONLY
    li t0, 3
    csrw 0x803, t0
    csrr t1, 0x803
    sw t1, 28(s10)
    li t2, 3
    bne t1, t2, fail_x0
#endif

    # 1. Verify both halves & 16 KiB boundary of 32 KiB static input BEFORE heap activity
    lw a0, 0(s1)
    li t0, 0xC0E40000
    bne a0, t0, fail_x1
    li t2, 0x3FFC
    add s4, s1, t2              # 0x20007FFC
    lw a1, 0(s4)
    li t0, 0xC0E7FFFC
    bne a1, t0, fail_x1
    li t2, 0x4000
    add s5, s1, t2              # 0x20008000
    lw a2, 0(s5)
    li t0, 0xC0E80000
    bne a2, t0, fail_x1
    li t2, 0x7FFC
    add s6, s1, t2              # 0x2000BFFC
    lw a3, 0(s6)
    li t0, 0xC0EBFFFC
    bne a3, t0, fail_x1

    # 2. Perform real dynamic HALLOC, R/W, HFREE, quarantine FIFO eviction & reuse in [0x20000000, 0x20004000)
#ifndef BASE_ONLY
    li a0, 64
    li a1, 1
    HALLOC s7, a0, a1           # 0x20000000
    li t0, 0xC0E01111
    sw t0, 0(s7)
    lw t1, 0(s7)
    bne t0, t1, fail_x2
    HFREE s7

    li s8, 8
cx_qloop:
    li a0, 64
    li a1, 2
    HALLOC s9, a0, a1
    li t0, 0xC0E02222
    sw t0, 0(s9)
    HFREE s9
    addi s8, s8, -1
    bnez s8, cx_qloop

    li a0, 64
    li a1, 3
    HALLOC s8, a0, a1           # Reuses 0x20000000 with gen=2
    sw s8, 44(s10)
    bne s8, s7, fail_x2
    li t0, 0xC0E03333
    sw t0, 0(s8)
    lw t1, 0(s8)
    bne t0, t1, fail_x2

    # Stale heap pointer s7 -> ERR_GEN_MISMATCH (12)
    li a5, 0xCAFE00C2
    mv t4, s11
    lw a5, 0(s7)
    addi t4, t4, 1
    bne s11, t4, fail_x2
    li t3, 0xCAFE00C2
    bne a5, t3, fail_x2

    # Attempt RO write on 32 KiB static input -> ERR_RO_WRITE (13)
    li t1, 0xBAD000C3
    mv t4, s11
    sw t1, 0(s1)
    addi t4, t4, 1
    bne s11, t4, fail_x3

    # Attempt OOB read past 32 KiB static input (0x2000C000 via s1) -> ERR_INVALID_PTR (10)
    li t2, 0x8000
    add s9, s1, t2
    li a5, 0xCAFE00C3
    mv t4, s11
    lw a5, 0(s9)
    addi t4, t4, 1
    bne s11, t4, fail_x3
    li t3, 0xCAFE00C3
    bne a5, t3, fail_x3
#endif

    # 3. Re-verify 32 KiB static input completely intact AFTER heap allocation/free/reuse!
    lw a0, 0(s1)
    li t0, 0xC0E40000
    bne a0, t0, fail_x4
    lw a1, 0(s4)
    li t0, 0xC0E7FFFC
    bne a1, t0, fail_x4
    lw a2, 0(s5)
    li t0, 0xC0E80000
    bne a2, t0, fail_x4
    lw a3, 0(s6)
    li t0, 0xC0EBFFFC
    bne a3, t0, fail_x4

    # 4. Output, Mask RO, and Stack legal R/W
    li t0, 0xC0EC0000
    sw t0, 0(s2)
    lw t1, 0(s2)
    bne t0, t1, fail_x4
    lw t2, 0(s3)
    li t3, 0xC0EC8000
    bne t2, t3, fail_x4
    addi sp, sp, -16
    li t0, 0xC0ED0000
    sw t0, 0(sp)
    lw t1, 0(sp)
    addi sp, sp, 16
    bne t0, t1, fail_x4

    # Committed completion
    li t0, 0x52313543           # "R15C"
    sw t0, 0(s10)
    sw zero, 8(s10)
    sw s11, 12(s10)
    li t1, 0xCAFEBABE
    sw t1, 4(s10)
done_loop:
    j done_loop

.align 2
trap_handler:
    csrr t6, 0x7c7
    addi s11, s11, 1
    sw s11, 12(s10)
    sw t5,  16(s10)
    sw t6,  20(s10)
    addi t5, t5, 4
    jr t5

fail_x0: li t0, 0xE0; j fw_fail
fail_x1: li t0, 0xE1; j fw_fail
fail_x2: li t0, 0xE2; j fw_fail
fail_x3: li t0, 0xE3; j fw_fail
fail_x4: li t0, 0xE4; j fw_fail

fw_fail:
    sw t0, 8(s10)
    li t1, 0xDEADFACE
    sw t1, 4(s10)
fail_loop:
    j fail_loop
