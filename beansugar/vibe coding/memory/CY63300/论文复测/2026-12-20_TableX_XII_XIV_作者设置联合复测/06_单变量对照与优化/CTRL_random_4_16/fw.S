.option norvc
.section .text
.globl _start
_start:
 li t0,300
1: addi t0,t0,-1
 bnez t0,1b
 li x18,16
 li x19,5
 li x19,7
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,7
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x19,4
 .insn r 0x0b,1,0,x25,x18,x19
 li x6,0x20000000
 li x20,32
2:
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,208
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,0
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,48
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,112
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,32
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,64
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,160
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,80
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,96
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,176
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,240
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,192
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,128
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,16
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,224
 .insn r 0x0b,3,0,x7,x5,x0
 addi x5,x6,144
 .insn r 0x0b,3,0,x7,x5,x0
 addi x20,x20,-1
 beqz x20,3f
 j 2b
3:
 li x31,99
9: j 9b
