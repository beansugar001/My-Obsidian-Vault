#include <stdint.h>
#include "../common/sehtag_instr.h"
#include "../common/perf_counter.h"
#include "../common/test_log.h"

#ifndef MAX_OBJECTS
#define MAX_OBJECTS 64u
#endif
#ifndef TOTAL_ACCESSES
#define TOTAL_ACCESSES 1000000u
#endif
#ifndef WARMUP_ACCESSES
#define WARMUP_ACCESSES 10000u
#endif
#ifndef TRACE_MODE
#define TRACE_MODE 0
#endif

static uintptr_t obj[MAX_OBJECTS];
static volatile uint32_t sink;

static uint32_t trace_index(uint32_t access, uint32_t n) {
    if (TRACE_MODE == 0 || n <= 2u) return access % n;
    if ((access & 1u) == 0u) return (access >> 1) & 1u;
    return 2u + ((access >> 1) % (n - 2u));
}

static void run_workset(uint32_t n) {
    uint32_t ok = (n > 0u && n <= MAX_OBJECTS);
    for (uint32_t i = 0; i < n && ok; ++i) {
        uint32_t tag = (TRACE_MODE == 1 && i < 2u) ? 0xFu : 0x3u;
        obj[i] = sehtag_halloc_const(32, tag);
        if (!obj[i]) ok = 0;
        else ((volatile uint32_t *)obj[i])[0] = i;
    }
    for (uint32_t a = 0; a < WARMUP_ACCESSES && ok; ++a)
        sink += ((volatile uint32_t *)obj[trace_index(a, n)])[0];

    perf_snapshot_t s = perf_snapshot();
    for (uint32_t a = 0; a < TOTAL_ACCESSES && ok; ++a)
        sink += ((volatile uint32_t *)obj[trace_index(a, n)])[0];
    perf_snapshot_t d = perf_delta(perf_snapshot(), s);
    log_csv_row(TRACE_MODE ? "metacache_hotspot" : "metacache_round_robin",
                n, 0, TOTAL_ACCESSES, d, ok);
    log_kv("mc_hit_high", d.mc_hit_high);
    log_kv("mc_miss_high", d.mc_miss_high);
    log_kv("mc_hit_low", d.mc_hit_low);
    log_kv("mc_miss_low", d.mc_miss_low);
    for (uint32_t i = 0; i < n; ++i) if (obj[i]) sehtag_hfree(obj[i]);
}

int main(void) {
    const uint32_t sizes[] = {1,2,4,8,9,16,32,64};
    platform_init(); log_csv_header();
    for (uint32_t i = 0; i < sizeof(sizes)/sizeof(sizes[0]); ++i) run_workset(sizes[i]);
    platform_finish(1);
}
