#include "p15j_common.h"

/* M1 Comprehensive Monitor Verification Firmware:
 * Covers: group-0 alloc, cross-group alloc, normal free, double-free,
 *         HAT full error, MetaCache hit/miss, and Bounds/UAF trap with rd/waddr check.
 */
static volatile uintptr_t objs[260];
static volatile uint32_t sink;

__attribute__((naked)) void trap_handler(void) {
    asm volatile("addi x30, x30, 4\n jalr x0, 0(x30)\n");
}

static inline uintptr_t halloc_trap_safe(uint32_t size, uint32_t tag) {
    uintptr_t p = 0;
    asm volatile(".insn r 0x0b, 1, 0, %0, %1, %2"
                 : "+r"(p) : "r"(size), "r"(tag) : "memory");
    return p;
}

int main(void) {
    set_mtvec(trap_handler);

    /* Region 0: Group-0 (0..15) + Cross-group (16..31) + Normal free (0..15) + Double-free */
    MARK_START();
    for (uint32_t i = 0; i < 32u; i++) objs[i] = halloc_hw(32, 0xF);
    for (uint32_t i = 0; i < 16u; i++) hfree_hw(objs[i]);
    /* Double-free on objs[0] (still in recent/quarantine or freed) */
    hfree_hw(objs[15]);
    /* MetaCache hit & miss (9 live objects objs[16..24]) */
    uint32_t acc = 0;
    acc ^= ldmeta_hw(objs[16]);
    acc ^= ldmeta_hw(objs[16]); /* hit */
    for (uint32_t i = 16u; i < 25u; i++) acc ^= ldmeta_hw(objs[i]); /* miss churn */
    /* Bounds trap (offset +32 on 32B object) & UAF trap (objs[15] in quarantine) */
    volatile uint32_t *q_live = (volatile uint32_t *)objs[16];
    volatile uint32_t *q_dead = (volatile uint32_t *)objs[15];
    uint32_t v1 = 0x12345678u, v2 = 0x87654321u;
    asm volatile("lw %0, 32(%1)" : "+r"(v1) : "r"(q_live) : "memory");
    asm volatile("lw %0, 0(%1)"  : "+r"(v2) : "r"(q_dead) : "memory");
    sink = acc ^ v1 ^ v2;
    MBOX[0] = v1; MBOX[1] = v2; MBOX[2] = acc; MBOX[3] = 0;
    MARK_END();

    /* Region 1: Fill HAT completely (256 entries) and trigger HAT_FULL */
    for (uint32_t i = 16u; i < 32u; i++) hfree_hw(objs[i]);
    /* Now 32 freed (8 in Q, 24 recycled); allocate until 248 live (256 total with 8 Q) */
    uint32_t live = 0;
    MARK_START();
    for (uint32_t i = 0; i < 256u; i++) {
        uintptr_t p = halloc_trap_safe(32, 0xF);
        if (p != 0) { objs[live++] = p; }
        else { break; }
    }
    MBOX[0] = live; MBOX[1] = 0; MBOX[2] = 0; MBOX[3] = 0;
    MARK_END();

    MARK_PASS();
    for (;;) {}
}
