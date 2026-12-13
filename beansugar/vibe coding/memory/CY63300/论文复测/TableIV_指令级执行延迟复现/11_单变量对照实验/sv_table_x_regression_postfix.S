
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

    li   a0, 16
    li   a1, 1
    HALLOC s0, a0, a1
    HALLOC s1, a0, a1
    HALLOC s2, a0, a1
    HALLOC s3, a0, a1
    HALLOC s4, a0, a1
    HALLOC s5, a0, a1
    HALLOC s6, a0, a1
    HALLOC s7, a0, a1
    HALLOC s8, a0, a1
    li   a2, 0x12345678
    sw   a2, 0(s0)
    /* Free A0..A7 -> quarantine holds 8 objects */
    HFREE s0
    HFREE s1
    HFREE s2
    HFREE s3
    HFREE s4
    HFREE s5
    HFREE s6
    HFREE s7

    li   x31, 1
    li   x31, 2
    li   x31, 3

    /* UAF write & read on quarantined A0 (2 faults) */
    li   a3, 0xBAD0BEEF
    sw   a3, 0(s0)
    li   a4, 0x55AA55AA
    lw   a4, 0(s0)

    /* Free A8 -> evicts A0 from FIFO quarantine */
    HFREE s8

    /* First reuse halloc -> must reuse A0 (0x20000000) with gen=2 */
    HALLOC s9, a0, a1

    /* Write sentinel 0xCAFEBABE via NEW handle s9 (gen=2), then attempt stale s0 (gen=1) write (1 fault) */
    li   a6, 0xCAFEBABE
    sw   a6, 0(s9)
    sw   a3, 0(s0)

    /* Double-free quarantined s1 (1 fault) */
    HFREE s1

    li   x31, 4

    /* Self-check ALL invariants:
       1) a4 == 0x55AA55AA (UAF load suppressed)
       2) s9 == s0 (FIFO eviction reused A0)
       3) lw(s9) == 0xCAFEBABE (new handle works AND stale GEN_MISMATCH write did NOT overwrite s9!) */
    li   x29, 0
    li   a7, 0x55AA55AA
    bne  a4, a7, 28f
    bne  s9, s0, 28f
    lw   a7, 0(s9)
    bne  a7, a6, 28f
    li   x29, 1
28: li   x28, 4
    mv   x27, a7

    li x31, 5
99: j 99b
