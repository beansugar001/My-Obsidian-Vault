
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
    li a0, 16
    li a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    HALLOC s2, a0, a1
    HALLOC s3, a0, a1
    HALLOC s4, a0, a1
    HALLOC s5, a0, a1
    HALLOC s6, a0, a1
    HALLOC s7, a0, a1
    HALLOC s8, a0, a1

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
    /* Warmup 12 rounds of 9 objects */
    li   t0, 12
11:
    LDMETA t2, s0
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

    /* Matching empty nested loops */
    li   t0, 10
    li   x31, 1
10:
    li   t1, 29
40:
    addi t1, t1, -1
    bnez t1, 40b
    li   t1, 29
41:
    addi t1, t1, -1
    bnez t1, 41b
    li   t1, 29
42:
    addi t1, t1, -1
    bnez t1, 42b
    li   t1, 29
43:
    addi t1, t1, -1
    bnez t1, 43b
    li   t1, 29
44:
    addi t1, t1, -1
    bnez t1, 44b
    li   t1, 29
45:
    addi t1, t1, -1
    bnez t1, 45b
    li   t1, 29
46:
    addi t1, t1, -1
    bnez t1, 46b
    li   t1, 29
47:
    addi t1, t1, -1
    bnez t1, 47b
    li   t1, 29
48:
    addi t1, t1, -1
    bnez t1, 48b
    addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured natural mixed hit/miss workload */
    li   t0, 10
    li   x31, 3
20:
    LDMETA t2, s0
    li   t1, 29
30:
    LDMETA t2, s0
    addi t1, t1, -1
    bnez t1, 30b
    LDMETA t2, s1
    li   t1, 29
31:
    LDMETA t2, s1
    addi t1, t1, -1
    bnez t1, 31b
    LDMETA t2, s2
    li   t1, 29
32:
    LDMETA t2, s2
    addi t1, t1, -1
    bnez t1, 32b
    LDMETA t2, s3
    li   t1, 29
33:
    LDMETA t2, s3
    addi t1, t1, -1
    bnez t1, 33b
    LDMETA t2, s4
    li   t1, 29
34:
    LDMETA t2, s4
    addi t1, t1, -1
    bnez t1, 34b
    LDMETA t2, s5
    li   t1, 29
35:
    LDMETA t2, s5
    addi t1, t1, -1
    bnez t1, 35b
    LDMETA t2, s6
    li   t1, 29
36:
    LDMETA t2, s6
    addi t1, t1, -1
    bnez t1, 36b
    LDMETA t2, s7
    li   t1, 29
37:
    LDMETA t2, s7
    addi t1, t1, -1
    bnez t1, 37b
    LDMETA t2, s8
    li   t1, 29
38:
    LDMETA t2, s8
    addi t1, t1, -1
    bnez t1, 38b
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4
    li x29, 0
    bne t2, s8, 28f
    li x29, 1
28: li x28, 2700
    mv x27, t2

    li x31, 5
99: j 99b
