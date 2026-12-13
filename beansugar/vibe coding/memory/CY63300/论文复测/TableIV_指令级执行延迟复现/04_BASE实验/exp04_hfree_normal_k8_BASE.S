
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

    /* Pop K=8 nodes into RAM array at 0x2000F000 */
    li   s4, 0x2000F000
    li   t0, 0
    li   t1, 8
12: lw   t2, 0(s5)
    lw   a2, 0(t2)
    sw   a2, 0(s5)
    slli a3, t0, 2
    add  a3, s4, a3
    sw   t2, 0(a3)
    addi t0, t0, 1
    blt  t0, t1, 12b

    /* Empty loop (same array traversal without free-list push!) */
    li   t0, 0
    li   t1, 8
    li   x31, 1
10: slli a3, t0, 2
    add  a3, s4, a3
    lw   t2, 0(a3)
    addi t0, t0, 1
    blt  t0, t1, 10b
    li   x31, 2

    /* Measured K=8 free-list pushes (register-cached head s6 -> sw + mv + store-head = 5 cyc/op) */
    lw   s6, 0(s5)
    li   t0, 0
    li   t1, 8
    li   x31, 3
20: slli a3, t0, 2
    add  a3, s4, a3
    lw   t2, 0(a3)
    beqz t2, 29f
    sw   s6, 0(t2)
    mv   s6, t2
    sw   s6, 0(s5)
    addi t0, t0, 1
    blt  t0, t1, 20b
    li   a5, 1
    j    28f
29: li   a5, 0
28: li   x31, 4
    li   x28, 8
    mv   x29, a5
    mv   x27, s6

    li x31, 5
99: j 99b
