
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
    /* Empty loop (K=16) */
    li   t0, 16
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured K=16 fresh free-pool halloc */
    li   t0, 16
    li   a5, 1
    li   x31, 3
20: HALLOC s0, a0, a1
    beqz s0, 29f
    addi t0, t0, -1
    bnez t0, 20b
    j    28f
29: li   a5, 0
28: li   x31, 4
    li   x28, 16
    mv   x29, a5
    mv   x27, s0

    li x31, 5
99: j 99b
