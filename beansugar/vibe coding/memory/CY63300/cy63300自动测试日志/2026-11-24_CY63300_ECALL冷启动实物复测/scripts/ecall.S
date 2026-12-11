.section .text
.globl _start
.option norvc
.option norelax

#ifdef REFERENCE_SOC
#define MAILBOX 0x10000000
#else
#define MAILBOX 0x2000f000
#endif

_start:
    li s0, MAILBOX
    mv t0, s0
    addi t1, s0, 64
init_record:
    sw zero, 0(t0)
    addi t0, t0, 4
    bne t0, t1, init_record
    li t0, 0x45434130
    sw t0, 0(s0)
    li s4, 0
    la s1, ecall_site
    la s2, return_site
    la s3, trap_entry
    sw s1, 8(s0)
    sw s2, 12(s0)
    sw s3, 16(s0)

    csrw mtvec, s3
    nop
    nop
    csrr t0, mtvec
    nop
    nop
    sw t0, 20(s0)
    bne t0, s3, vector_failed
    li t0, 0x11223344
    sw t0, 56(s0)
    nop
    nop
    lw t1, 56(s0)
    nop
    sw t1, 60(s0)
    bne t0, t1, ram_failed
    li s4, 1
    sw s4, 52(s0)

trigger_anchor:
    auipc t5, 0
    nop
    nop
ecall_site:
    ecall
return_site:
    auipc t6, 0
    nop
    sw t6, 48(s0)
    li t0, 2
    bne s4, t0, return_failed
    bne t6, s2, return_failed
    li t0, 0x45434131
    j publish

.balign 16
trap_entry:
    auipc t6, 0
    nop
    li t0, 1
    bne s4, t0, nested
    li s4, 3
    sw s4, 52(s0)
    sw t6, 24(s0)
    addi t4, t5, 12
    sw t4, 28(s0)
    csrr t1, mcause
    nop
    sw t1, 32(s0)
    csrr t2, mepc
    nop
    sw t2, 36(s0)
    csrr t3, mepc
    nop
    sw t3, 40(s0)
    li t0, 11
    bne t1, t0, cause_failed
    bne t6, s3, anchor_failed
    bne t4, s1, anchor_failed
    bne t2, s1, epc_failed
    bne t3, s1, epc_failed
    csrw mepc, s2
    nop
    nop
    csrr t0, mepc
    nop
    sw t0, 44(s0)
    bne t0, s2, write_failed
    li s4, 2
    sw s4, 52(s0)
    nop
    nop
    mret
return_failed:
    li t0, 0x454341E5
    j publish
vector_failed:
    li t0, 0x454341E1
    j publish
ram_failed:
    li t0, 0x454341E2
    j publish
cause_failed:
    li t0, 0x454341E3
    j publish
anchor_failed:
    li t0, 0x454341E4
    j publish
epc_failed:
    li t0, 0x454341E6
    j publish
write_failed:
    li t0, 0x454341E7
    j publish
nested:
    li t0, 0x454341E8
publish:
    sw t0, 4(s0)
stop:
    j stop
