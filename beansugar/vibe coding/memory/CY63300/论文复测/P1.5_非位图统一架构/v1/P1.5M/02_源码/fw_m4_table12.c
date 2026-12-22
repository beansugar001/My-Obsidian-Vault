#include "p15j_common.h"

/* M4 Cross-Table Verification: Table XII Priority Screening Points
 * Exact empty-quarantine (Q=0) prefill to exact target live count (live_before, q_before=0, free_before=CAP-live),
 * plus fixed 64-object Lookup test!
 * -DCAP_N=64|128|256|512  -DLIVE_TARGET=63|230|256|507  -DLOOKUP_MODE=0|1
 */
#ifndef CAP_N
#define CAP_N 256u
#endif
#ifndef LIVE_TARGET
#define LIVE_TARGET 230u
#endif
#ifndef LOOKUP_MODE
#define LOOKUP_MODE 0
#endif

static volatile uintptr_t obj[520];
static volatile uint32_t sink;

static __attribute__((noinline)) uint32_t emp_plain_loop(volatile uint32_t n) {
    uint32_t cnt = n, t0 = rdcycle();
    for (uint32_t i = 0; i < cnt; i++) asm volatile("" ::: "memory");
    return rdcycle() - t0;
}

int main(void) {
#if LOOKUP_MODE == 1
    /* Fixed 64-object working set lookup (author para 125) */
    for (uint32_t i = 0; i < 64u; i++) obj[i] = halloc_hw(32, 0xF);
    uint32_t acc = 0u;
    for (uint32_t w = 0; w < 1000u; w++) acc ^= ldmeta_hw(obj[w & 63u]);
    volatile uint32_t N_vol = 2048u;
    uint32_t cnt = N_vol;
    uint32_t emp = emp_plain_loop(cnt);
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < cnt; i++) {
        uintptr_t p = obj[i & 63u];
        acc ^= ldmeta_hw(p);
    }
    uint32_t dt = rdcycle() - t0;
    sink = acc;
    MBOX[0] = dt; MBOX[1] = emp; MBOX[2] = cnt; MBOX[3] = CAP_N; MBOX[4] = 64u; MBOX[5] = 0u;
    MARK_END();
#else
    /* Exact empty-quarantine (Q=0) prefill to LIVE_TARGET, then measure 1 single halloc! */
    for (uint32_t i = 0; i < LIVE_TARGET; i++) obj[i] = halloc_hw(32, 0xF);
    MARK_START();
    uint32_t t0 = rdcycle();
    uintptr_t p = halloc_hw(32, 0xF);
    uint32_t dt = rdcycle() - t0;
    MBOX[0] = dt; MBOX[1] = (uint32_t)p; MBOX[2] = LIVE_TARGET; MBOX[3] = CAP_N; MBOX[4] = (p == 0u); MBOX[5] = 0u;
    MARK_END();
    if (!p) { MARK_FAIL(); for (;;) {} }
#endif
    MARK_PASS();
    for (;;) {}
}
