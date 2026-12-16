.option norvc
.option norelax
.section .text
.global _start,park
_start:
 auipc s1,0
 li s0,0x2000f000
 lw t0,0(s0)
 addi t0,t0,1
 sw t0,0(s0)
 sw s1,4(s0)
 li t1,1
 sw t1,8(s0)
 sw zero,12(s0)
 sw zero,16(s0)
 sw zero,112(s0)
 sw zero,176(s0)
 li s2,0x20001000
 li s3,0x20002000
 li s4,0x20003000
 li t2,%lo(keys)
keycopy:
 lw t3,0(t2)
 sw t3,0(s4)
 addi s4,s4,4
 addi t2,t2,4
 li t3,%lo(sbox)
 bne t2,t3,keycopy
 li s4,0x20003000
 li t0,0
 li t1,%lo(sbox)
next4:
 lw t2,0(t1)
 addi t1,t1,4
 li t3,4
next:
 andi t4,t2,255
 srli t2,t2,8
 add a0,s3,t0
 sw t4,0(a0)
 slli t5,t4,8
 sw t5,1024(a0)
 li a1,2048
 add a0,a0,a1
 slli t6,t4,16
 sw t6,0(a0)
 slli a2,t4,24
 sw a2,1024(a0)
 slli a3,t4,1
 srli a4,t4,7
 beqz a4,small
 xori a3,a3,0x11b
small:
 xor a4,a3,t4
 slli a4,a4,24
 xor a4,a4,t5
 xor a4,a4,t6
 xor a4,a4,a3
 add a0,s2,t0
 .rept 3
 sw a4,0(a0)
 addi a0,a0,1024
 srli a5,a4,24
 slli a4,a4,8
 xor a4,a4,a5
 .endr
 sw a4,0(a0)
 addi t0,t0,4
 addi t3,t3,-1
 bnez t3,next
 li t5,1024
 bne t0,t5,next4
 li s5,0x20004000
 li s6,SIZE
 add s6,s6,s5
 mv t0,s5
 li t1,0
 li t2,0x4030201
 li t3,0xa55a1234
fill:
 xor t4,t1,t3
 sw t4,0(t0)
 add t1,t1,t2
 addi t0,t0,4
 bne t0,s6,fill
 li t1,0x33221100
 li t2,0x44444444
 mv t0,s5
 .rept 4
 sw t1,0(t0)
 add t1,t1,t2
 addi t0,t0,4
 .endr
 sw zero,16(s5)
 sw zero,20(s5)
 sw zero,24(s5)
 sw zero,28(s5)
 li t0,2
 sw t0,8(s0)
 li s7,0
 li s8,REPS
 li t0,3
 sw t0,8(s0)
 rdcycle s9
iteration:
 mv s10,s5
block:
 mv s11,s4
 lw a0,0(s10)
 lw a1,4(s10)
 lw a2,8(s10)
 lw a3,12(s10)
 lw t0,0(s11)
 lw t1,4(s11)
 lw t2,8(s11)
 lw t3,12(s11)
 xor a0,a0,t0
 xor a1,a1,t1
 xor a2,a2,t2
 xor a3,a3,t3
 li t6,10
round:
 mv t2,s2
 li t0,1
 bne t6,t0,normal
 mv t2,s3
normal:
 addi s11,s11,16
 lw a4,0(s11)
 lw a5,4(s11)
 lw a6,8(s11)
 lw a7,12(s11)
 .macro mix src,dst,shift,offset
 .if \shift == 0
 slli t0,\src,2
 .else
 srli t0,\src,(\shift-2)
 .endif
 andi t0,t0,1020
 add t0,t0,t2
 lw t1,\offset(t0)
 xor \dst,\dst,t1
 .endm
 mix a0,a4,0,0
 mix a1,a5,0,0
 mix a2,a6,0,0
 mix a3,a7,0,0
 mix a1,a4,8,1024
 mix a2,a5,8,1024
 mix a3,a6,8,1024
 mix a0,a7,8,1024
 li t0,2048
 add t2,t2,t0
 mix a2,a4,16,0
 mix a3,a5,16,0
 mix a0,a6,16,0
 mix a1,a7,16,0
 mix a3,a4,24,1024
 mix a0,a5,24,1024
 mix a1,a6,24,1024
 mix a2,a7,24,1024
 mv a0,a4
 mv a1,a5
 mv a2,a6
 mv a3,a7
 addi t6,t6,-1
 bnez t6,round
 sw a0,0(s10)
 sw a1,4(s10)
 sw a2,8(s10)
 sw a3,12(s10)
 addi s10,s10,16
 bne s10,s6,block
 addi s7,s7,1
 sw s7,12(s0)
 bne s7,s8,iteration
 rdcycle t6
 sub t5,t6,s9
 li t0,4
 sw t0,8(s0)
 lw t1,0(s0)
 lw a0,0(s5)
 lw a1,4(s5)
 lw a2,8(s5)
 lw a3,12(s5)
 li t2,0x41455331
 addi t3,s0,64
 .rept 2
 sw t1,0(t3)
 sw s1,4(t3)
 sw s7,8(t3)
 sw s9,12(t3)
 sw t6,16(t3)
 sw t5,20(t3)
 sw a0,24(t3)
 sw a1,28(t3)
 sw a2,32(t3)
 sw a3,36(t3)
 sw t2,48(t3)
 addi t3,t3,64
 .endr
 sw t2,16(s0)
 jal ra,park
park:
 j park
keys:
 .incbin "keys.bin"
sbox:
 .incbin "sbox.bin"

