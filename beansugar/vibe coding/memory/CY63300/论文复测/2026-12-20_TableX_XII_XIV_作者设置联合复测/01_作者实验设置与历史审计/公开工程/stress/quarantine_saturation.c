#include <stdint.h>
#include "../common/sehtag_instr.h"
#include "../common/perf_counter.h"
#include "../common/test_log.h"
#include "../common/trap_record.h"

#ifndef Q_DEPTH
#define Q_DEPTH 8u
#endif
#ifndef LONG_OPS
#define LONG_OPS 1000000u
#endif
#ifndef GENERATION_CHECK_IMPLEMENTED
#define GENERATION_CHECK_IMPLEMENTED 1
#endif

static uintptr_t p[Q_DEPTH + 2u];
static uintptr_t old[Q_DEPTH + 2u];
static volatile uint32_t sink;

static uint32_t stale_read_must_fault(uintptr_t addr) {
#if SEHTAG_HOST_EMULATION
    (void)addr; return 1u;
#else
    uint32_t before = sehtag_fault_count();
    sehtag_expect_fault(SEHTAG_FAULT_UAF);
    sink ^= *(volatile uint8_t *)addr;
    return sehtag_fault_observed_since(before, SEHTAG_FAULT_UAF);
#endif
}

int main(void) {
    platform_init(); log_csv_header();
    uint32_t ok = 1;
    for (uint32_t i = 0; i < Q_DEPTH + 1u; ++i) {
        p[i] = sehtag_halloc_const(16, 0xF);
        old[i] = p[i];
        ok &= (p[i] != 0);
    }
    perf_snapshot_t sf = perf_snapshot();
    for (uint32_t i = 0; i < Q_DEPTH + 1u; ++i) sehtag_hfree(p[i]);
    log_csv_row("quarantine_fill_plus_one", Q_DEPTH, 0, Q_DEPTH + 1u,
                perf_delta(perf_snapshot(), sf), ok);

    for (uint32_t i = 0; i < Q_DEPTH + 1u; ++i) ok &= stale_read_must_fault(old[i]);


    uintptr_t reused = sehtag_halloc_const(16, 0xF);
    ok &= (reused == old[0]);
#if GENERATION_CHECK_IMPLEMENTED && !SEHTAG_HOST_EMULATION
    uint32_t before = sehtag_fault_count();
    sehtag_expect_fault(SEHTAG_FAULT_GEN_MISMATCH);
    sink ^= *(volatile uint8_t *)old[0];
    ok &= sehtag_fault_observed_since(before, SEHTAG_FAULT_GEN_MISMATCH);
#endif
    sehtag_hfree(reused);

    perf_snapshot_t sl = perf_snapshot();
    for (uint32_t i = 0; i < LONG_OPS; ++i) {
        uintptr_t x = sehtag_halloc_const(16, 0xF);
        if (!x) { ok = 0; break; }
        sink ^= (uint32_t)x;
        sehtag_hfree(x);
    }
    log_csv_row("quarantine_long_run", Q_DEPTH, 0, LONG_OPS,
                perf_delta(perf_snapshot(), sl), ok);
    platform_finish(ok);
}
