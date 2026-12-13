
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
    li   s4, 0x2000F000
    li   t0, 0
    li   t1, 1
12: HALLOC s0, a0, a1
    slli a3, t0, 2
    add  a3, s4, a3
    sw   s0, 0(a3)
    addi t0, t0, 1
    blt  t0, t1, 12b

    /* Empty loop (matching exact address load loop without HFREE) */
    li   t0, 0
    li   t1, 1
    li   x31, 1
10: slli a3, t0, 2
    add  a3, s4, a3
    lw   t2, 0(a3)
    addi t0, t0, 1
    blt  t0, t1, 10b
    li   x31, 2

    /* Measured K=1 normal HFREE */
    li   t0, 0
    li   t1, 1
    li   x31, 3
20: slli a3, t0, 2
    add  a3, s4, a3
    lw   t2, 0(a3)
    HFREE t2
    addi t0, t0, 1
    blt  t0, t1, 20b
    li   x31, 4
    li   x28, 1
    li   x29, 1
    mv   x27, t2

    li x31, 5
99: j 99b
