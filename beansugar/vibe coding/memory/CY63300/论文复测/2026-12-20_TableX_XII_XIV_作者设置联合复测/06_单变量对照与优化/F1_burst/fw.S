.option norvc
.section .text
.globl _start
_start:
 li t0,300
1: addi t0,t0,-1
 bnez t0,1b
 li x18,16
 li x19,5
 li x31,1
 li x6,240
3:
 .insn r 0x0b,1,0,x25,x18,x19
 addi x6,x6,-1
 bnez x6,3b
 .insn r 0x0b,1,0,x2,x18,x19
 .insn r 0x0b,1,0,x3,x18,x19
 .insn r 0x0b,1,0,x4,x18,x19
 .insn r 0x0b,1,0,x5,x18,x19
 .insn r 0x0b,1,0,x6,x18,x19
 .insn r 0x0b,1,0,x7,x18,x19
 .insn r 0x0b,1,0,x8,x18,x19
 .insn r 0x0b,1,0,x9,x18,x19
 .insn r 0x0b,1,0,x10,x18,x19
 .insn r 0x0b,1,0,x11,x18,x19
 .insn r 0x0b,1,0,x12,x18,x19
 .insn r 0x0b,1,0,x13,x18,x19
 .insn r 0x0b,1,0,x14,x18,x19
 .insn r 0x0b,1,0,x15,x18,x19
 .insn r 0x0b,1,0,x16,x18,x19
 .insn r 0x0b,1,0,x17,x18,x19
 .insn r 0x0b,2,0,x0,x2,x0
 .insn r 0x0b,2,0,x0,x3,x0
 .insn r 0x0b,2,0,x0,x4,x0
 .insn r 0x0b,2,0,x0,x5,x0
 .insn r 0x0b,2,0,x0,x6,x0
 .insn r 0x0b,2,0,x0,x7,x0
 .insn r 0x0b,2,0,x0,x8,x0
 .insn r 0x0b,2,0,x0,x9,x0
 .insn r 0x0b,2,0,x0,x10,x0
 .insn r 0x0b,2,0,x0,x11,x0
 .insn r 0x0b,2,0,x0,x12,x0
 .insn r 0x0b,2,0,x0,x13,x0
 .insn r 0x0b,2,0,x0,x14,x0
 .insn r 0x0b,2,0,x0,x15,x0
 .insn r 0x0b,2,0,x0,x16,x0
 .insn r 0x0b,2,0,x0,x17,x0
 li x31,2
 .insn r 0x0b,1,0,x25,x18,x19
 .insn r 0x0b,1,0,x25,x18,x19
 .insn r 0x0b,1,0,x25,x18,x19
 .insn r 0x0b,1,0,x25,x18,x19
 .insn r 0x0b,1,0,x25,x18,x19
 .insn r 0x0b,1,0,x25,x18,x19
 .insn r 0x0b,1,0,x25,x18,x19
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,99
9: j 9b
