.section .init, "ax"
.option norvc
.option norelax
.globl _start
_start:
    li sp, 0x2000EFF0
    jal ra, main
park:
    j park
