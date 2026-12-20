/* =========================================================================
 * Table VII Unified Paper-Spec Bare-Metal Sensor/Control Firmware
 *  - Machine-mode bare-metal workload implementing ALL paper Section VI-D elements:
 *      (1) MMIO sensor input (0x30000004)
 *      (2) 64-entry ring buffer (4 x 64B HALLOC banks in SEHTAG; static 256B in BASE)
 *      (3) 8-point moving average over latest 8 samples
 *      (4) Deterministic running checksum (written to MMIO 0x30000010)
 *      (5) Controlled background halloc/hfree (64B scratch buffer)
 *      (6) RAM telemetry/fault log at 0x2000E000
 *  - Parameterized compile-time defines:
 *      -DBASE_MODE            : BASE CPU (no SEHTAG instructions / no CSR 0x803)
 *      -DFAULT_CASE=0..8      : 0=Normal, 1=BND, 2=UAF, 3=DF, 4=PROV(P=0),
 *                               5=ILLOP(ptr+ptr), 6=FLOW(T=0->T=1), 7=GEN, 8=PROV_PID(has_pid=0)
 *      -DHANDLER_MODE=0|1|2   : 0=Minimal, 1=Diagnostic(+log), 2=Full Context Save/Log/Restore
 * ========================================================================= */
.option norvc
.section .text
.globl _start, isr_entry, isr_body, isr_mret, fault_hat_entry, fault_tcu_entry, fault_insn, fault_recov

#ifndef FAULT_CASE
#define FAULT_CASE 0
#endif
#ifndef HANDLER_MODE
#define HANDLER_MODE 2
#endif

_start:
    /* 1. Wait 300 cycles for HAT ST_INIT (256 entries) */
    li t0, 150
1:  addi t0, t0, -1
    bnez t0, 1b

    /* 2. Allocate ring buffer & set architectural base pointers (sp, MMIO, RAM log) with P=1 */
    li t5,  0               /* CRITICAL: t5 (x30) MUST stay 0 in normal execution */
    li t6,  0

#ifndef BASE_MODE
    /* Allocate 4 x 64B banks = 64 x 32-bit word ring buffer via real HALLOC (gives P=1, has_pid=1) */
    li a0, 64
    li a1, 5
    .insn r 0x0b, 1, 0, s2, a0, a1   /* bank 0 (slots 0..15) */
    .insn r 0x0b, 1, 0, a5, a0, a1   /* bank 1 (slots 16..31) */
    .insn r 0x0b, 1, 0, a6, a0, a1   /* bank 2 (slots 32..47) */
    .insn r 0x0b, 1, 0, a7, a0, a1   /* bank 3 (slots 48..63) */
    nop
    addi s1, s2, 64                  /* dedicated ring-end pointer (P=1, never aliases integer regs!) */

    /* Propagate P=1 to sp (0x2000FC00), s10 (0x30000000), s11 (0x2000E000) via legal TCU ptr+int
     * (s2 == 0x20000000; add preserves P=1 without setting has_pid; all 3 are outside heap [0x20000000,0x20004000)) */
    li  t0, 0x0000FC00
    add sp, s2, t0
    li  t0, 0x10000000
    add s10, s2, t0
    li  t0, 0x0000E000
    add s11, s2, t0
    li  t0, 0                        /* clear t0 integer scratch */
#else
    li sp,  0x2000FC00
    li s10, 0x30000000
    li s11, 0x2000E000
    li s2,  0x20000000
    li s1,  0x20000040
    li a5,  0x20000040
    li a6,  0x20000080
    li a7,  0x200000C0
#endif

    /* Zero-initialize first 8 words of bank 0 for clean initial 8-point moving average */
    sw zero,  0(s2)
    sw zero,  4(s2)
    sw zero,  8(s2)
    sw zero, 12(s2)
    sw zero, 16(s2)
    sw zero, 20(s2)
    sw zero, 24(s2)
    sw zero, 28(s2)

    /* Initialize workload state registers */
    mv s3, s2               /* s3 = active write pointer in bank 0 (carries has_pid & P=1 via copy_pid/TCU) */
    li s4, 0                /* s4 = irq_seen_cnt */
    li s5, 0                /* s5 = latest 8-point moving average */
    li s6, 0                /* s6 = running checksum */
    li s7, 0                /* s7 = bg_iters */
    li s8, 0                /* s8 = fault_handled_cnt */
    li s9, 0                /* s9 = fault_injected_flag (0 -> 1 once) */

    /* Read target_irqs (0x0C) and inject_at_irq (0x1C) from MMIO into RAM log header */
    lw t0, 12(s10)
    sw t0, 0(s11)           /* log[0] = target_irqs */
    lw t1, 28(s10)
    sw t1, 4(s11)           /* log[1] = inject_at_irq */
    sw zero, 8(s11)         /* log[2] = fault_pc */
    sw zero, 12(s11)        /* log[3] = fault_cause */

    /* Configure mtvec = isr_entry */
    la t0, isr_entry
    csrw mtvec, t0

#ifndef BASE_MODE
    /* Enable hardware TCU/tag safety checking (CSR 0x803 = 1) continuously! */
    li t0, 1
    csrw 0x803, t0
#endif

    /* Enable Machine Timer Interrupt (mie.MTIE=0x80, mstatus.MIE=0x8) & arm HW timer */
    li t0, 0x80
    csrw mie, t0
    li t0, 0x8
    csrs mstatus, t0
    li t0, 1
    sw t0, 8(s10)           /* MMIO[0x08] = 1 -> arm hardware timer */

/* =========================================================================
 * Main Background Sensor-Control Loop (runs concurrently with Timer IRQs)
 * ========================================================================= */
main_loop:
    /* Check if target IRQs reached */
    lw t0, 0(s11)
    bgeu s4, t0, finish_fw

    /* 1. Compute 8-point moving average over bank 0 [0..7] (real checked loads!) */
    lw t0,  0(s2)
    lw t1,  4(s2)
    add t0, t0, t1
    lw t1,  8(s2)
    add t0, t0, t1
    lw t1, 12(s2)
    add t0, t0, t1
    lw t1, 16(s2)
    add t0, t0, t1
    lw t1, 20(s2)
    add t0, t0, t1
    lw t1, 24(s2)
    add t0, t0, t1
    lw t1, 28(s2)
    add t0, t0, t1
    srli s5, t0, 3          /* 8-point moving average */

    /* 2. Update running checksum and RAM log telemetry */
    xor s6, s6, s5
    add s6, s6, s7
    sw  s5, 16(s11)         /* RAM log: latest moving average */
    sw  s6, 20(s11)         /* RAM log: running checksum */

    /* 3. Controlled dynamic allocation & release (every 4th bg iteration) */
    andi t0, s7, 3
    bnez t0, skip_dyn_alloc
#ifndef BASE_MODE
    li a0, 64
    li a1, 5
    .insn r 0x0b, 1, 0, t3, a0, a1   /* real HALLOC(64, 5) */
    nop                              /* allow HALLOC writeback & tag commit before use */
    sw s5, 0(t3)                     /* real checked store */
    lw t4, 0(t3)                     /* real checked load */
    xor s6, s6, t4
    .insn r 0x0b, 2, 0, x0, t3, x0   /* real HFREE(t3) -> quarantine FIFO */
#else
    sw s5, 0(a5)
    lw t4, 0(a5)
    xor s6, s6, t4
#endif
skip_dyn_alloc:
    addi s7, s7, 1

#if FAULT_CASE != 0
    /* 4. Single Controlled Fault Injection at fixed checkpoint (irq_seen_cnt >= inject_at_irq, ONCE!) */
    bnez s9, main_loop
    lw t0, 4(s11)           /* inject_at_irq */
    bltu s4, t0, main_loop
    li s9, 1                /* mark injected ONCE */

    /* Arm VCD marker (t6=0xF001) right before fault preparation */
    li t6, 0xF001

#if FAULT_CASE == 1
    /* --- CASE 1: BND (Ring-Buffer Out-of-Bounds: offset 64 past 64B bank 0) --- */
fault_insn:
    lw t2, 64(s2)
#elif FAULT_CASE == 2
    /* --- CASE 2: UAF (Heap Use-After-Free via dangling HALLOC pointer) --- */
    li a0, 64
    li a1, 5
    .insn r 0x0b, 1, 0, t3, a0, a1
    nop
    sw s5, 0(t3)
    .insn r 0x0b, 2, 0, x0, t3, x0
fault_insn:
    sw s6, 0(t3)
#elif FAULT_CASE == 3
    /* --- CASE 3: DF (Double Free of same HALLOC pointer) --- */
    li a0, 64
    li a1, 5
    .insn r 0x0b, 1, 0, t3, a0, a1
    nop
    .insn r 0x0b, 2, 0, x0, t3, x0
fault_insn:
    .insn r 0x0b, 2, 0, x0, t3, x0
#elif FAULT_CASE == 4
    /* --- CASE 4: PROV (Integer-to-Pointer Forgery: untagged raw int P=0) --- */
    la t6, fault_recov               /* TCU recovery checkpoint (ex.v does not write mepc) */
    li t1, 0x20000200
fault_insn:
    lw t2, 0(t1)
#elif FAULT_CASE == 5
    /* --- CASE 5: ILLOP (Illegal Pointer Arithmetic: ptr + ptr via TCU) --- */
    la t6, fault_recov
    addi s0, s2, 4                   /* use s0 (pointer reg) so integer regs never get P=1 */
fault_insn:
    add t2, s2, s0
#elif FAULT_CASE == 6
    /* --- CASE 6: FLOW (Low-Trust T=0 write to High-Trust T=1 trusted control slot 0x2000E100 via TCU) --- */
    /* Uses LDPTR to give s0 ext_tag=4'b1011 (P=1,SL=01,T=1), restores s0=0x2000E100 (outside heap so HAT has_pid
     * never interferes), verifies pure TCU trust-flow rule (tcu.v:253 op1_trust_i && !op2_trust_i -> mcause=5)! */
    addi t3, s11, 256                /* t3 = 0x2000E100 (P=1, outside heap) */
    .insn i 0x4f, 0, s0, x0, 0       /* LDPTR s0, 0(x0) -> sets ext_tag[s0] = 4'b1011 (P=1, SL=01, T=1) */
    li t0, 12
2:  addi t0, t0, -1
    bnez t0, 2b
    sub t1, t3, s0                   /* legal ptr - ptr = offset (P=0) */
    .word 0x0010035D                 /* SETRUST t1 (x6), 1 -> t1 has T=1, P=0 */
    add s0, s0, t1                   /* legal ptr + int -> s0 = 0x2000E100 with P=1, SL=01, T=1 */
    li a4, 0x1234                    /* untrusted data a4 (T=0) */
    la t6, fault_recov
fault_insn:
    sw a4, 0(s0)                     /* T=0 data -> T=1 target => PURE TCU FLOW TRAP (mcause=5, hw_code=0)! */
#elif FAULT_CASE == 7
    /* --- CASE 7: GEN (Stale Alias After Quarantine Eviction & Reallocation) --- */
    /* Allocate 9 objects A0..A8 into SRAM scratch table at 24(s11)..56(s11) so we don't pollute integer regs with P=1! */
    li a0, 64
    li a1, 5
    .insn r 0x0b, 1, 0, s0, a0, a1   /* A0_old (gen=1) */
    nop
    .insn r 0x0b, 1, 0, t3, a0, a1   /* A1 */
    nop
    .insn r 0x0b, 2, 0, x0, s0, x0   /* free A0 */
    .insn r 0x0b, 2, 0, x0, t3, x0   /* free A1 */
    .insn r 0x0b, 1, 0, t3, a0, a1   /* A2 */
    nop
    .insn r 0x0b, 2, 0, x0, t3, x0   /* free A2 */
    .insn r 0x0b, 1, 0, t3, a0, a1   /* A3 */
    nop
    .insn r 0x0b, 2, 0, x0, t3, x0   /* free A3 */
    .insn r 0x0b, 1, 0, t3, a0, a1   /* A4 */
    nop
    .insn r 0x0b, 2, 0, x0, t3, x0   /* free A4 */
    .insn r 0x0b, 1, 0, t3, a0, a1   /* A5 */
    nop
    .insn r 0x0b, 2, 0, x0, t3, x0   /* free A5 */
    .insn r 0x0b, 1, 0, t3, a0, a1   /* A6 */
    nop
    .insn r 0x0b, 2, 0, x0, t3, x0   /* free A6 */
    .insn r 0x0b, 1, 0, t3, a0, a1   /* A7 */
    nop
    .insn r 0x0b, 2, 0, x0, t3, x0   /* free A7 (quarantine 8/8) */
    .insn r 0x0b, 1, 0, t3, a0, a1   /* A8 */
    nop
    .insn r 0x0b, 2, 0, x0, t3, x0   /* free A8 (evicts A0!) */
    .insn r 0x0b, 1, 0, t3, a0, a1   /* realloc -> reuses A0 with gen=2! */
    nop
fault_insn:
    sw s6, 0(s0)                     /* stale alias write via A0_old (gen=1 != 2) -> GEN_MISMATCH (0xC)! */
#elif FAULT_CASE == 8
    /* --- CASE 8: PROV_PID (P=1 without valid HAT has_pid -> HAT has_pid==0, fault_code=0xA) --- */
    li  t0, 0x200
    add s0, s2, t0                   /* TCU gives P=1 in s0, but add does NOT propagate has_pid -> HAT has_pid==0! */
fault_insn:
    lw t2, 0(s0)
#endif

fault_recov:
    li t6, 0xF002           /* unambiguous recovery marker in EX */
#else
fault_insn:
fault_recov:
#endif
    j main_loop

finish_fw:
    /* Disable IRQs and report telemetry to MMIO */
    csrci mstatus, 0x8
    sw s6, 16(s10)          /* MMIO[0x10] = bg_checksum */
    sw s5, 20(s10)          /* MMIO[0x14] = bg_movavg */
    sw s7, 24(s10)          /* MMIO[0x18] = bg_iters */
    sw s8, 32(s10)          /* MMIO[0x20] = fault_handled_cnt */
    li t0, 2
    sw t0, 8(s10)           /* MMIO[0x08] = 2 -> PASS & exit */
99: j 99b

/* =========================================================================
 * Unified Trap & Interrupt Vector (mtvec = isr_entry)
 *   - Path 1 (t5 != 0): HAT/MetaCache security fault (BND/UAF/DF/GEN/PROV_PID)
 *   - Path 2 (mcause >= 0): CLINT TCU security fault (PROV/ILLOP/FLOW, mcause=5)
 *   - Path 3 (mcause <  0): Machine Timer Interrupt (mcause=0x80000007)
 * ========================================================================= */
.align 4
isr_entry:
#ifndef BASE_MODE
    bnez t5, fault_hat_entry
#endif
    /* Real compiler-style 10-register ISR prologue (saves t0..t4, a0..a3, ra) */
    addi sp, sp, -48
    sw t0,  0(sp)
#ifndef BASE_MODE
    csrr t0, mcause
    bgez t0, fault_tcu_entry
#endif
    sw t1,  4(sp)
    sw t2,  8(sp)
    sw t3, 12(sp)
    sw t4, 16(sp)
    sw a0, 20(sp)
    sw a1, 24(sp)
    sw a2, 28(sp)
    sw a3, 32(sp)
    sw ra, 36(sp)

isr_body:
    /* 1. ACK hardware timer IRQ immediately */
    sw zero, 0(s10)
    /* 2. Read MMIO sensor input */
    lw t0, 4(s10)
    /* 3. Write sample to 64-entry ring buffer (bank 0 cycling via pointer s3, bounded by dedicated ptr s1) */
    sw t0, 0(s3)
    addi s3, s3, 4
    bltu s3, s1, 3f
    mv s3, s2
3:  /* 4. Increment IRQ counter & update checksum */
    addi s4, s4, 1
    xor s6, s6, t0

    /* Epilogue: restore saved registers & return via mret */
    lw t0,  0(sp)
    lw t1,  4(sp)
    lw t2,  8(sp)
    lw t3, 12(sp)
    lw t4, 16(sp)
    lw a0, 20(sp)
    lw a1, 24(sp)
    lw a2, 28(sp)
    lw a3, 32(sp)
    lw ra, 36(sp)
    addi sp, sp, 48
isr_mret:
    mret

/* =========================================================================
 * Security Fault Handlers (3 single-variable variants via HANDLER_MODE=0|1|2)
 * ========================================================================= */
fault_hat_entry:
#if HANDLER_MODE == 0
    /* H_MIN: Minimal recovery (2 instructions: increment handled + return to t5+4) */
    addi s8, s8, 1
    addi t6, t5, 4
    li   t5, 0
    jalr zero, 0(t6)
#elif HANDLER_MODE == 1
    /* H_DIAG: Diagnostic (+3 insns: log fault PC + cause + increment handled) */
    sw   t5, 8(s11)         /* RAM log: fault_pc */
    addi s8, s8, 1
    sw   s8, 12(s11)        /* RAM log: fault_count */
    addi t6, t5, 4
    li   t5, 0
    jalr zero, 0(t6)
#else
    /* H_FULL: Full Context Save / Log / Restore (saves t0..t2, t4, logs PC/seq, restores, returns) */
    addi sp, sp, -24
    sw   t0,  0(sp)
    sw   t1,  4(sp)
    sw   t2,  8(sp)
    sw   t4, 12(sp)
    mv   t0, t5             /* t0 = faulting PC */
    sw   t0, 8(s11)         /* RAM log: fault_pc */
    addi s8, s8, 1
    sw   s8, 12(s11)        /* RAM log: fault_count */
    addi t6, t0, 4          /* return PC = faulting PC + 4 */
    li   t5, 0              /* clear t5 trap sentinel */
    lw   t0,  0(sp)
    lw   t1,  4(sp)
    lw   t2,  8(sp)
    lw   t4, 12(sp)
    addi sp, sp, 24
    jalr zero, 0(t6)
#endif

fault_tcu_entry:
    /* Note: on arrival here, sp already -= 48, t0 already saved at 0(sp), and t0 holds mcause==5!
     * ex.v jumped directly to mtvec without modifying mepc or mstatus.MIE, so return via jr t6! */
#if HANDLER_MODE == 0
    /* H_MIN: Minimal TCU recovery (clear mcause, increment handled, restore t0 & sp, jr t6) */
    csrw mcause, zero
    addi s8, s8, 1
    lw   t0, 0(sp)
    addi sp, sp, 48
    jalr zero, 0(t6)
#elif HANDLER_MODE == 1
    /* H_DIAG: Diagnostic (+log mcause & recovery PC) */
    sw   t0, 12(s11)        /* RAM log: mcause (5) */
    sw   t6, 8(s11)         /* RAM log: recovery PC */
    csrw mcause, zero
    addi s8, s8, 1
    lw   t0, 0(sp)
    addi sp, sp, 48
    jalr zero, 0(t6)
#else
    /* H_FULL: Full Context Save / Log / Restore (saves t1..t2, logs mcause & fault PC, restores, jr t6) */
    sw   t1,  4(sp)
    sw   t2,  8(sp)
    sw   t4, 12(sp)
    sw   t0, 12(s11)        /* RAM log: mcause (5) */
    addi t1, t6, -4
    sw   t1, 8(s11)         /* RAM log: fault_pc */
    csrw mcause, zero
    addi s8, s8, 1
    lw   t4, 12(sp)
    lw   t2,  8(sp)
    lw   t1,  4(sp)
    lw   t0,  0(sp)
    addi sp, sp, 48
    jalr zero, 0(t6)
#endif
