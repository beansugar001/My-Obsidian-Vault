.section .text, "ax"
.globl _start
.option norvc
.option norelax

#ifndef BOOT_DELAY
#define BOOT_DELAY 0x1000000
#endif

#define MAILBOX 0x2000f000

# A load-to-use gap matches the GPIO calibration firmware.
.macro update_word offset, base, keep, set=0
    lw t0, \offset(\base)
    nop
    nop
    andi t0, t0, \keep
    .if \set
        ori t0, t0, \set
    .endif
    nop
    sw t0, \offset(\base)
    nop
    nop
.endm

_start:
    auipc s1, 0
    li s0, MAILBOX
    sw zero, 12(s0)
    sw s1, 4(s0)
    li t0, 0x42544d31
    sw t0, 0(s0)

    lui s2, 0x40022
    update_word -2036, s2, -1, 1
    li s2, 0x40000200
    update_word 0x04, s2, -2
    update_word 0x68, s2, -8
    update_word 0x6c, s2, -4
    update_word 0x00, s2, -2
    update_word 0x58, s2, -1, 1
    update_word 0x5c, s2, -66, 0x40

secondary_anchor:
    auipc s3, 0
    sw s3, 8(s0)
    lw s4, 4(s2)
    nop
    nop
    andi s4, s4, -2
    ori s5, s4, 1
    li s6, 2
    jal ra, dwell

pulse:
    sw s5, 4(s2)
    jal ra, dwell
    sw s4, 4(s2)
    jal ra, dwell
    addi s6, s6, -1
    bnez s6, pulse
    li t0, 0x42544d32
    sw t0, 12(s0)
park:
    j park

dwell:
    li t0, BOOT_DELAY
1:
    addi t0, t0, -1
    bnez t0, 1b
    ret
