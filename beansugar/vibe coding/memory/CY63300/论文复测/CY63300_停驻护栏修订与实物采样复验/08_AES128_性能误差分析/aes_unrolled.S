.section .text
.option norvc
.option norelax
.globl _start
_start:
 auipc s1,0
 li s0,0x2000f000
 li s2,0x20001000
 li s3,0x20002000
 li s4,0x20003000
 li s5,0x20004000
 lui t2,%hi(keys)
 addi t2,t2,%lo(keys)
 add t2,s1,t2
 lui t3,%hi(sbox)
 addi t3,t3,%lo(sbox)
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
 li s6,128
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
 # Precompute T2=s2+2048 (t3), S2=s3+2048 (t4)
 li t0,2048
 add t3,s2,t0
 add t4,s3,t0
 rdcycle s9
 mv s10,s5
.macro mix4 tb0,tb2,s0r,s1r,s2r,s3r,d0,d1,d2,d3,koff
 lw \d0,(\koff+0)(s4)
 lw \d1,(\koff+4)(s4)
 lw \d2,(\koff+8)(s4)
 lw \d3,(\koff+12)(s4)
 slli t0,\s0r,2; andi t0,t0,1020; add t0,t0,\tb0; lw t1,0(t0); xor \d0,\d0,t1
 slli t0,\s1r,2; andi t0,t0,1020; add t0,t0,\tb0; lw t1,0(t0); xor \d1,\d1,t1
 slli t0,\s2r,2; andi t0,t0,1020; add t0,t0,\tb0; lw t1,0(t0); xor \d2,\d2,t1
 slli t0,\s3r,2; andi t0,t0,1020; add t0,t0,\tb0; lw t1,0(t0); xor \d3,\d3,t1
 srli t0,\s1r,6; andi t0,t0,1020; add t0,t0,\tb0; lw t1,1024(t0); xor \d0,\d0,t1
 srli t0,\s2r,6; andi t0,t0,1020; add t0,t0,\tb0; lw t1,1024(t0); xor \d1,\d1,t1
 srli t0,\s3r,6; andi t0,t0,1020; add t0,t0,\tb0; lw t1,1024(t0); xor \d2,\d2,t1
 srli t0,\s0r,6; andi t0,t0,1020; add t0,t0,\tb0; lw t1,1024(t0); xor \d3,\d3,t1
 srli t0,\s2r,14; andi t0,t0,1020; add t0,t0,\tb2; lw t1,0(t0); xor \d0,\d0,t1
 srli t0,\s3r,14; andi t0,t0,1020; add t0,t0,\tb2; lw t1,0(t0); xor \d1,\d1,t1
 srli t0,\s0r,14; andi t0,t0,1020; add t0,t0,\tb2; lw t1,0(t0); xor \d2,\d2,t1
 srli t0,\s1r,14; andi t0,t0,1020; add t0,t0,\tb2; lw t1,0(t0); xor \d3,\d3,t1
 srli t0,\s3r,22; andi t0,t0,1020; add t0,t0,\tb2; lw t1,1024(t0); xor \d0,\d0,t1
 srli t0,\s0r,22; andi t0,t0,1020; add t0,t0,\tb2; lw t1,1024(t0); xor \d1,\d1,t1
 srli t0,\s1r,22; andi t0,t0,1020; add t0,t0,\tb2; lw t1,1024(t0); xor \d2,\d2,t1
 srli t0,\s2r,22; andi t0,t0,1020; add t0,t0,\tb2; lw t1,1024(t0); xor \d3,\d3,t1
.endm
block:
 lw a0,0(s10); lw a1,4(s10); lw a2,8(s10); lw a3,12(s10)
 lw t0,0(s4);  lw t1,4(s4);  lw t2,8(s4);  lw t5,12(s4)
 xor a0,a0,t0; xor a1,a1,t1; xor a2,a2,t2; xor a3,a3,t5
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,16
 mix4 s2,t3,a4,a5,a6,a7,a0,a1,a2,a3,32
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,48
 mix4 s2,t3,a4,a5,a6,a7,a0,a1,a2,a3,64
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,80
 mix4 s2,t3,a4,a5,a6,a7,a0,a1,a2,a3,96
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,112
 mix4 s2,t3,a4,a5,a6,a7,a0,a1,a2,a3,128
 mix4 s2,t3,a0,a1,a2,a3,a4,a5,a6,a7,144
 mix4 s3,t4,a4,a5,a6,a7,a0,a1,a2,a3,160
 sw a0,0(s10); sw a1,4(s10); sw a2,8(s10); sw a3,12(s10)
 addi s10,s10,16
 bne s10,s6,block
 rdcycle t6
 sub t5,t6,s9
 sw s9,4(s0)
 sw t6,8(s0)
 sw t5,12(s0)
 li t2,0x41455399
 sw t2,0(s0)
 jal ra,park
park:
 .word 0x0000006f
 .word 0x0000006f
 .word 0x0000006f
 .p2align 2
keys:
 .incbin "keys.bin"
sbox:
 .incbin "sbox.bin"
