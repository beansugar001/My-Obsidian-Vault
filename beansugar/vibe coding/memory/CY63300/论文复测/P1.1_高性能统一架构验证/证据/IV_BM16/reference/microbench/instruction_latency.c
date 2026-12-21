#include <stdint.h>
#include "../common/sehtag_instr.h"
#include "../common/perf_counter.h"
#include "../common/test_log.h"
#include "../common/trap_record.h"

#ifndef ITERATIONS
#define ITERATIONS 100000u
#endif
#ifndef WARMUP
#define WARMUP 1000u
#endif
#ifndef MC_ENTRIES
#define MC_ENTRIES 8u
#endif
#ifndef BENCH_SCENARIO
#define BENCH_SCENARIO 0
#endif

static volatile uint32_t sink;
static uintptr_t obj[MC_ENTRIES + 1u];

static uint64_t empty_loop_cost(uint32_t n) {
    uint64_t t0 = read_mcycle();
    for (uint32_t i = 0; i < n; ++i) __asm__ volatile ("" ::: "memory");
    return read_mcycle() - t0;
}

static void log_measured(const char *name, uint32_t config, uint32_t n,
                         perf_snapshot_t begin, uint64_t loop_cost, uint32_t pass) {
    perf_snapshot_t d = perf_delta(perf_snapshot(), begin);
    if (d.cycles >= loop_cost) d.cycles -= loop_cost;
    log_csv_row(name, config, 0, n, d, pass);
}

static void bench_checked_load_hit(void) {
    uintptr_t p = sehtag_halloc_const(32, 0xF);
    volatile uint32_t *q = (volatile uint32_t *)p;
    q[0] = 1;
    for (uint32_t i = 0; i < WARMUP; ++i) sink += q[0];
    uint64_t base = empty_loop_cost(ITERATIONS);
    perf_snapshot_t s = perf_snapshot();
    for (uint32_t i = 0; i < ITERATIONS; ++i) sink += q[0];
    log_measured("checked_load_hit", 0, ITERATIONS, s, base, p != 0);
    sehtag_hfree(p);
}


static void bench_checked_load_miss(void) {
    for (uint32_t i = 0; i < MC_ENTRIES + 1u; ++i) {
        obj[i] = sehtag_halloc_const(32, 0x3);
        ((volatile uint32_t *)obj[i])[0] = i;
    }
    for (uint32_t i = 0; i < WARMUP * (MC_ENTRIES + 1u); ++i)
        sink += ((volatile uint32_t *)obj[i % (MC_ENTRIES + 1u)])[0];
    uint64_t base = empty_loop_cost(ITERATIONS);
    perf_snapshot_t s = perf_snapshot();
    for (uint32_t i = 0; i < ITERATIONS; ++i)
        sink += ((volatile uint32_t *)obj[i % (MC_ENTRIES + 1u)])[0];
    log_measured("checked_load_miss_rr", MC_ENTRIES + 1u, ITERATIONS, s, base, 1);
    for (uint32_t i = 0; i < MC_ENTRIES + 1u; ++i) sehtag_hfree(obj[i]);
}

static void bench_ldmeta(uint32_t miss_mode) {
    uint32_t n = miss_mode ? (MC_ENTRIES + 1u) : 1u;
    for (uint32_t i = 0; i < n; ++i) obj[i] = sehtag_halloc_const(32, 0x3);
    for (uint32_t i = 0; i < WARMUP * n; ++i) sink ^= sehtag_ldmeta(obj[i % n]);
    uint64_t base = empty_loop_cost(ITERATIONS);
    perf_snapshot_t s = perf_snapshot();
    for (uint32_t i = 0; i < ITERATIONS; ++i) sink ^= sehtag_ldmeta(obj[i % n]);
    log_measured(miss_mode ? "ldmeta_miss_rr" : "ldmeta_hit", n, ITERATIONS, s, base, 1);
    for (uint32_t i = 0; i < n; ++i) sehtag_hfree(obj[i]);
}

static void bench_alloc_free_pair(void) {
    uint64_t base = empty_loop_cost(ITERATIONS);
    perf_snapshot_t s = perf_snapshot();
    uint32_t ok = 1;
    for (uint32_t i = 0; i < ITERATIONS; ++i) {
        uintptr_t p = sehtag_halloc_const(32, 0xF);
        if (!p) { ok = 0; break; }
        sink ^= (uint32_t)p;
        sehtag_hfree(p);
    }
    log_measured("halloc_hfree_pair", 0, ITERATIONS, s, base, ok);
}

static void bench_double_free(void) {
    uintptr_t p = sehtag_halloc_const(32, 0xF);
    sehtag_hfree(p);
    uint32_t before = sehtag_fault_count();
    sehtag_expect_fault(SEHTAG_FAULT_DOUBLE_FREE);
    perf_snapshot_t s = perf_snapshot();
    sehtag_hfree(p);
    uint32_t pass = sehtag_fault_observed_since(before, SEHTAG_FAULT_DOUBLE_FREE);
    log_measured("hfree_double_free", 0, 1, s, 0, pass);
}

int main(void) {
    platform_init();
    log_csv_header();
    switch (BENCH_SCENARIO) {
        case 0: bench_checked_load_hit(); break;
        case 1: bench_checked_load_miss(); break;
        case 2: bench_ldmeta(0); break;
        case 3: bench_ldmeta(1); break;
        case 4: bench_alloc_free_pair(); break;
        case 5: bench_double_free(); break;
        default: platform_finish(0);
    }
    platform_finish(1);
}
