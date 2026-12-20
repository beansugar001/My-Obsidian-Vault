.section .start,"ax"
.global _start
_start:
 li t0,80
1: addi t0,t0,-1
 bnez t0,1b
 li s0,0x40000000
 li a2,5
 sw a2,0(s0)
 lw a3,0(s0)
 bne a2,a3,fail
 li s0,0x30000008
 li a2,432
 sw a2,0(s0)
 lw a3,0(s0)
 bne a2,a3,fail
 li s0,0x50000000
 li a2,16
 sw a2,0(s0)
 lw a3,0(s0)
 bne a2,a3,fail
 li s0,0x10000008
 li a2,312
 sw a2,0(s0)
 lw a3,0(s0)
 bne a2,a3,fail
 li s0,0x70000000
 li a2,175
 sw a2,0(s0)
 lw a3,0(s0)
 bne a2,a3,fail
 li s0,0x20000000
 li a2,81
 sw a2,0(s0)
 lw a3,0(s0)
 bne a2,a3,fail
 li x26,1
2: j 2b
fail: li x26,2
3: j 3b
