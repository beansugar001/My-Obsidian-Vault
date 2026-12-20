.option norvc
.section .text
.globl _start
_start:
    /* Wait 280 cycles for HAT ready (init_count == 256) */
    li t0, 140
1:  addi t0, t0, -1
    bnez t0, 1b

    /* HAT + MetaCache Eq.9 bounds/UAF/GEN checking is always active in tinyriscv once ready==1 */
    /* Allocate 9 x 16-B objects A0..A8 into x8..x16, write sentinels 0x1000..0x1008 */
    li x18, 16
    li x19, 15
    li x28, 0
    li x31, 1

    .insn r 0x0b, 1, 0, x8,  x18, x19
    .insn r 0x0b, 1, 0, x9,  x18, x19
    .insn r 0x0b, 1, 0, x10, x18, x19
    .insn r 0x0b, 1, 0, x11, x18, x19
    .insn r 0x0b, 1, 0, x12, x18, x19
    .insn r 0x0b, 1, 0, x13, x18, x19
    .insn r 0x0b, 1, 0, x14, x18, x19
    .insn r 0x0b, 1, 0, x15, x18, x19
    .insn r 0x0b, 1, 0, x16, x18, x19

 li x31,10
 .insn r 0x0b,2,0,x0,x8,x0
 .insn r 0x0b,2,0,x0,x9,x0
 .insn r 0x0b,2,0,x0,x10,x0
 .insn r 0x0b,2,0,x0,x11,x0
 .insn r 0x0b,2,0,x0,x12,x0
 .insn r 0x0b,2,0,x0,x13,x0
 .insn r 0x0b,2,0,x0,x14,x0
 .insn r 0x0b,2,0,x0,x15,x0
 .insn r 0x0b,2,0,x0,x16,x0
 li x31,19
 lbu x24,0(x8)
 lbu x24,0(x9)
 lbu x24,0(x10)
 lbu x24,0(x11)
 lbu x24,0(x12)
 lbu x24,0(x13)
 lbu x24,0(x14)
 lbu x24,0(x15)
 lbu x24,0(x16)
 li x31,30
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,31
 lbu x24,0(x8)
 .insn r 0x0b,2,0,x0,x25,x0
 li x31,40
 li x20,1000000
 li x22,0
2: .insn r 0x0b,1,0,x25,x18,x19
 xor x22,x22,x25
 .insn r 0x0b,2,0,x0,x25,x0
 addi x20,x20,-1
 bnez x20,2b
 li x31,99
9: j 9b
