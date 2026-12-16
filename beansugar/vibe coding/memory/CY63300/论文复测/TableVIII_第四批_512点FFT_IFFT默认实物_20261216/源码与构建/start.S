.section .init,"ax"
.global _start
_start:
 auipc s1,0
 li sp,0x2000e000
 li t0,0x2000f000
 sw zero,0(t0)
 sw zero,60(t0)
 mv a0,s1
 call bench
 j guard
.section .end,"ax"
guard:
 jal ra,park
.global park
park:
 .word 0x6f,0x6f,0x6f
