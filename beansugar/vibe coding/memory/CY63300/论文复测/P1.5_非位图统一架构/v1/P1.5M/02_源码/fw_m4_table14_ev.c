#include "p15j_common.h"
#ifndef SC_B
#define SC_B 0
#endif
#ifndef ACCESS_N
#define ACCESS_N 512u
#endif
static volatile uintptr_t objs[16];
static volatile uint32_t sink;
int main(void) {
    /* 16 objects: objs[0..1] high-SL tag=0xF, objs[2..15] low-SL tag=0x1 */
    for (uint32_t i = 0; i < 16u; i++) {
        objs[i] = halloc_hw(32, (SC_B && i < 2u) ? 0xFu : 0x1u);
        ((volatile uint32_t *)objs[i])[0] = i + 1u;
    }
    uint32_t acc = 0u, low_idx = 0u;
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t k = 0; k < ACCESS_N; k++) {
        uint32_t idx;
#if SC_B
        if ((k & 1u) == 0u) { idx = (k >> 1) & 1u; }
        else { idx = 2u + low_idx; low_idx++; if (low_idx >= 14u) low_idx = 0u; }
#else
        idx = k & 15u;
#endif
        volatile uint32_t *q = (volatile uint32_t *)objs[idx];
        acc += q[0];
    }
    uint32_t dt = rdcycle() - t0;
    sink = acc;
    MBOX[0] = dt; MBOX[1] = ACCESS_N; MBOX[2] = acc; MBOX[3] = 0u;
    MARK_END();
    MARK_PASS();
    for (;;) {}
}
