.option norvc
.section .text
.globl _start
_start:
 li x31,0
    /* Wait 280 cycles for HAT ready (init_count == 256) */
    li t0, 140
1:  addi t0, t0, -1
    bnez t0, 1b

    /* HAT + MetaCache Eq.9 bounds/UAF/GEN checking is always active in tinyriscv once ready==1 */
    /* Allocate 9 x 16-B objects A0..A8 into x8..x16, write sentinels 0x1000..0x1008 */
    li x18, 16
    li x19, 5
    li x28, 0
    li x31, 1

    .insn r 0x0b, 1, 0, x8,  x18, x19
    .insn r 0x0b, 1, 0, x9,  x18, x19
    .insn r 0x0b, 1, 0, x10, x18, x19
    .insn r 0x0b, 1, 0, x11, x18, x19
    .insn r 0x0b, 1, 0, x12, x18, x19
    .insn r 0x0b, 1, 0, x13, x18, x19
    .insn r 0x0b, 1, 0, x14, x18, x19
    .insn r 0x0b, 1, 0, x15, x18, x19
    .insn r 0x0b, 1, 0, x16, x18, x19

    li t1, 0x1000
    sw t1, 0(x8)
    addi t1, t1, 1
    sw t1, 0(x9)
    addi t1, t1, 1
    sw t1, 0(x10)
    addi t1, t1, 1
    sw t1, 0(x11)
    addi t1, t1, 1
    sw t1, 0(x12)
    addi t1, t1, 1
    sw t1, 0(x13)
    addi t1, t1, 1
    sw t1, 0(x14)
    addi t1, t1, 1
    sw t1, 0(x15)
    addi t1, t1, 1
    sw t1, 0(x16)

    /* Stage A: Free A0..A7 sequentially (each bracketed by x31=10..17 and commit marker x28++) */
    li x31, 10
    .insn r 0x0b, 2, 0, x0, x8, x0
    addi x28, x28, 1

    li x31, 11
    .insn r 0x0b, 2, 0, x0, x9, x0
    addi x28, x28, 1

    li x31, 12
    .insn r 0x0b, 2, 0, x0, x10, x0
    addi x28, x28, 1

    li x31, 13
    .insn r 0x0b, 2, 0, x0, x11, x0
    addi x28, x28, 1

    li x31, 14
    .insn r 0x0b, 2, 0, x0, x12, x0
    addi x28, x28, 1

    li x31, 15
    .insn r 0x0b, 2, 0, x0, x13, x0
    addi x28, x28, 1

    li x31, 16
    .insn r 0x0b, 2, 0, x0, x14, x0
    addi x28, x28, 1

    li x31, 17
    .insn r 0x0b, 2, 0, x0, x15, x0
    addi x28, x28, 1

    /* Functional check (outside timed ops): 8 stale UAF write attempts on A0..A7 */
    li x31, 19
    li t2, 0xDEAD0000
    sw t2, 0(x8)
    sw t2, 0(x9)
    sw t2, 0(x10)
    sw t2, 0(x11)
    sw t2, 0(x12)
    sw t2, 0(x13)
    sw t2, 0(x14)
    sw t2, 0(x15)

    /* Stage B: Saturation Free A8 (evicts A0 from quarantine FIFO; queue = A1..A8) */
    li x31, 20
    .insn r 0x0b, 2, 0, x0, x16, x0
    addi x28, x28, 1

    /* Stale UAF write attempt on A8 */
    li x31, 21
    sw t2, 0(x16)

    /* Stage C: First Reuse HALLOC -> must return A0 into x25 with gen=2 */
    li x31, 30
    .insn r 0x0b, 1, 0, x25, x18, x19
    addi x28, x28, 1

    /* Post-reuse GEN_MISMATCH & data preservation test */
    li x31, 31
    li t3, 0xCAFEBABE
    sw t3, 0(x25)          /* Valid write via NEW pointer A0_new */
    li t4, 0xBAD0BEEF
    sw t4, 0(x8)           /* Stale alias write via OLD pointer A0_old (gen=1 vs 2) -> MUST REJECT (0xC) */
    lw x26, 0(x25)         /* Read back via A0_new -> MUST be 0xCAFEBABE */
    li t5, 0x55AA3344
    sw t5, 0(x25)          /* Second valid write via A0_new */
    lw x27, 0(x25)         /* Read back via A0_new -> MUST be 0x55AA3344 */

 mv x8,x25
 li x20,1017
2:
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x9)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x9,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x10)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x10,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x11)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x11,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x12)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x12,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x13)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x13,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x14)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x14,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x15)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x15,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x16)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x16,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x8)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x8,x25
 bnez x20,2b
 li x20,6
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x9)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x9,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x10)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x10,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x11)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x11,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x12)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x12,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x13)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x13,x25
 li x31,40
 .insn r 0x0b,2,0,x0,x25,x0
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,41
 sw t4,0(x14)
 li x31,42
 sw t3,0(x25)
 lw x26,0(x25)
 sw t5,0(x25)
 lw x27,0(x25)
 addi x20,x20,-1
 mv x14,x25
 li x31,99
9: j 9b
