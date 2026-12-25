.section .init,"ax"
.global _start
_start:
    li a0, 64
    li a1, 0
    .insn r 0x0b, 1, 0, sp, a0, a1
    addi sp, sp, 64
    li t0, 0x12345678
    sw t0, -4(sp)
    lw t1, -4(sp)
    bne t0, t1, fail
    sw t0, 0(sp)
    lw t2, -4(sp)
    bne t0, t2, fail
pass:
    j pass
fail:
    li t3, 0xdead
    sw t3, 0(sp)
    j fail
