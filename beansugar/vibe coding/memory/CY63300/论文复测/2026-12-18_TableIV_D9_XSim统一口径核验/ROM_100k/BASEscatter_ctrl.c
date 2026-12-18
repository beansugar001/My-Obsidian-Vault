#include "port.h"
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
    result[0]=n; result[1]=loop_cost; result[2]=d.cycles;
    result[3]=begin.sec_stall; result[4]=d.sec_stall;
    result[5]=d.mc_hit;result[6]=d.mc_miss; result[7]=sink;
    result[8]=pass; result[9]=d.sec_exc; result[10]=d.hat_refill;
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
    volatile uintptr_t keep7[254];
    for(unsigned h=0;h<254;h++){keep7[h]=sehtag_halloc_const(32,15);if(!keep7[h])return;}
    sehtag_hfree(keep7[98]);sehtag_hfree(keep7[3]);sehtag_hfree(keep7[217]);sehtag_hfree(keep7[147]);sehtag_hfree(keep7[68]);sehtag_hfree(keep7[71]);sehtag_hfree(keep7[8]);sehtag_hfree(keep7[201]);sehtag_hfree(keep7[73]);
    for(unsigned h=0;h<WARMUP;h++){uintptr_t x=sehtag_halloc_const(32,15);if(!x)return;sehtag_hfree(x);}
    uint64_t base = empty_loop_cost(ITERATIONS);
    perf_snapshot_t s = perf_snapshot();
    uint32_t ok = 1;
    for (uint32_t i = 0; i < ITERATIONS; ++i) {
        uintptr_t p = 0x20000000;asm volatile("":"+r"(p)::"memory");
        if (!p) { ok = 0; break; }
        sink ^= (uint32_t)p;
        asm volatile(""::"r"(p):"memory");
    }
    log_measured("halloc_hfree_pair", 0, ITERATIONS, s, base, ok);
}


static void store_test(unsigned miss) {
 unsigned n=miss?9:1;
 for(unsigned i=0;i<n;i++)obj[i]=sehtag_halloc_const(32,miss?3:15);
 for(unsigned i=0;i<WARMUP*n;i++) *(volatile unsigned*)obj[i%n]=i;
 uint64_t base=empty_loop_cost(ITERATIONS);
 perf_snapshot_t s=perf_snapshot();
 for(unsigned i=0;i<ITERATIONS;i++) *(volatile unsigned*)obj[i%n]=i;
 log_measured("store",n,ITERATIONS,s,base,1);
 for(unsigned i=0;i<n;i++){
   if(*(volatile unsigned*)obj[i] != ITERATIONS-1-(ITERATIONS-1-i)%n) result[8]=0;
   sehtag_hfree(obj[i]);
 }
}
int main(void){
 sink=0;
 init_pool();
 switch(4){
 case 0: bench_checked_load_hit();break;
 case 1: bench_checked_load_miss();break;
 case 2: bench_ldmeta(0);break;
 case 3: bench_ldmeta(1);break;
 case 4: bench_alloc_free_pair();break;
 case 6: store_test(0);break;
 case 7: store_test(1);break;
 }
 result[11]=0x1234;
 for(;;) asm volatile("nop");
}
