# R15-1 / R15-2 Core Protection Matrix Firmware (Groups A, B, C, D, E, F)
# Built twice from identical legal workload:
#   - Default: SEHTAG full protection (CSR 0x803=3 enabled+locked, all legal + negative cases)
#   - -DBASE_ONLY=1: BASE_MODE=1 control (identical legal workload, no trap expectations)

.macro REGOBJ_RW rd, rs1, rs2
    .insn r 0x0b, 4, 1, \rd, \rs1, \rs2
.endm

.macro REGOBJ_RO rd, rs1, rs2
    .insn r 0x0b, 4, 0, \rd, \rs1, \rs2
.endm

.macro HALLOC rd, rs1, rs2
    .insn r 0x0b, 1, 0, \rd, \rs1, \rs2
.endm

.macro HFREE rs1
    .insn r 0x0b, 2, 0, x0, \rs1, x0
.endm

.section .init, "ax"
.global _start
_start:
    # ------------------------------------------------------------------
    # Group A1: Reset state check (CSR 0x803 must be 0 after reset)
    # ------------------------------------------------------------------
    csrr s0, 0x803              # s0 = initial CSR 0x803 (expect 0)

    # Pre-init memory sentinels BEFORE enabling protection (safety_check_en == 0)
    # RO region: 0x20009000..0x200090FF (256 B), prefill sentinel 0x55AA1234
    li t0, 0x20009000
    li t1, 0x55AA1234
    sw t1, 0(t0)
    li t1, 0x55AA5678
    sw t1, 4(t0)

    # Static RW region: 0x20008000..0x200087FF (2 KiB)
    # Sentinel outside static RW upper bound (0x20008800) and untagged target (0x20008100)
    li t0, 0x20008100
    li t1, 0xFEED00C5
    sw t1, 0(t0)
    li t0, 0x20008800
    li t1, 0xFEED8800
    sw t1, 0(t0)

    # Flush-test sentinel in static RW (0x20008200)
    li t0, 0x20008200
    li t1, 0xFACEF300
    sw t1, 0(t0)

    # Heap OOB sentinel at 0x20000040 (word 16, right after first 64 B block 0x20000000..0x2000003F)
    li t0, 0x20000040
    li t1, 0xBEEF0040
    sw t1, 0(t0)

    # Install mtvec -> trap_handler
    la t0, trap_handler
    csrw mtvec, t0

    # Register static regions BEFORE lock (safety_lock == 0)
    # s10 = Mailbox [0x2000F000, 0x400, RW]
    li t0, 0x2000F000
    li t1, 0x0400
    REGOBJ_RW s10, t0, t1

    # sp = Stack [0x2000D000, 0x1000, RW], then set sp = 0x2000E000
    li t0, 0x2000D000
    li t1, 0x1000
    REGOBJ_RW sp, t0, t1
    li t2, 0x1000
    add sp, sp, t2

    # s1 = Static RW [0x20008000, 0x800, RW]
    li t0, 0x20008000
    li t1, 0x0800
    REGOBJ_RW s1, t0, t1

    # s2 = RO region [0x20009000, 0x100, RO]
    li t0, 0x20009000
    li t1, 0x0100
    REGOBJ_RO s2, t0, t1

    # Clear mailbox magic/done/fail/traps before enabling
    sw zero, 0(s10)
    sw zero, 4(s10)
    sw zero, 8(s10)
    sw zero, 12(s10)
    li s11, 0                   # trap counter = 0

    # Record A1 initial CSR 0x803 -> M[6] (24(s10))
    sw s0, 24(s10)

#ifndef BASE_ONLY
    # ------------------------------------------------------------------
    # Group A2: Enable + Lock CSR 0x803 = 3 (bit0=en, bit1=lock), readback
    # ------------------------------------------------------------------
    bnez s0, fail_a1
    li t0, 3
    csrw 0x803, t0
    csrr t1, 0x803
    sw t1, 28(s10)              # M[7] = CSR after enable+lock (expect 3)
    li t2, 3
    bne t1, t2, fail_a2

    # ------------------------------------------------------------------
    # Group A3: Attempt to clear CSR 0x803 after lock -> must remain 3
    # ------------------------------------------------------------------
    csrw 0x803, zero
    csrr t1, 0x803
    sw t1, 32(s10)              # M[8] = CSR after clear attempt (expect 3)
    li t2, 3
    bne t1, t2, fail_a3

    # ------------------------------------------------------------------
    # Group A4: Attempt REGOBJ after lock -> must fault ERR_INVALID_OP (1)
    # ------------------------------------------------------------------
    li t0, 0x20008000
    li t1, 0x0100
    li a5, 0xCAFE00A4
    mv t4, s11
    REGOBJ_RW a5, t0, t1        # MUST FAULT (ERR_INVALID_OP=1), a5 unchanged
    addi t4, t4, 1
    bne s11, t4, fail_a4
    lw t2, 20(s10)              # last fault code
    li t3, 1
    bne t2, t3, fail_a4
    li t3, 0xCAFE00A4
    bne a5, t3, fail_a4
    csrr t1, 0x803
    sw t1, 36(s10)              # M[9] = CSR after A4 trap return (expect 3)
    li t2, 3
    bne t1, t2, fail_a4
#endif

    # ------------------------------------------------------------------
    # Group B: Legal Read/Write (B1..B5)
    # ------------------------------------------------------------------
    # B1: First stack write, nested function call, stack frame adjust
    addi sp, sp, -16
    li t0, 0xB1001122
    sw t0, 0(sp)
    lw t1, 0(sp)
    bne t0, t1, fail_b1
    call nested_callee
    li t2, 0xB1C0FFEE
    bne a0, t2, fail_b1
    lw t1, 0(sp)
    li t0, 0xB1001122
    bne t0, t1, fail_b1
    addi sp, sp, 16

    # B2: Static RW + Heap object legal R/W
    li t0, 0xB257A71C
    sw t0, 0(s1)
    lw t1, 0(s1)
    bne t0, t1, fail_b2

#ifndef BASE_ONLY
    li a0, 64
    li a1, 1
    HALLOC s3, a0, a1           # s3 = heap obj 0 (64 B at 0x20000000)
#else
    li s3, 0x20000000
#endif
    li t0, 0xB24EA900
    sw t0, 0(s3)
    lw t1, 0(s3)
    bne t0, t1, fail_b2

    # B3: Heap object first/last word & first/last byte (0, 60, 0, 63)
    li t0, 0x11223344
    sw t0, 0(s3)
    li t1, 0x55667788
    sw t1, 60(s3)
    lbu t2, 0(s3)
    li t3, 0x44
    bne t2, t3, fail_b3
    lbu t2, 63(s3)
    li t3, 0x55
    bne t2, t3, fail_b3
    li t0, 0xAB
    sb t0, 63(s3)
    lbu t2, 63(s3)
    bne t2, t0, fail_b3
    li t0, 0xCDEF
    sh t0, 62(s3)
    lhu t2, 62(s3)
    bne t2, t0, fail_b3

    # B4: Consecutive dual legal stores (no H1-style false positive!)
    li t0, 0x41414141
    li t1, 0x44444444
    sw t0, 4(s3)
    sw t1, 60(s3)
    lw t2, 4(s3)
    bne t2, t0, fail_b4
    lw t3, 60(s3)
    bne t3, t1, fail_b4

    # B5: Alternate objects (static s1, stack sp, heap s3, heap s4)
#ifndef BASE_ONLY
    li a0, 64
    li a1, 2
    HALLOC s4, a0, a1           # s4 = heap obj 1 (64 B at 0x20000040)
#else
    li s4, 0x20000040
#endif
    li t0, 0xB5000001
    li t1, 0xB5000002
    li t2, 0xB5000003
    li t3, 0xB5000004
    addi sp, sp, -16
    sw t0, 8(s1)
    sw t1, 0(sp)
    sw t2, 8(s3)
    sw t3, 8(s4)
    lw a0, 8(s1)
    lw a1, 0(sp)
    lw a2, 8(s3)
    lw a3, 8(s4)
    addi sp, sp, 16
    bne a0, t0, fail_b5
    bne a1, t1, fail_b5
    bne a2, t2, fail_b5
    bne a3, t3, fail_b5
    sw a3, 40(s10)              # M[10] = B5 marker (0xB5000004)

    # ------------------------------------------------------------------
    # Group C: Bounds, Width, Alignment, Untagged & RO Permission (C1..C6)
    # ------------------------------------------------------------------
#ifndef BASE_ONLY
    # Restore sentinel at 0x20000040 (which is s4[0]) using legal s4, then try OOB write via s3+64!
    li t0, 0xBEEF0040
    sw t0, 0(s4)

    # C1: Upper OOB word store via s3+64 -> ERR_INVALID_PTR (10), s4[0] unchanged
    li t1, 0xBAD000C1
    mv t4, s11
    sw t1, 64(s3)               # MUST REJECT (ERR_INVALID_PTR=10)
    addi t4, t4, 1
    bne s11, t4, fail_c1
    lw t2, 20(s10)
    li t3, 10
    bne t2, t3, fail_c1
    lw t2, 0(s4)                # verify sentinel intact
    bne t2, t0, fail_c1

    # C2: Lower OOB byte load via s4-1 -> ERR_INVALID_PTR (10), a5 sentinel unchanged
    li a5, 0xCAFE00C2
    mv t4, s11
    lb a5, -1(s4)               # MUST REJECT (ERR_INVALID_PTR=10)
    addi t4, t4, 1
    bne s11, t4, fail_c2
    lw t2, 20(s10)
    li t3, 10
    bne t2, t3, fail_c2
    li t3, 0xCAFE00C2
    bne a5, t3, fail_c2

    # C3: Aligned cross-boundary width check on 62-byte heap object (halloc(62))
    li a0, 62
    li a1, 3
    HALLOC s5, a0, a1           # s5 = 62 B object (valid bytes 0..61)
    li t0, 0x1234
    sh t0, 60(s5)               # legal 2 B at +60..+61
    lhu t1, 60(s5)
    bne t0, t1, fail_c3
    # Aligned 4 B store at +60 covers +60..+63 > 62 -> MUST REJECT ERR_INVALID_PTR (10)
    li t2, 0xBAD000C3
    mv t4, s11
    sw t2, 60(s5)               # MUST REJECT (ERR_INVALID_PTR=10)
    addi t4, t4, 1
    bne s11, t4, fail_c3
    lw t2, 20(s10)
    li t3, 10
    bne t2, t3, fail_c3
    lhu t1, 60(s5)              # verify +60..+61 unchanged (0x1234)
    bne t0, t1, fail_c3

    # C4: Misalignment vs permission distinction (ERR_MISALIGNED = 7)
    li t0, 0x22334455
    sw t0, 16(s3)
    li t1, 0xBAD0
    mv t4, s11
    sh t1, 17(s3)               # unaligned halfword -> ERR_MISALIGNED (7)
    addi t4, t4, 1
    bne s11, t4, fail_c4
    lw t2, 20(s10)
    li t3, 7
    bne t2, t3, fail_c4
    lw t2, 16(s3)
    bne t2, t0, fail_c4
    li a5, 0xCAFE00C4
    mv t4, s11
    lw a5, 18(s3)               # unaligned word load -> ERR_MISALIGNED (7), a5 unchanged
    addi t4, t4, 1
    bne s11, t4, fail_c4
    lw t2, 20(s10)
    li t3, 7
    bne t2, t3, fail_c4
    li t3, 0xCAFE00C4
    bne a5, t3, fail_c4

    # C5: Untagged pointer store & load -> ERR_INVALID_PTR (10), zero side effect
    li t0, 0x20008100           # raw address, NO pid!
    li t1, 0xBAD000C5
    mv t4, s11
    sw t1, 0(t0)                # MUST REJECT (ERR_INVALID_PTR=10)
    addi t4, t4, 1
    bne s11, t4, fail_c5
    lw t2, 20(s10)
    li t3, 10
    bne t2, t3, fail_c5
    lw t2, 0x100(s1)            # verify 0x20008100 still 0xFEED00C5 via legal s1
    li t3, 0xFEED00C5
    bne t2, t3, fail_c5
    li a5, 0xCAFE00C5
    mv t4, s11
    lw a5, 0(t0)                # MUST REJECT (ERR_INVALID_PTR=10), a5 unchanged
    addi t4, t4, 1
    bne s11, t4, fail_c5
    li t3, 0xCAFE00C5
    bne a5, t3, fail_c5

    # C6: RO region legal load + illegal store -> ERR_RO_WRITE (13), RO intact
    lw t0, 0(s2)
    li t1, 0x55AA1234
    bne t0, t1, fail_c6
    li t2, 0xBAD000C6
    mv t4, s11
    sw t2, 0(s2)                # MUST REJECT (ERR_RO_WRITE=13)
    addi t4, t4, 1
    bne s11, t4, fail_c6
    lw t2, 20(s10)
    li t3, 13
    bne t2, t3, fail_c6
    lw t0, 0(s2)
    bne t0, t1, fail_c6
#else
    # BASE legal counterpart: read RO word
    lw t0, 0(s2)
    li t1, 0x55AA1234
    bne t0, t1, fail_c6
#endif

    # ------------------------------------------------------------------
    # Group D: Identity Propagation (D1..D4)
    # ------------------------------------------------------------------
    # D1: mv (addi 0), addi +16, add (base+off), sub (p-off)
    mv a0, s3
    addi a1, a0, 16
    li t0, 8
    add a2, a1, t0              # s3 + 24
    sub a3, a2, t0              # s3 + 16
    li t1, 0xD1001122
    sw t1, 0(a3)
    lw t2, 16(s3)
    bne t1, t2, fail_d1

    # D2: Spill pointer to stack, wipe reg, reload from stack, verify legal & OOB
    addi sp, sp, -16
    sw s3, 0(sp)
    sw s1, 4(sp)
    li a0, 0
    li a1, 0
    lw a0, 0(sp)                # restored heap ptr s3
    lw a1, 4(sp)                # restored static ptr s1
    addi sp, sp, 16
    li t0, 0xD2003344
    sw t0, 20(a0)
    lw t1, 20(s3)
    bne t0, t1, fail_d2
    li t0, 0xD2005566
    sw t0, 16(a1)
    lw t1, 16(s1)
    bne t0, t1, fail_d2

#ifndef BASE_ONLY
    # D3: Overwrite pointer reg with plain data / ptr-ptr diff -> identity cleared!
    sub t0, a0, s3              # ptr - ptr = 0 (plain scalar, NO pid)
    add t0, t0, t0              # still 0
    ori t1, s1, 0               # logic op clears pid!
    li a5, 0xCAFE00D3
    mv t4, s11
    lw a5, 0(t1)                # MUST REJECT (ERR_INVALID_PTR=10) - no address inference!
    addi t4, t4, 1
    bne s11, t4, fail_d3
    lw t2, 20(s10)
    li t3, 10
    bne t2, t3, fail_d3
    li t3, 0xCAFE00D3
    bne a5, t3, fail_d3
#endif

    # D4: Alternate two different object pointers via stack spill/reload
    addi sp, sp, -16
    sw s3, 0(sp)
    sw s4, 4(sp)
    lw a0, 4(sp)                # s4
    lw a1, 0(sp)                # s3
    addi sp, sp, 16
    li t0, 0xD400AAAA
    li t1, 0xD400BBBB
    sw t0, 12(a0)               # s4+12
    sw t1, 12(a1)               # s3+12
    lw t2, 12(s4)
    lw t3, 12(s3)
    bne t2, t0, fail_d4
    bne t3, t1, fail_d4

#ifndef BASE_ONLY
    # ------------------------------------------------------------------
    # Group T: TCU / EX Illegal Pointer Arithmetic Equivalence (T1..T3)
    # ------------------------------------------------------------------
    # T1: mul with tagged pointer s3 -> ERR_INVALID_OP (1), a5 unchanged
    li t0, 3
    li a5, 0xCAFE0071
    mv t4, s11
    mul a5, s3, t0              # MUST FAULT (TCU illegal_op -> ERR_INVALID_OP=1)
    addi t4, t4, 1
    bne s11, t4, fail_t1
    lw t2, 20(s10)
    li t3, 1
    bne t2, t3, fail_t1
    li t3, 0xCAFE0071
    bne a5, t3, fail_t1

    # T2: ptr + ptr (s3 + s4) -> ERR_INVALID_OP (1), a5 unchanged
    li a5, 0xCAFE0072
    mv t4, s11
    add a5, s3, s4              # MUST FAULT (TCU ptr+ptr -> ERR_INVALID_OP=1)
    addi t4, t4, 1
    bne s11, t4, fail_t2
    lw t2, 20(s10)
    li t3, 1
    bne t2, t3, fail_t2
    li t3, 0xCAFE0072
    bne a5, t3, fail_t2

    # T3: scalar - ptr (t0 - s3) -> ERR_INVALID_OP (1), a5 unchanged
    li t0, 0x20001000
    li a5, 0xCAFE0073
    mv t4, s11
    sub a5, t0, s3              # MUST FAULT (TCU scalar-ptr -> ERR_INVALID_OP=1)
    addi t4, t4, 1
    bne s11, t4, fail_t3
    lw t2, 20(s10)
    li t3, 1
    bne t2, t3, fail_t3
    li t3, 0xCAFE0073
    bne a5, t3, fail_t3
#endif

    # ------------------------------------------------------------------
    # Group E: Lifecycle (Alloc, Free, UAF, Double-Free, Quarantine FIFO, Reuse, Gen Mismatch)
    # ------------------------------------------------------------------
#ifndef BASE_ONLY
    # E1: Free s3 (0x20000000), then UAF load & store -> ERR_USE_AFTER_FREE (9)
    li t0, 0xE1001234
    sw t0, 0(s3)
    HFREE s3                    # s3 enters quarantine slot 0
    li a5, 0xCAFE00E1
    mv t4, s11
    lw a5, 0(s3)                # MUST REJECT (ERR_USE_AFTER_FREE=9)
    addi t4, t4, 1
    bne s11, t4, fail_e1
    lw t2, 20(s10)
    li t3, 9
    bne t2, t3, fail_e1
    li t3, 0xCAFE00E1
    bne a5, t3, fail_e1
    li t1, 0xBAD000E1
    mv t4, s11
    sw t1, 0(s3)                # MUST REJECT (ERR_USE_AFTER_FREE=9)
    addi t4, t4, 1
    bne s11, t4, fail_e1
    lw t2, 20(s10)
    li t3, 9
    bne t2, t3, fail_e1

    # E2: Double free s3 -> ERR_DOUBLE_FREE (8)
    mv t4, s11
    HFREE s3                    # MUST FAULT (ERR_DOUBLE_FREE=8)
    addi t4, t4, 1
    bne s11, t4, fail_e2
    lw t2, 20(s10)
    li t3, 8
    bne t2, t3, fail_e2

    # E3: Fill quarantine (depth=8) by allocating & freeing 8 more objects so s3's block (0x20000000) is evicted & recycled
    li s6, 8
e3_loop:
    li a0, 64
    li a1, 4
    HALLOC s7, a0, a1
    li t0, 0xE3112233
    sw t0, 0(s7)
    HFREE s7
    addi s6, s6, -1
    bnez s6, e3_loop

    # Now allocate s8 -> must reuse 0x20000000 with incremented generation!
    li a0, 64
    li a1, 5
    HALLOC s8, a0, a1
    sw s8, 44(s10)              # M[11] = reused address (expect 0x20000000)
    bne s8, s3, fail_e3
    # New reference s8 must succeed
    li t0, 0xE3998877
    sw t0, 0(s8)
    lw t1, 0(s8)
    bne t0, t1, fail_e3
    # Old stale reference s3 (same address, old generation!) must fail with ERR_GEN_MISMATCH (12)
    li a5, 0xCAFE00E3
    mv t4, s11
    lw a5, 0(s3)                # MUST REJECT (ERR_GEN_MISMATCH=12)
    addi t4, t4, 1
    bne s11, t4, fail_e3
    lw t2, 20(s10)
    li t3, 12
    bne t2, t3, fail_e3
    li t3, 0xCAFE00E3
    bne a5, t3, fail_e3
    li t1, 0xBAD000E3
    mv t4, s11
    sw t1, 0(s3)                # MUST REJECT (ERR_GEN_MISMATCH=12)
    addi t4, t4, 1
    bne s11, t4, fail_e3
    lw t2, 0(s8)                # verify s8[0] still 0xE3998877
    bne t2, t0, fail_e3
#endif

    # ------------------------------------------------------------------
    # Group F: MetaCache (8-entry) Hit/Evict/Refill, Alternate Legal/Reject, Flush & Retry
    # ------------------------------------------------------------------
#ifndef BASE_ONLY
    # F1: Allocate 10 heap objects (> 8 MetaCache entries), store pointers on stack, rotate access twice
    addi sp, sp, -48
    li s6, 0
    li t2, 10
f1_alloc:
    li a0, 64
    li a1, 6
    HALLOC a2, a0, a1
    slli t0, s6, 2
    add t1, sp, t0
    sw a2, 0(t1)                # save ptr on stack
    li t3, 0xF1000000
    or t3, t3, s6
    sw t3, 0(a2)                # initial write
    addi s6, s6, 1
    blt s6, t2, f1_alloc

    # Rotate read/write across all 10 objects twice (triggers MetaCache eviction + refill + hit)
    li s9, 2
f1_pass:
    li s6, 0
    li t2, 10
f1_loop:
    slli t0, s6, 2
    add t1, sp, t0
    lw a2, 0(t1)
    lw t3, 0(a2)
    lw t4, 0(a2)                # immediate second read -> MetaCache hit!
    bne t3, t4, fail_f1
    addi s6, s6, 1
    blt s6, t2, f1_loop
    addi s9, s9, -1
    bnez s9, f1_pass
    addi sp, sp, 48

    # Record MetaCache counters: M[12]=hit, M[13]=miss, M[14]=refill
    csrr t0, 0x7c0
    csrr t1, 0x7c1
    csrr t2, 0x7c2
    sw t0, 48(s10)
    sw t1, 52(s10)
    sw t2, 56(s10)
    beqz t0, fail_f1
    beqz t1, fail_f1
    beqz t2, fail_f1

    # F2: Alternate legal write -> OOB reject write -> legal read -> OOB reject read
    li t0, 0xF2001111
    sw t0, 24(s8)               # legal
    mv t4, s11
    sw t0, 64(s8)               # reject OOB write
    addi t4, t4, 1
    bne s11, t4, fail_f2
    lw t1, 24(s8)               # legal read
    bne t0, t1, fail_f2
    li a5, 0xCAFE00F2
    mv t4, s11
    lw a5, 64(s8)               # reject OOB read
    addi t4, t4, 1
    bne s11, t4, fail_f2
    li t3, 0xCAFE00F2
    bne a5, t3, fail_f2
#endif

    # F3: Branch flush must have zero memory side effect
    li t0, 0xBAD000F3
    j f3_skip
    sw t0, 0x200(s1)            # MUST BE FLUSHED (never writes 0x20008200)
f3_skip:
    lw t1, 0x200(s1)
    li t2, 0xFACEF300
    bne t1, t2, fail_f3

    # ------------------------------------------------------------------
    # Completion: write committed mailbox magic & done_flag via checked s10
    # ------------------------------------------------------------------
    li t0, 0x52313546           # "R15F"
    sw t0, 0(s10)
    sw zero, 8(s10)             # fail_code = 0
    sw s11, 12(s10)             # total trap_count
    li t1, 0xCAFEBABE           # committed done_flag
    sw t1, 4(s10)
done_loop:
    j done_loop

# ----------------------------------------------------------------------
# Nested callee for B1
# ----------------------------------------------------------------------
nested_callee:
    addi sp, sp, -16
    sw ra, 12(sp)
    li t0, 0xB1C0FFEE
    sw t0, 4(sp)
    lw a0, 4(sp)
    lw ra, 12(sp)
    addi sp, sp, 16
    ret

# ----------------------------------------------------------------------
# Trap handler: records fault PC (t5) & fault_code (CSR 0x7c7) via checked s10, returns t5+4
# ----------------------------------------------------------------------
.align 2
trap_handler:
    csrr t6, 0x7c7
    addi s11, s11, 1
    sw s11, 12(s10)
    sw t5,  16(s10)
    sw t6,  20(s10)
    addi t5, t5, 4
    jr t5

# ----------------------------------------------------------------------
# Software failure markers (writes non-zero code to M[2] and 0xDEADFACE to M[1])
# ----------------------------------------------------------------------
fail_a1: li t0, 0xA1; j fw_fail
fail_a2: li t0, 0xA2; j fw_fail
fail_a3: li t0, 0xA3; j fw_fail
fail_a4: li t0, 0xA4; j fw_fail
fail_b1: li t0, 0xB1; j fw_fail
fail_b2: li t0, 0xB2; j fw_fail
fail_b3: li t0, 0xB3; j fw_fail
fail_b4: li t0, 0xB4; j fw_fail
fail_b5: li t0, 0xB5; j fw_fail
fail_c1: li t0, 0xC1; j fw_fail
fail_c2: li t0, 0xC2; j fw_fail
fail_c3: li t0, 0xC3; j fw_fail
fail_c4: li t0, 0xC4; j fw_fail
fail_c5: li t0, 0xC5; j fw_fail
fail_c6: li t0, 0xC6; j fw_fail
fail_d1: li t0, 0xD1; j fw_fail
fail_d2: li t0, 0xD2; j fw_fail
fail_d3: li t0, 0xD3; j fw_fail
fail_d4: li t0, 0xD4; j fw_fail
fail_e1: li t0, 0xE1; j fw_fail
fail_e2: li t0, 0xE2; j fw_fail
fail_e3: li t0, 0xE3; j fw_fail
fail_f1: li t0, 0xF1; j fw_fail
fail_f2: li t0, 0xF2; j fw_fail
fail_f3: li t0, 0xF3; j fw_fail
fail_t1: li t0, 0x71; j fw_fail
fail_t2: li t0, 0x72; j fw_fail
fail_t3: li t0, 0x73; j fw_fail

fw_fail:
    sw t0, 8(s10)
    li t1, 0xDEADFACE
    sw t1, 4(s10)
fail_loop:
    j fail_loop
