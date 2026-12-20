#include <stdint.h>
#include "../common/sehtag_instr.h"
#include "../common/perf_counter.h"
#include "../common/test_log.h"
#include "../common/trap_record.h"

#ifndef HAT_CAPACITY
#define HAT_CAPACITY 256u
#endif
#ifndef Q_DEPTH
#define Q_DEPTH 8u
#endif
#ifndef HAT_FULL_RETURNS_NULL
#define HAT_FULL_RETURNS_NULL 1
#endif

static uintptr_t ptrs[HAT_CAPACITY + 1u];

static void measure_fill_to(uint32_t target) {
    uint32_t begin_occ = read_hat_occupancy();
    perf_snapshot_t s = perf_snapshot();
    uint32_t ok = 1;
    for (uint32_t i = begin_occ; i < target; ++i) {
        ptrs[i] = sehtag_halloc_const(16, 0xF);
        if (!ptrs[i]) { ok = 0; break; }
    }
    log_csv_row("hat_fill", target, 0, target - begin_occ,
                perf_delta(perf_snapshot(), s), ok);
}

int main(void) {
    platform_init(); log_csv_header();
    measure_fill_to(HAT_CAPACITY / 2u);
    measure_fill_to((HAT_CAPACITY * 3u) / 4u);
    measure_fill_to((HAT_CAPACITY * 9u) / 10u);
    measure_fill_to(HAT_CAPACITY);

    uint32_t ok = 1;
    perf_snapshot_t sf = perf_snapshot();
#if HAT_FULL_RETURNS_NULL
    ptrs[HAT_CAPACITY] = sehtag_halloc_const(16, 0xF);
    ok &= (ptrs[HAT_CAPACITY] == 0);
#else
    uint32_t before = sehtag_fault_count();
    sehtag_expect_fault(SEHTAG_FAULT_HAT_FULL);
    ptrs[HAT_CAPACITY] = sehtag_halloc_const(16, 0xF);
    ok &= sehtag_fault_observed_since(before, SEHTAG_FAULT_HAT_FULL);
#endif
    log_csv_row("hat_full_fail_closed", HAT_CAPACITY, 0, 1,
                perf_delta(perf_snapshot(), sf), ok);


    sehtag_hfree(ptrs[0]); ptrs[0] = 0;
    uintptr_t immediate = sehtag_halloc_const(16, 0xF);
    uint32_t immediate_blocked = (immediate == 0);
    if (immediate) sehtag_hfree(immediate);
    perf_snapshot_t z = {0};
    log_csv_row("hat_recovery_after_one_free", HAT_CAPACITY, 0, 1, z, immediate_blocked);


    for (uint32_t i = 1; i <= Q_DEPTH && i < HAT_CAPACITY; ++i) {
        sehtag_hfree(ptrs[i]); ptrs[i] = 0;
    }
    perf_snapshot_t sr = perf_snapshot();
    uintptr_t recovered = sehtag_halloc_const(16, 0xF);
    log_csv_row("hat_recovery_after_quarantine", HAT_CAPACITY, 0, 1,
                perf_delta(perf_snapshot(), sr), recovered != 0);
    platform_finish(ok && immediate_blocked && recovered != 0);
}
