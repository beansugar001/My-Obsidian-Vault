#include <stdint.h>
#include "../common/sehtag_instr.h"
#include "../common/perf_counter.h"
#include "../common/test_log.h"
#include "../common/trap_record.h"

#ifndef LIVE_MAX
#define LIVE_MAX 64u
#endif
#ifndef OPS
#define OPS 100000u
#endif
#ifndef PATTERN
#define PATTERN 1u
#endif
#ifndef SEED
#define SEED 1u
#endif
#ifndef INJECT_PERIOD
#define INJECT_PERIOD 997u
#endif

typedef struct { uintptr_t ptr; uintptr_t stale; uint32_t size; uint32_t live; uint32_t generation; } shadow_t;
static shadow_t sh[LIVE_MAX];
static uint32_t rng = SEED;
static volatile uint32_t sink;

static uint32_t xorshift32(void) { uint32_t x=rng; x^=x<<13; x^=x>>17; x^=x<<5; return rng=x; }
static uint32_t choose_size(uint32_t op) {
    static const uint32_t s[] = {8,16,32,64,128};
    if (PATTERN == 1u) return 32u;
    if (PATTERN == 2u) return (op & 1u) ? 16u : 128u;
    return s[xorshift32() % 5u];
}
static uint32_t choose_slot(uint32_t op) {
    if (PATTERN == 5u) return LIVE_MAX - 1u - (op % LIVE_MAX);
    return xorshift32() % LIVE_MAX;
}
static uint32_t expect_fault_access(uintptr_t addr, uint32_t code, uint32_t write_oob) {
#if SEHTAG_HOST_EMULATION
    (void)addr; (void)code; (void)write_oob; return 1u;
#else
    uint32_t before=sehtag_fault_count(); sehtag_expect_fault(code);
    if (write_oob) *(volatile uint8_t *)addr = 0xA5u; else sink ^= *(volatile uint8_t *)addr;
    return sehtag_fault_observed_since(before, code);
#endif
}

int main(void) {
    platform_init(); log_csv_header();
    uint32_t ok=1, injected=0, detected=0;
    perf_snapshot_t s=perf_snapshot();
    for (uint32_t op=0; op<OPS; ++op) {
        uint32_t i=choose_slot(op); shadow_t *e=&sh[i];
        uint32_t allocate = !e->live;
        if (PATTERN == 4u && e->live) allocate = 0;
        if (allocate) {
            e->size=choose_size(op); e->ptr=sehtag_halloc_const(e->size, 0xF);
            if (!e->ptr) { ok=0; break; }
            e->live=1; e->generation++; *(volatile uint8_t *)e->ptr=(uint8_t)op;
        } else {
            sink += *(volatile uint8_t *)e->ptr;
            e->stale=e->ptr; sehtag_hfree(e->ptr); e->ptr=0; e->live=0;
            if (PATTERN == 4u) {
                e->ptr=sehtag_halloc_const(choose_size(op),0xF); e->live=(e->ptr!=0); e->generation++;
            }
        }
        if ((op % INJECT_PERIOD)==0u && op>0u) {
            injected++;
            if (PATTERN==3u || PATTERN==7u) {
                uintptr_t stale=sh[(i+1u)%LIVE_MAX].stale;
                if (stale) detected += expect_fault_access(stale, SEHTAG_FAULT_UAF, 0);
            } else if (PATTERN==4u && e->stale) {
                detected += expect_fault_access(e->stale, SEHTAG_FAULT_GEN_MISMATCH, 0);
            } else if (e->live) {
                detected += expect_fault_access(e->ptr + e->size, SEHTAG_FAULT_BOUNDS, 1);
            }
        }
    }
    for (uint32_t i=0;i<LIVE_MAX;++i) if (sh[i].live) sehtag_hfree(sh[i].ptr);
    perf_snapshot_t d=perf_delta(perf_snapshot(),s);
#if !SEHTAG_HOST_EMULATION
    ok &= (detected==injected);
#endif
    log_kv("faults_injected",injected); log_kv("faults_detected",detected);
    log_kv("max_hat_occupancy",read_hat_occupancy()); log_kv("max_quarantine_occupancy",read_quar_occupancy());
    log_csv_row("adversarial_alloc",PATTERN,SEED,OPS,d,ok);
    platform_finish(ok);
}
