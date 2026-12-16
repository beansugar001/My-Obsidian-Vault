
.section .text
.globl _start
.macro HALLOC rd, rs1, rs2
    .insn r 0x0b, 1, 0, \rd, \rs1, \rs2
.endm
.macro HFREE rs1
    .insn r 0x0b, 2, 0, x0, \rs1, x0
.endm
.macro LDMETA rd, rs1
    .insn r 0x0b, 3, 0, \rd, \rs1, x0
.endm

_start:
    /* Wait 270 cycles for 256-entry HAT INIT FSM to reach IDLE */
    li t0, 70
1:  addi t0, t0, -1
    bnez t0, 1b

    li a0,16
    li a1,11
    HALLOC x8,a0,a1
    li a1,11
    HALLOC x9,a0,a1
    li a1,8
    HALLOC x12,a0,a1
    li a1,8
    HALLOC x13,a0,a1
    li a1,8
    HALLOC x14,a0,a1
    li a1,8
    HALLOC x15,a0,a1
    li a1,8
    HALLOC x16,a0,a1
    li a1,8
    HALLOC x17,a0,a1
    li a1,8
    HALLOC x18,a0,a1
    li a1,8
    HALLOC x19,a0,a1
    li a1,8
    HALLOC x20,a0,a1
    li a1,8
    HALLOC x21,a0,a1
    li a1,8
    HALLOC x22,a0,a1
    li a1,8
    HALLOC x23,a0,a1
    li a1,8
    HALLOC x24,a0,a1
    li a1,8
    HALLOC x25,a0,a1
 li t0,15
11:
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x24
    LDMETA t2,x14
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x20
    LDMETA t2,x22
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x19
    LDMETA t2,x8
    LDMETA t2,x13
    LDMETA t2,x25
    LDMETA t2,x8
    LDMETA t2,x25
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x13
    LDMETA t2,x9
    LDMETA t2,x12
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x20
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x21
    LDMETA t2,x8
    LDMETA t2,x17
    LDMETA t2,x15
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x16
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x12
    LDMETA t2,x15
    LDMETA t2,x14
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x23
    LDMETA t2,x9
    LDMETA t2,x18
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x17
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x18
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x21
    LDMETA t2,x23
    LDMETA t2,x19
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x24
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x22
    LDMETA t2,x8
    LDMETA t2,x16

 addi t0,t0,-1
 bnez t0,11b
 li t0,120
 li x31,1
10: addi t0,t0,-1
 bnez t0,10b
 li x31,2
 li t0,120
 li x31,3
20:
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x24
    LDMETA t2,x14
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x20
    LDMETA t2,x22
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x19
    LDMETA t2,x8
    LDMETA t2,x13
    LDMETA t2,x25
    LDMETA t2,x8
    LDMETA t2,x25
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x13
    LDMETA t2,x9
    LDMETA t2,x12
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x20
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x21
    LDMETA t2,x8
    LDMETA t2,x17
    LDMETA t2,x15
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x16
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x12
    LDMETA t2,x15
    LDMETA t2,x14
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x23
    LDMETA t2,x9
    LDMETA t2,x18
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x9
    LDMETA t2,x17
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x18
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x21
    LDMETA t2,x23
    LDMETA t2,x19
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x24
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x9
    LDMETA t2,x8
    LDMETA t2,x8
    LDMETA t2,x22
    LDMETA t2,x8
    LDMETA t2,x16

 addi t0,t0,-1
 bnez t0,20b
 li x31,4
 li x29,0
 bne t2,x16,28f
 li x29,1
28: li x28,10080
 mv x27,t2
 li x31,5
99: j 99b
