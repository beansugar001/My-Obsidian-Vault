#ifndef PERF_COUNTER_H
#define PERF_COUNTER_H

#include <stdint.h>

#ifndef SEHTAG_COUNTERS_AVAILABLE
#define SEHTAG_COUNTERS_AVAILABLE 0
#endif

#define STR1(x) #x
#define STR(x) STR1(x)

static inline uint64_t read_mcycle(void) {
#if defined(__riscv)
    uint32_t hi0, lo, hi1;
    do {
        __asm__ volatile ("csrr %0, mcycleh" : "=r"(hi0));
        __asm__ volatile ("csrr %0, mcycle"  : "=r"(lo));
        __asm__ volatile ("csrr %0, mcycleh" : "=r"(hi1));
    } while (hi0 != hi1);
    return ((uint64_t)hi1 << 32) | lo;
#else
    return 0;
#endif
}

static inline uint64_t read_minstret(void) {
#if defined(__riscv)
    uint32_t hi0, lo, hi1;
    do {
        __asm__ volatile ("csrr %0, minstreth" : "=r"(hi0));
        __asm__ volatile ("csrr %0, minstret"  : "=r"(lo));
        __asm__ volatile ("csrr %0, minstreth" : "=r"(hi1));
    } while (hi0 != hi1);
    return ((uint64_t)hi1 << 32) | lo;
#else
    return 0;
#endif
}


#ifndef CSR_MC_HIT
#define CSR_MC_HIT          0x7C0
#define CSR_MC_MISS         0x7C1
#define CSR_HAT_REFILL      0x7C2
#define CSR_SEC_STALL       0x7C3
#define CSR_SEC_EXC         0x7C4
#define CSR_HAT_OCC         0x7C5
#define CSR_QUAR_OCC        0x7C6
#define CSR_HAT_ALLOC_SCAN  0x7C7
#define CSR_HAT_STATE_UPD   0x7C8
#define CSR_MC_HIT_HIGH     0x7C9
#define CSR_MC_MISS_HIGH    0x7CA
#define CSR_MC_HIT_LOW      0x7CB
#define CSR_MC_MISS_LOW     0x7CC
#endif

#if defined(__riscv) && SEHTAG_COUNTERS_AVAILABLE
#define READ_CSR32_CONST(CSR_NUM)                                            \
    ({ uint32_t _v; __asm__ volatile ("csrr %0, " STR(CSR_NUM) : "=r"(_v)); _v; })
#else
#define READ_CSR32_CONST(CSR_NUM) ((uint32_t)0u)
#endif

static inline uint32_t read_mc_hit(void)         { return READ_CSR32_CONST(CSR_MC_HIT); }
static inline uint32_t read_mc_miss(void)        { return READ_CSR32_CONST(CSR_MC_MISS); }
static inline uint32_t read_hat_refill(void)     { return READ_CSR32_CONST(CSR_HAT_REFILL); }
static inline uint32_t read_sec_stall(void)      { return READ_CSR32_CONST(CSR_SEC_STALL); }
static inline uint32_t read_sec_exc(void)        { return READ_CSR32_CONST(CSR_SEC_EXC); }
static inline uint32_t read_hat_occupancy(void)  { return READ_CSR32_CONST(CSR_HAT_OCC); }
static inline uint32_t read_quar_occupancy(void) { return READ_CSR32_CONST(CSR_QUAR_OCC); }
static inline uint32_t read_hat_alloc_scan(void) { return READ_CSR32_CONST(CSR_HAT_ALLOC_SCAN); }
static inline uint32_t read_hat_state_update(void){ return READ_CSR32_CONST(CSR_HAT_STATE_UPD); }
static inline uint32_t read_mc_hit_high(void)    { return READ_CSR32_CONST(CSR_MC_HIT_HIGH); }
static inline uint32_t read_mc_miss_high(void)   { return READ_CSR32_CONST(CSR_MC_MISS_HIGH); }
static inline uint32_t read_mc_hit_low(void)     { return READ_CSR32_CONST(CSR_MC_HIT_LOW); }
static inline uint32_t read_mc_miss_low(void)    { return READ_CSR32_CONST(CSR_MC_MISS_LOW); }

#undef READ_CSR32_CONST

typedef struct {
    uint64_t cycles;
    uint64_t instret;
    uint32_t mc_hit;
    uint32_t mc_miss;
    uint32_t hat_refill;
    uint32_t hat_alloc_scan;
    uint32_t hat_state_update;
    uint32_t sec_stall;
    uint32_t sec_exc;
    uint32_t mc_hit_high;
    uint32_t mc_miss_high;
    uint32_t mc_hit_low;
    uint32_t mc_miss_low;
} perf_snapshot_t;

static inline perf_snapshot_t perf_snapshot(void) {
    perf_snapshot_t s;
    s.cycles = read_mcycle();
    s.instret = read_minstret();
    s.mc_hit = read_mc_hit();
    s.mc_miss = read_mc_miss();
    s.hat_refill = read_hat_refill();
    s.hat_alloc_scan = read_hat_alloc_scan();
    s.hat_state_update = read_hat_state_update();
    s.sec_stall = read_sec_stall();
    s.sec_exc = read_sec_exc();
    s.mc_hit_high = read_mc_hit_high();
    s.mc_miss_high = read_mc_miss_high();
    s.mc_hit_low = read_mc_hit_low();
    s.mc_miss_low = read_mc_miss_low();
    return s;
}

static inline perf_snapshot_t perf_delta(perf_snapshot_t end, perf_snapshot_t begin) {
    perf_snapshot_t d;
    d.cycles = end.cycles - begin.cycles;
    d.instret = end.instret - begin.instret;
    d.mc_hit = end.mc_hit - begin.mc_hit;
    d.mc_miss = end.mc_miss - begin.mc_miss;
    d.hat_refill = end.hat_refill - begin.hat_refill;
    d.hat_alloc_scan = end.hat_alloc_scan - begin.hat_alloc_scan;
    d.hat_state_update = end.hat_state_update - begin.hat_state_update;
    d.sec_stall = end.sec_stall - begin.sec_stall;
    d.sec_exc = end.sec_exc - begin.sec_exc;
    d.mc_hit_high = end.mc_hit_high - begin.mc_hit_high;
    d.mc_miss_high = end.mc_miss_high - begin.mc_miss_high;
    d.mc_hit_low = end.mc_hit_low - begin.mc_hit_low;
    d.mc_miss_low = end.mc_miss_low - begin.mc_miss_low;
    return d;
}

#endif
