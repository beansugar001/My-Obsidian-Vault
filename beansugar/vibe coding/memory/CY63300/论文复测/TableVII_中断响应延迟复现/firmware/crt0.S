.section .text.init, "ax"
.globl _start

_start:
    /* Set stack pointer at top of 48 KB non-heap RAM (0x2000FFF0) */
    la   sp, _stack_top

    /* Copy initialized .data from ROM to RAM */
    la   t0, _data_lma
    la   t1, _data_start
    la   t2, _data_end
1:  bgeu t1, t2, 2f
    lw   t3, 0(t0)
    sw   t3, 0(t1)
    addi t0, t0, 4
    addi t1, t1, 4
    j    1b

    /* Zero .bss */
2:  la   t0, _bss_start
    la   t1, _bss_end
3:  bgeu t0, t1, 4f
    sw   zero, 0(t0)
    addi t0, t0, 4
    j    3b

    /* Wait >260 cycles for 256-entry HAT INIT FSM to complete */
4:  li   t0, 80
5:  addi t0, t0, -1
    bnez t0, 5b

    call main

    /* Park forever after main returns */
99: j    99b
