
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
    li a1, 3
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    HALLOC s2, a0, a1
    HALLOC s3, a0, a1
    HALLOC s4, a0, a1
    HALLOC s5, a0, a1
    HALLOC s6, a0, a1
    HALLOC s7, a0, a1
    HALLOC s8, a0, a1

    /* Warm-up (1000*9 ops) */
    li   t0, 1000
11: LDMETA t2, s0
    LDMETA t2, s1
    LDMETA t2, s2
    LDMETA t2, s3
    LDMETA t2, s4
    LDMETA t2, s5
    LDMETA t2, s6
    LDMETA t2, s7
    LDMETA t2, s8
    addi t0, t0, -1
    bnez t0, 11b

    /* Empty loop (exact same 11111 outer loop iterations!) */
    li   t0, 11111
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured 100000 real LDMeta misses (zero modulo overhead) */
    li   t0, 11111
 csrr x25,0x7c3
    li   x31, 3
    LDMETA t2, s0
20:
    LDMETA t2, s1
    LDMETA t2, s2
    LDMETA t2, s3
    LDMETA t2, s4
    LDMETA t2, s5
    LDMETA t2, s6
    LDMETA t2, s7
    LDMETA t2, s8
    LDMETA t2, s0
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
 csrr x26,0x7c3

    li   x29, 0
    bne  t2, s0, 28f
    li   x29, 1
28: li   x28, 100000
    mv   x27, t2

    li x31, 5
99: j 99b
