.section .init,"ax"
.global _start
_start:
 auipc s1,0
 li sp,0x2000e000
 li t0,0x2000f000
 sw zero,0(t0)
 sw s1,4(t0)
 la t0,_data_lma
 lui t1,%hi(_data_start)
 addi t1,t1,%lo(_data_start)
 lui t2,%hi(_data_end)
 addi t2,t2,%lo(_data_end)
1: bgeu t1,t2,2f
 lw t3,0(t0)
 sw t3,0(t1)
 addi t0,t0,4
 addi t1,t1,4
 j 1b
2: lui t1,%hi(_bss_start)
 addi t1,t1,%lo(_bss_start)
 lui t2,%hi(_bss_end)
 addi t2,t2,%lo(_bss_end)
3: bgeu t1,t2,4f
 sw zero,0(t1)
 addi t1,t1,4
 j 3b
4: call main
 j guard
.section .end,"ax"
guard: jal ra,park
.global park
park: .word 0x6f,0x6f,0x6f
