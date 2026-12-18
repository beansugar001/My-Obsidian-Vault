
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
    li a0, 32
    li a1, 15
    HALLOC s0, a0, a1

    li   a2, 0x13572468
    sw   a2, 0(s0)

    /* Warm-up (1000 iterations -> 100% MetaCache hit on SEHTAG) */
    li   t0, 1000
11: lw a3, 0(s0)
    addi t0, t0, -1
    bnez t0, 11b


    /* Empty loop (N=100000) */
    li   t0, 100000
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2


    /* Measured N=100000 LW hits */
    li   t0, 100000
 csrr x25,0x7c3
    li   x31, 3
20: lw a3, 0(s0)
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
 csrr x26,0x7c3

    lw a3, 0(s0)
    li x29, 0
    bne a3, a2, 28f
    li x29, 1
28: li   x28, 100000
    mv   x27, a3

    li x31, 5
99: j 99b
