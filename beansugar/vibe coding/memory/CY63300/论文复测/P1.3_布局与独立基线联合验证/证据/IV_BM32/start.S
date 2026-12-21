.section .start,"ax"
.global _start
_start:
 li sp,0x20010000
 li t0,70
1: addi t0,t0,-1
 bnez t0,1b
 call main
2: j 2b
