    .section .text.init, "ax"
    .global _start
    .type _start, @function

_start:
    /* Clear x1..x31 so 4-state RTL simulation has zero uninitialized-reg X on stack saves */
    li   x1, 0
    li   x3, 0
    li   x4, 0
    li   x5, 0
    li   x6, 0
    li   x7, 0
    li   x8, 0
    li   x9, 0
    li   x10, 0
    li   x11, 0
    li   x12, 0
    li   x13, 0
    li   x14, 0
    li   x15, 0
    li   x16, 0
    li   x17, 0
    li   x18, 0
    li   x19, 0
    li   x20, 0
    li   x21, 0
    li   x22, 0
    li   x23, 0
    li   x24, 0
    li   x25, 0
    li   x26, 0
    li   x27, 0
    li   x28, 0
    li   x29, 0
    li   x30, 0
    li   x31, 0

    la   sp, _sp

    /* Mark mailbox RUNNING (0x5A5A0000) and clear words 1..15 */
    la   t0, _mailbox_base
    li   t1, 0x5A5A0000
    sw   t1, 0(t0)
    sw   zero, 4(t0)
    sw   zero, 8(t0)
    sw   zero, 12(t0)
    sw   zero, 16(t0)
    sw   zero, 20(t0)
    sw   zero, 24(t0)
    sw   zero, 28(t0)
    sw   zero, 32(t0)
    sw   zero, 36(t0)
    sw   zero, 40(t0)
    sw   zero, 44(t0)
    sw   zero, 48(t0)
    sw   zero, 52(t0)
    sw   zero, 56(t0)

    /* Word-only copy of .data from Flash to SRAM */
    la   t0, _sidata
    la   t1, _sdata
    la   t2, _edata
1:
    bgeu t1, t2, 2f
    lw   t3, 0(t0)
    sw   t3, 0(t1)
    addi t0, t0, 4
    addi t1, t1, 4
    j    1b

    /* Word-only zeroing of .bss */
2:
    la   t1, _sbss
    la   t2, _ebss
3:
    bgeu t1, t2, 4f
    sw   zero, 0(t1)
    addi t1, t1, 4
    j    3b

4:
    call main

    la   t0, _mailbox_base
    lw   t1, 0(t0)
    li   t2, 0x5A5A0000
    bne  t1, t2, 5f
    li   t1, 0x5A5A0001
    beqz a0, 6f
    li   t1, 0x5A5A0002
6:
    sw   t1, 0(t0)
5:
    j    5b
    .size _start, . - _start
