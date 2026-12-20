.option norvc
.section .text
.globl _start
_start:
    /* Wait 600 cycles for HAT ST_INIT (up to 512 entries) */
    li t0, 300
1:  addi t0, t0, -1
    bnez t0, 1b

    li a0, 16       /* alloc size = 16 B */
    li a1, 5        /* tag = 5 */
    li x28, 0       /* commit counter */

loop:
    li x31, 1       /* notify TB: load next HAT layout now */
    nop
    nop
    nop
    li x31, 2       /* armed: HALLOC entering EX next */
    csrr x21,0xc00
    .insn r 0x0b, 1, 0, x8, a0, a1   /* REAL HALLOC */
    csrr x22,0xc00
    addi x28, x28, 1                 /* commit marker */
    li x31, 3       /* done: TB verify & log */
    nop
    nop
    j loop
