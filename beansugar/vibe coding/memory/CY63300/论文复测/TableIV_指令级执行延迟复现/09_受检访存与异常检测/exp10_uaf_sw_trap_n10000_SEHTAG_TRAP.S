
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
    la   t0, trap_handler
    csrw mtvec, t0
    li   x26, 0

    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    li   a2, 0xA0A0A0A0
    sw   a2, 0(s0)
    li   a4, 0x11223344
    sw   a4, 0(s1)
    /* Free s0 -> enters quarantine + MetaCache marks freed */
    HFREE s0
    li   a3, 0xBAD0DEAD

    /* Empty loop (N=10000) */
    li   t0, 10000
    li   x31, 1
10: addi t0, t0, -1
    bnez t0, 10b
    li   x31, 2

    /* Measured N=10000 hardware fault detections (uaf_sw) */
    li   t0, 10000
    li   x31, 3
20: sw   a3, 0(s0)
    addi t0, t0, -1
    bnez t0, 20b
    li   x31, 4

    /* Verify live s1 still 0x11223344 and writable after N UAF faults */
    lw   a6, 0(s1)
    li   x29, 0
    bne  a6, a4, 28f
    li   a6, 0x33445566
    sw   a6, 4(s1)
    lw   t2, 4(s1)
    bne  t2, a6, 28f
    li   x29, 1

28: li   x28, 10000
    mv   x27, x26

    li x31, 5
99: j 99b

.align 4
trap_handler:
    addi x26, x26, 1
    addi x30, x30, 4
    jr   x30
