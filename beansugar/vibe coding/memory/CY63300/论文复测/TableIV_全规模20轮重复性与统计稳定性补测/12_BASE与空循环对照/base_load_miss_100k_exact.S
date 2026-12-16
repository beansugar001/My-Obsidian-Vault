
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
    li s0, 0x20000000
    li s1, 0x20000040
    li s2, 0x20000080
    li s3, 0x200000c0
    li s4, 0x20000100
    li s5, 0x20000140
    li s6, 0x20000180
    li s7, 0x200001c0
    li s8, 0x20000200

    li   a2, 0x24681357
    sw a2, 0(s0)
    sw a2, 0(s1)
    sw a2, 0(s2)
    sw a2, 0(s3)
    sw a2, 0(s4)
    sw a2, 0(s5)
    sw a2, 0(s6)
    sw a2, 0(s7)
    sw a2, 0(s8)

    /* Warm-up (112*9 ops) */
    li   t0, 112
11:
    lw a3, 0(s0)
    lw a3, 0(s1)
    lw a3, 0(s2)
    lw a3, 0(s3)
    lw a3, 0(s4)
    lw a3, 0(s5)
    lw a3, 0(s6)
    lw a3, 0(s7)
    lw a3, 0(s8)
    addi t0, t0, -1
    bnez t0, 11b

    /* Empty loop (11111 outer iters) */
    li   t0, 11111
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured 100000 real MetaCache-miss LW */
    li   t0, 11111
    li   x31, 3
    lw a3, 0(s0)
20:
    lw a3, 0(s1)
    lw a3, 0(s2)
    lw a3, 0(s3)
    lw a3, 0(s4)
    lw a3, 0(s5)
    lw a3, 0(s6)
    lw a3, 0(s7)
    lw a3, 0(s8)
    lw a3, 0(s0)
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    lw   a3, 0(s0)
    li   x29, 0
    bne  a3, a2, 28f
    li   x29, 1
28: li   x28, 100000
    mv   x27, a3

    li x31, 5
99: j 99b
