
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
    li   t1, 256
12: HALLOC s0, a0, a1
    slli t2, t0, 2
    add  t2, s4, t2
    sw   s0, 0(t2)
    addi t0, t0, 1
    blt  t0, t1, 12b

    /* Free target slot 224 first, then free slots 248..255 to FIFO-evict target slot! */
    li   a2, 896
    add  a2, s4, a2
    lw   s2, 0(a2)
    HFREE s2
    li   t0, 248
    li   t1, 256
13: slli t2, t0, 2
    add  t2, s4, t2
    lw   s3, 0(t2)
    HFREE s3
    addi t0, t0, 1
    blt  t0, t1, 13b

    li   x31, 1
    li   x31, 2

    li   x31, 3
    HALLOC s1, a0, a1
    li   x31, 4

    li   x29, 0
    bne  s1, s2, 28f
    li   x29, 1
28: li   x28, 1
    mv   x27, s1

    li x31, 5
99: j 99b
