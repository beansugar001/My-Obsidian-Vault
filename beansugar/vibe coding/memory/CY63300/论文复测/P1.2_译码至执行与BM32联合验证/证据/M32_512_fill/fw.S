.option norvc
.section .text
.globl _start
_start:
 li t0,300
1: addi t0,t0,-1
 bnez t0,1b
 li x18,16
 li x19,5
 li x20,512
2:
 .insn r 0x0b,1,0,x25,x18,x19
 addi x20,x20,-1
 bnez x20,2b
 li x31,99
9: j 9b
