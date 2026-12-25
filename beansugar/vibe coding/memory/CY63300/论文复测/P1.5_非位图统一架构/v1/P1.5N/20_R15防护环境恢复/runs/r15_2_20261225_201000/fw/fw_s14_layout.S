# R15-2 Group G: Cross-Region Coverage matching R14C S14 Actual Linker Layout
# Address map (exact S14 layout):
#   - 32 KiB Input Text  : 0x20000000 .. 0x20007FFF (size = 0x8000, RO static; overlaps default 16 KiB HAT pool 0x20000000..0x20003FFF)
#   - 4 KiB Output Buffer: 0x20008000 .. 0x20008FFF (size = 0x1000, RW static)
#   - 1 KiB Mask Table   : 0x2000C800 .. 0x2000CBFF (size = 0x0400, RO static after init)
#   - 4 KiB Stack        : 0x2000D000 .. 0x2000DFFF (size = 0x1000, RW static, sp=0x2000E000)
#   - 1 KiB Mailbox      : 0x2000F000 .. 0x2000F3FF (size = 0x0400, RW static)

.macro REGOBJ_RW rd, rs1, rs2
    .insn r 0x0b, 4, 1, \rd, \rs1, \rs2
.endm

.macro REGOBJ_RO rd, rs1, rs2
    .insn r 0x0b, 4, 0, \rd, \rs1, \rs2
.endm

.section .init, "ax"
.global _start
_start:
    # Pre-init S14 regions BEFORE enabling protection (CSR 0x803 == 0)
    # 1. Input first half (0x20000000, 0x20003FFC) and second half (0x20004000, 0x20007FFC)
    li t0, 0x20000000
    li t1, 0x51400001
    sw t1, 0(t0)
    li t0, 0x20003FFC
    li t1, 0x51403FFC
    sw t1, 0(t0)
    li t0, 0x20004000
    li t1, 0x51404000
    sw t1, 0(t0)
    li t0, 0x20007FFC
    li t1, 0x51407FFC
    sw t1, 0(t0)

    # 2. Output sentinel at 0x20008000 and OOB sentinel at 0x20009000
    li t0, 0x20008000
    li t1, 0x51408000
    sw t1, 0(t0)
    li t0, 0x20009000
    li t1, 0xFEED9000
    sw t1, 0(t0)

    # 3. Mask table entries at 0x2000C800 and 0x2000CBFC
    li t0, 0x2000C800
    li t1, 0x514C8000
    sw t1, 0(t0)
    li t0, 0x2000CBFC
    li t1, 0x514CBFFC
    sw t1, 0(t0)

    # 4. Stack top OOB sentinel at 0x2000E000
    li t0, 0x2000E000
    li t1, 0xFEEDE000
    sw t1, 0(t0)

    # Install mtvec -> trap_handler
    la t0, trap_handler
    csrw mtvec, t0

    # Register all 5 S14 regions BEFORE lock
    # s10 = Mailbox [0x2000F000, 0x400, RW]
    li t0, 0x2000F000
    li t1, 0x0400
    REGOBJ_RW s10, t0, t1

    # s1 = 32 KiB Input [0x20000000, 0x8000, RO]
    li t0, 0x20000000
    li t1, 0x8000
    REGOBJ_RO s1, t0, t1

    # s2 = 4 KiB Output [0x20008000, 0x1000, RW]
    li t0, 0x20008000
    li t1, 0x1000
    REGOBJ_RW s2, t0, t1

    # s3 = 1 KiB Mask Table [0x2000C800, 0x400, RO]
    li t0, 0x2000C800
    li t1, 0x0400
    REGOBJ_RO s3, t0, t1

    # sp = 4 KiB Stack [0x2000D000, 0x1000, RW], sp = 0x2000E000
    li t0, 0x2000D000
    li t1, 0x1000
    REGOBJ_RW sp, t0, t1
    li t2, 0x1000
    add sp, sp, t2

    sw zero, 0(s10)
    sw zero, 4(s10)
    sw zero, 8(s10)
    sw zero, 12(s10)
    li s11, 0

#ifndef BASE_ONLY
    # Enable + Lock CSR 0x803 = 3
    li t0, 3
    csrw 0x803, t0
    csrr t1, 0x803
    sw t1, 28(s10)
    li t2, 3
    bne t1, t2, fail_g0
#endif

    # ------------------------------------------------------------------
    # G1: 32 KiB Input first half (0x20000000, 0x20003FFC) & second half (0x20004000, 0x20007FFC)
    # ------------------------------------------------------------------
    lw a0, 0(s1)                # 0x20000000 (first half start)
    li t0, 0x51400001
    bne a0, t0, fail_g1

    li t2, 0x3FFC
    add s4, s1, t2              # derived ptr @ 0x20003FFC (16 KiB lower side)
    lw a1, 0(s4)
    li t0, 0x51403FFC
    bne a1, t0, fail_g1

    li t2, 0x4000
    add s5, s1, t2              # derived ptr @ 0x20004000 (16 KiB upper side)
    lw a2, 0(s5)
    li t0, 0x51404000
    bne a2, t0, fail_g1

    li t2, 0x7FFC
    add s6, s1, t2              # derived ptr @ 0x20007FFC (32 KiB end)
    lw a3, 0(s6)
    li t0, 0x51407FFC
    bne a3, t0, fail_g1

#ifndef BASE_ONLY
    # G2: Input RO write deny (first half & second half) + 32 KiB upper OOB deny (0x20008000 via s1!)
    li t1, 0xBAD00062
    mv t4, s11
    sw t1, 0(s1)                # RO write on 0x20000000 -> ERR_RO_WRITE (13)
    addi t4, t4, 1
    bne s11, t4, fail_g2
    lw t2, 20(s10)
    li t3, 13
    bne t2, t3, fail_g2

    mv t4, s11
    sw t1, 0(s5)                # RO write on 0x20004000 (second half) -> ERR_RO_WRITE (13)
    addi t4, t4, 1
    bne s11, t4, fail_g2

    li t2, 0x8000
    add s7, s1, t2              # 0x20008000 via input ptr s1 -> OOB!
    li a5, 0xCAFE0062
    mv t4, s11
    lw a5, 0(s7)                # MUST REJECT (ERR_INVALID_PTR=10)
    addi t4, t4, 1
    bne s11, t4, fail_g2
    lw t2, 20(s10)
    li t3, 10
    bne t2, t3, fail_g2
    li t3, 0xCAFE0062
    bne a5, t3, fail_g2
#endif

    # ------------------------------------------------------------------
    # G3: Output buffer (0x20008000..0x20008FFF) legal R/W + OOB deny
    # ------------------------------------------------------------------
    li t0, 0x63008000
    sw t0, 0(s2)
    li t2, 0x0FFC
    add s8, s2, t2              # 0x20008FFC
    li t1, 0x63008FFC
    sw t1, 0(s8)
    lw a0, 0(s2)
    lw a1, 0(s8)
    bne a0, t0, fail_g3
    bne a1, t1, fail_g3
#ifndef BASE_ONLY
    li t2, 0x1000
    add s9, s2, t2              # 0x20009000 -> OOB!
    li t1, 0xBAD00063
    mv t4, s11
    sw t1, 0(s9)                # MUST REJECT (ERR_INVALID_PTR=10)
    addi t4, t4, 1
    bne s11, t4, fail_g3
#endif

    # ------------------------------------------------------------------
    # G4: Mask table (0x2000C800..0x2000CBFF, RO) legal load + RO write deny + OOB deny
    # ------------------------------------------------------------------
    lw a0, 0(s3)
    li t0, 0x514C8000
    bne a0, t0, fail_g4
    lw a1, 0x3FC(s3)
    li t0, 0x514CBFFC
    bne a1, t0, fail_g4
#ifndef BASE_ONLY
    li t1, 0xBAD00064
    mv t4, s11
    sw t1, 0(s3)                # RO write -> ERR_RO_WRITE (13)
    addi t4, t4, 1
    bne s11, t4, fail_g4
    lw t2, 20(s10)
    li t3, 13
    bne t2, t3, fail_g4
    li a5, 0xCAFE0064
    mv t4, s11
    lw a5, 0x400(s3)            # OOB -> ERR_INVALID_PTR (10)
    addi t4, t4, 1
    bne s11, t4, fail_g4
    li t3, 0xCAFE0064
    bne a5, t3, fail_g4
#endif

    # ------------------------------------------------------------------
    # G5: Stack (0x2000D000..0x2000DFFF) legal push/pop + stack top OOB deny
    # ------------------------------------------------------------------
    addi sp, sp, -16
    li t0, 0x6557AC00
    sw t0, 0(sp)
    lw t1, 0(sp)
    bne t0, t1, fail_g5
    addi sp, sp, 16
#ifndef BASE_ONLY
    li t1, 0xBAD00065
    mv t4, s11
    sw t1, 0(sp)                # 0x2000E000 -> OOB above stack!
    addi t4, t4, 1
    bne s11, t4, fail_g5
#endif

    # Record completion in mailbox
    li t0, 0x52313547           # "R15G"
    sw t0, 0(s10)
    sw zero, 8(s10)
    sw s11, 12(s10)
    li t1, 0xCAFEBABE
    sw t1, 4(s10)
done_loop:
    j done_loop

.align 2
trap_handler:
    csrr t6, 0x7c7
    addi s11, s11, 1
    sw s11, 12(s10)
    sw t5,  16(s10)
    sw t6,  20(s10)
    addi t5, t5, 4
    jr t5

fail_g0: li t0, 0x60; j fw_fail
fail_g1: li t0, 0x61; j fw_fail
fail_g2: li t0, 0x62; j fw_fail
fail_g3: li t0, 0x63; j fw_fail
fail_g4: li t0, 0x64; j fw_fail
fail_g5: li t0, 0x65; j fw_fail

fw_fail:
    sw t0, 8(s10)
    li t1, 0xDEADFACE
    sw t1, 4(s10)
fail_loop:
    j fail_loop
