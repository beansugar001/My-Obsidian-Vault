#include "p15j_common.h"

/* M4 Cross-Table Verification: Table X (Author para 114)
 * 9 x 16-B objects (A0..A8):
 *  - Stage 1: free A0..A7 (fill Q=8), check 8 stale UAF accesses right after fill!
 *  - Stage 2: free A8 (Q full -> evict A0, enqueue A8), check stale UAF access to A8!
 *  - Stage 3: first halloc reuse -> returns A0 (gen=2), check old A0 alias -> GEN_MISMATCH (code=12)!
 *  - Valid write/read on reused A0 succeeds with real payload check!
 *  - Main column: software Δmcycle/op (rdcycle), alongside hardware EX in monitor!
 */
static volatile uintptr_t objs[16];
static volatile uint32_t sink;

__attribute__((naked)) void trap_handler(void) {
    asm volatile("addi x30, x30, 4\n jalr x0, 0(x30)\n");
}

int main(void) {
    set_mtvec(trap_handler);

    /* Allocate 9 x 16B objects A0..A8 and initialize payloads */
    for (uint32_t i = 0; i < 9u; i++) {
        objs[i] = halloc_hw(16, 0xF);
        ((volatile uint32_t *)objs[i])[0] = 0xAA000000u | i;
    }

    /* Stage 1: free A0..A7 (fill Q=8) */
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < 8u; i++) {
        hfree_hw(objs[i]);
        asm volatile("" ::: "memory");
    }
    uint32_t dt_s1 = rdcycle() - t0;
    MBOX[0] = dt_s1; MBOX[1] = 8u; MBOX[2] = 0u; MBOX[3] = 0u;
    MARK_END();

    /* Immediately probe all 8 quarantined objects A0..A7 (must trigger 8 UAF traps, rd preserved!) */
    uint32_t rd_ok = 1u;
    MARK_START();
    for (uint32_t i = 0; i < 8u; i++) {
        volatile uint32_t *p = (volatile uint32_t *)objs[i];
        uint32_t v = 0xDEAD0000u | i;
        asm volatile("lw %0, 0(%1)" : "+r"(v) : "r"(p) : "memory");
        if (v != (0xDEAD0000u | i)) rd_ok = 0u;
    }
    MBOX[0] = rd_ok; MBOX[1] = 8u; MBOX[2] = 0u; MBOX[3] = 0u;
    MARK_END();

    /* Stage 2: free A8 (full queue -> evict A0, enqueue A8) */
    uintptr_t a8 = objs[8];
    MARK_START();
    t0 = rdcycle();
    hfree_hw(a8);
    uint32_t dt_s2 = rdcycle() - t0;
    MBOX[0] = dt_s2; MBOX[1] = 1u; MBOX[2] = 0u; MBOX[3] = 0u;
    MARK_END();

    /* Probe stale A8 (must trigger UAF trap, rd preserved) */
    MARK_START();
    uint32_t v8 = 0xDEAD0008u;
    asm volatile("lw %0, 0(%1)" : "+r"(v8) : "r"((volatile uint32_t *)a8) : "memory");
    if (v8 != 0xDEAD0008u) rd_ok = 0u;
    MBOX[0] = rd_ok; MBOX[1] = 1u; MBOX[2] = 0u; MBOX[3] = 0u;
    MARK_END();

    /* Stage 3: first halloc reuse (must return A0 with gen=2) */
    uintptr_t old_a0 = objs[0];
    MARK_START();
    t0 = rdcycle();
    uintptr_t r0 = halloc_hw(16, 0xF);
    uint32_t dt_s3 = rdcycle() - t0;
    MBOX[0] = dt_s3; MBOX[1] = 1u; MBOX[2] = (uint32_t)r0; MBOX[3] = (uint32_t)old_a0;
    MARK_END();

    /* Verify valid write & read on reused r0 succeeds, AND old_a0 alias triggers GEN_MISMATCH (code=12) */
    MARK_START();
    ((volatile uint32_t *)r0)[0] = 0x13572468u;
    uint32_t valid_read = ((volatile uint32_t *)r0)[0];
    uint32_t v_gen = 0xDEAD000Au;
    asm volatile("lw %0, 0(%1)" : "+r"(v_gen) : "r"((volatile uint32_t *)old_a0) : "memory");
    if (v_gen != 0xDEAD000Au) rd_ok = 0u;
    uint32_t valid_ok = (r0 == old_a0) && (valid_read == 0x13572468u) && rd_ok;
    MBOX[0] = valid_ok; MBOX[1] = valid_read; MBOX[2] = v_gen; MBOX[3] = 0u;
    MARK_END();

    if (!valid_ok) { MARK_FAIL(); for (;;) {} }
    MARK_PASS();
    for (;;) {}
}
