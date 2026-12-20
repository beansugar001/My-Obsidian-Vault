.section .start,"ax"
.global _start
_start:
 li sp,0x20010000
 li t0,70
1: addi t0,t0,-1
 bnez t0,1b
 li t0,0x100
 csrw mtvec,t0
 li a0,32
 li a1,15
 .insn r 0x0b,1,0,s0,a0,a1
 li a2,123
 li a3,456
#if MODE != 10
 .insn r 0x0b,2,0,x0,s0,x0
#endif
 li s1,101000
 j trial
.org 0x80
trial:
#if MODE == 8
 .insn r 0x0b,2,0,x0,s0,x0
#elif MODE == 10
#if STORE
 sw a2,32(s0)
#else
 lw a3,32(s0)
#endif
#else
#if STORE
 sw a2,0(s0)
#else
 lw a3,0(s0)
#endif
#endif
 addi s1,s1,-1
 bnez s1,trial
 j done
.org 0x100
handler:
 addi t5,t5,4
 jalr zero,0(t5)
.org 0x120
done: j done
