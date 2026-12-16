.section .text
.option norvc
.option norelax
.globl _start,park_entry,park,begin_aes,iteration
_start:
 auipc s1,0
 li s0,0x2000f000
 sw zero,0(s0)
 sw zero,60(s0)
 sw ra,52(s0)
 lw t0,36(s0)
 addi t0,t0,1
 sw t0,36(s0)
 sw s1,4(s0)
 li t1,1
 sw t1,44(s0)
 addi t1,s1,0x5f4
 sw t1,48(s0)
 sw zero,16(s0)
 li s2,0x20001000
 li s3,0x20002000
 li s4,0x20003000
 li s5,0x20004000
 li s6,16384
 sw s6,8(s0)
 li s8,140
 sw s8,12(s0)
 li t2,%lo(keys)
 add t2,s1,t2
 li t3,%lo(sbox)
 add t3,s1,t3
 mv t4,s4
keycopy:
 lw t5,0(t2)
 sw t5,0(t4)
 addi t4,t4,4
 addi t2,t2,4
 bne t2,t3,keycopy
 li t0,0
 mv t1,t3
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
 li a6,4
trot:
 sw a4,0(a0)
 addi a0,a0,1024
 srli a5,a4,24
 slli a4,a4,8
 xor a4,a4,a5
 addi a6,a6,-1
 bnez a6,trot
 addi t0,t0,4
 addi t3,t3,-1
 bnez t3,next
 li t5,1024
 bne t0,t5,next4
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
 li t3,4
hdr:
 sw t1,0(t0)
 add t1,t1,t2
 addi t0,t0,4
 addi t3,t3,-1
 bnez t3,hdr
 sw zero,16(s5)
 sw zero,20(s5)
 sw zero,24(s5)
 sw zero,28(s5)
 li t0,2
 sw t0,44(s0)
 li s7,0
 li t0,3
 sw t0,44(s0)
begin_aes:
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
 sw s7,16(s0)
 bne s7,s8,iteration
 rdcycle t6
 sub t5,t6,s9
 lw a0,0(s5)
 lw a1,4(s5)
 lw a2,8(s5)
 lw a3,12(s5)
 sw a0,20(s0)
 sw s9,24(s0)
 sw t6,28(s0)
 sw t5,32(s0)
 lw t1,36(s0)
 sw t1,40(s0)
 sw a0,64(s0)
 sw a1,68(s0)
 sw a2,72(s0)
 sw a3,76(s0)
 li t0,4
 sw t0,44(s0)
 rdcycle t1
 sw t1,56(s0)
 li t2,0x41455332
 sw t2,0(s0)
 sw t2,60(s0)
 j park_entry
 .p2align 2
keys:
 .incbin "keys.bin"
sbox:
 .incbin "sbox.bin"
 .rept 19
 nop
 .endr
park_entry:
 jal ra,park
park:
 .word 0x0000006f
 .word 0x0000006f
 .word 0x0000006f
