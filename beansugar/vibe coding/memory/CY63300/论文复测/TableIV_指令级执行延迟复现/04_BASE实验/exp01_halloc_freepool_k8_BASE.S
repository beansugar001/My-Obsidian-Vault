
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

    li   s5, 0x2000FF00
    li   t0, 0x20000000
    li   t1, 256
    sw   t0, 0(s5)
2:  addi t1, t1, -1
    beqz t1, 3f
    addi t2, t0, 64
    sw   t2, 0(t0)
    mv   t0, t2
    j    2b
3:  sw   x0, 0(t0)

    /* Empty loop (K=8) */
    li   t0, 8
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured K=8 virgin free-pool allocations */
    li   t0, 8
    li   a5, 1
    li   x31, 3
20: lw   t1, 0(s5)
    beqz t1, 29f
    lw   t2, 0(t1)
    sw   t2, 0(s5)
    addi t0, t0, -1
    bnez t0, 20b
    j    28f
29: li   a5, 0
28: li   x31, 4
    li   x28, 8
    mv   x29, a5
    mv   x27, t1

    li x31, 5
99: j 99b
