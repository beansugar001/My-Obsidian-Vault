    .section .text.init, "ax"
    .global _start
    .type _start, @function

_start:
    /* Set stack pointer to CY63300 SRAM top (0x2000FFF0) */
    la   sp, _sp

    /* Mark mailbox RUNNING (0x5A5A0000) using 32-bit word store */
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

    /* Word-only copy of .data from Flash (_sidata) to SRAM (_sdata.._edata) */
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

    /* Word-only zeroing of .bss (_sbss.._ebss) */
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

    /* If main returns without setting final status, finalize mailbox */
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
