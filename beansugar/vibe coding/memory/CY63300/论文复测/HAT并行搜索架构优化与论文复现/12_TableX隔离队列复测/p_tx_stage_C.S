
.section .text
.globl _start
.macro HALLOC rd, rs1, rs2
    .insn r 0x0b, 1, 0, \rd, \rs1, \rs2
.endm
.macro HFREE rs1
    .insn r 0x0b, 2, 0, x0, \rs1, x0
.endm
.macro LDMETA rd, rs1
    .insn r 0x0b, 3, 0, \rd, \rs1, x0
.endm

_start:
    /* Wait 270 cycles for 256-entry HAT INIT FSM to reach IDLE */
    li t0, 70
1:  addi t0, t0, -1
    bnez t0, 1b

    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    HALLOC s2, a0, a1
    HALLOC s3, a0, a1
    HALLOC s4, a0, a1
    HALLOC s5, a0, a1
    HALLOC s6, a0, a1
    HALLOC s7, a0, a1
    HALLOC s8, a0, a1
    li   a2, 0x12345678
    sw   a2, 0(s0)

    HFREE s0
    HFREE s1
    HFREE s2
    HFREE s3
    HFREE s4
    HFREE s5
    HFREE s6
    HFREE s7
    HFREE s8
    li   x31, 1
    li   x31, 2
    li   x31, 3
    HALLOC s9, a0, a1
    li   x31, 4
    /* Verify: s9 == s0 (FIFO reuse A0), write 0xCAFEBABE via s9, attempt stale write via s0 (must be suppressed!), read back s9 == 0xCAFEBABE */
    li   a6, 0xCAFEBABE
    sw   a6, 0(s9)
    li   a3, 0xBAD0DEAD
    sw   a3, 0(s0)
    lw   a7, 0(s9)
    li   x29, 0
    bne  s9, s0, 28f
    bne  a7, a6, 28f
    li   x29, 1
28: li   x28, 1
    mv   x27, a7

    li x31, 5
99: j 99b
