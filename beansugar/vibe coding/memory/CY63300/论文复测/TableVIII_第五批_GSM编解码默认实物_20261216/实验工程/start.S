.section .init,"ax"
.global _start
_start:
 auipc s1,0
 li sp,0x2000e000
 li t0,0x2000f000
 sw zero,0(t0)
 sw zero,60(t0)
 la t0,initdata
 li t1,0x20001000
 lui t2,%hi(dsz)
 addi t2,t2,%lo(dsz)
 add t2,t2,t1
1: bgeu t1,t2,2f
 lw t3,0(t0)
 sw t3,0(t1)
 addi t0,t0,4
 addi t1,t1,4
 j 1b
2: li t2,0x20003000
3: bgeu t1,t2,4f
 sw zero,0(t1)
 addi t1,t1,4
 j 3b
4: mv a0,s1
 call bench
 j guard
.section .end,"ax"
guard:
 jal ra,park
.global park
park:
 .word 0x6f,0x6f,0x6f
