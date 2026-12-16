.option norvc
.section .text
.globl _start
_start:
    /* Zero-TB-preset real-instruction initialization cross-check on CAP=64:
     * Executes real HALLOCs from reset up to 32 (50%), 48 (75%), 58 (90%), 63 (99%),
     * timing the 33rd, 49th, 59th, 64th real HALLOC with x31=10..13!
     */
    li t0, 120
1:  addi t0, t0, -1
    bnez t0, 1b

    li a0, 16
    li a1, 5
    li x28, 0
    li x31, 1

    /* Fill 32 live objects (slots 0..31) — use s1 (x9) so x8 (s0) is never clobbered! */
    li s1, 32
2:  .insn r 0x0b, 1, 0, x8, a0, a1
    addi s1, s1, -1
    bnez s1, 2b

    /* Timed HALLOC #0 at 32/64 (50.0% contiguous prefix -> first_free=32) */
    li x31, 10
    .insn r 0x0b, 1, 0, x8, a0, a1
    addi x28, x28, 1
    li x31, 2

    /* Fill 15 more (total 48 live: slots 0..47) */
    li s1, 15
3:  .insn r 0x0b, 1, 0, x8, a0, a1
    addi s1, s1, -1
    bnez s1, 3b

    /* Timed HALLOC #1 at 48/64 (75.0% contiguous prefix -> first_free=48) */
    li x31, 11
    .insn r 0x0b, 1, 0, x8, a0, a1
    addi x28, x28, 1
    li x31, 3

    /* Fill 9 more (total 58 live: slots 0..57) */
    li s1, 9
4:  .insn r 0x0b, 1, 0, x8, a0, a1
    addi s1, s1, -1
    bnez s1, 4b

    /* Timed HALLOC #2 at 58/64 (90.625% contiguous prefix -> first_free=58) */
    li x31, 12
    .insn r 0x0b, 1, 0, x8, a0, a1
    addi x28, x28, 1
    li x31, 4

    /* Fill 4 more (total 63 live: slots 0..62) */
    li s1, 4
5:  .insn r 0x0b, 1, 0, x8, a0, a1
    addi s1, s1, -1
    bnez s1, 5b

    /* Timed HALLOC #3 at 63/64 (98.4375% contiguous prefix -> first_free=63) */
    li x31, 13
    .insn r 0x0b, 1, 0, x8, a0, a1
    addi x28, x28, 1

    li x31, 99
99: j 99b
