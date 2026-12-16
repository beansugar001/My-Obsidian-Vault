.section .text
.option norvc
.option norelax
.globl _start,park_entry,park,begin_crc,rounds
_start:
 auipc s1,0
 li s0,0x2000f000
 sw zero,0(s0)
 sw zero,60(s0)
 sw ra,52(s0)
 lw s10,36(s0)
 addi s10,s10,1
 sw s10,36(s0)
 sw s1,4(s0)
 li t0,1
 sw t0,44(s0)
 addi t0,s1,0x1f4
 sw t0,48(s0)
 li s2,0x20000400
 li s3,0x20001000
 li s4,32768
 li s5,250
 sw s4,8(s0)
 sw s5,12(s0)
 li t0,0
 li t1,0xedb88320
 mv t2,s2
table:
 mv t3,t0
 li t4,8
bitloop:
 andi t5,t3,1
 srli t3,t3,1
 beqz t5,skip
 xor t3,t3,t1
skip:
 addi t4,t4,-1
 bnez t4,bitloop
 sw t3,0(t2)
 addi t2,t2,4
 addi t0,t0,1
 li t6,256
 bne t0,t6,table
 li t0,0
 li t1,0x04030201
 li t2,0xa55a1234
 mv t3,s3
 add s6,s3,s4
fill:
 xor t4,t0,t2
 sw t4,0(t3)
 add t0,t0,t1
 addi t3,t3,4
 bne t3,s6,fill
 li t0,2
 sw t0,44(s0)
 li a0,-1
 li s7,0
 li t0,3
 sw t0,44(s0)
begin_crc:
 rdcycle s8
rounds:
 mv a1,s3
wordloop:
 lw a2,0(a1)
 xor a0,a0,a2
 .rept 4
 andi a3,a0,255
 slli a3,a3,2
 add a3,s2,a3
 lw a4,0(a3)
 srli a0,a0,8
 xor a0,a0,a4
 .endr
 addi a1,a1,4
 bne a1,s6,wordloop
 addi s7,s7,1
 bne s7,s5,rounds
 rdcycle s9
 not a0,a0
 sub t0,s9,s8
 sw s7,16(s0)
 sw a0,20(s0)
 sw s8,24(s0)
 sw s9,28(s0)
 sw t0,32(s0)
 sw s10,40(s0)
 li t0,4
 sw t0,44(s0)
 rdcycle t1
 sw t1,56(s0)
 li t1,0x43524332
 sw t1,0(s0)
 sw t1,60(s0)
 j park_entry
 .rept 19
 nop
 .endr
park_entry:
 jal ra,park
park:
 .word 0x0000006f
 .word 0x0000006f
 .word 0x0000006f
