#include "p15j_common.h"

/* M4 Unified 10-Row Table IV Firmware (Same C Template for SEHTAG and BASE_DIRECT)
 * -DALLOC_KIND=0 (SEHTAG) | 2 (BASE_DIRECT)
 * -DT4_ROW=1..10 (plus 11 = R1 fresh-200 no-warmup diagnostic, 14 = R4 enqueue-vs-evict diagnostic)
 * -DWARMUP_N=1000 | -DOPS_N=100000
 * 100% Isomorphic Disassembly: cnt=B in register (no volatile stack reload inside timed loops).
 */
#ifndef ALLOC_KIND
#define ALLOC_KIND 0
#endif
#ifndef T4_ROW
#define T4_ROW 1
#endif
#ifndef WARMUP_N
#define WARMUP_N 1000u
#endif
#ifndef OPS_N
#define OPS_N 100000u
#endif

#define POOL_N     256u
#define POOL_BASE  0x20000000u
#define POOL_END   (POOL_BASE + (POOL_N << 6))

static volatile uintptr_t obj[260];
static volatile uintptr_t emp_buf[260];
static volatile uint32_t sink;

__attribute__((naked)) void trap_handler(void) {
    asm volatile("addi x30, x30, 4\n jalr x0, 0(x30)\n");
}

#if ALLOC_KIND == 2
static uintptr_t free_head_ptr;
static void pool_init(void) {
    for (uint32_t i = 0; i < POOL_N - 1u; i++) {
        uintptr_t cur = POOL_BASE + (i << 6);
        uintptr_t nxt = POOL_BASE + ((i + 1u) << 6);
        *(volatile uintptr_t *)cur = nxt;
    }
    *(volatile uintptr_t *)(POOL_BASE + ((POOL_N - 1u) << 6)) = 0u;
    free_head_ptr = POOL_BASE;
}
static inline uintptr_t do_alloc(void) {
    uintptr_t p = free_head_ptr;
    if (!p) return 0u;
    free_head_ptr = *(volatile uintptr_t *)p;
    return p;
}
static inline void do_free(uintptr_t p) {
    if (p < POOL_BASE || p >= POOL_END || (p & 63u)) return;
    *(volatile uintptr_t *)p = free_head_ptr;
    free_head_ptr = p;
}
#else
static void pool_init(void) {}
static inline uintptr_t do_alloc(void) { return halloc_hw(32, 0xF); }
static inline void do_free(uintptr_t p) { hfree_hw(p); }
#endif

static __attribute__((noinline)) uint32_t emp_store_loop(volatile uint32_t n, uintptr_t val) {
    uint32_t cnt = n, t0 = rdcycle();
    for (uint32_t i = 0; i < cnt; i++) { emp_buf[i] = val; asm volatile("" ::: "memory"); }
    return rdcycle() - t0;
}
static __attribute__((noinline)) uint32_t emp_load_loop(volatile uint32_t n) {
    uint32_t cnt = n, acc = 0u, t0 = rdcycle();
    for (uint32_t i = 0; i < cnt; i++) { acc = (uint32_t)emp_buf[i]; asm volatile("" ::: "memory"); }
    uint32_t dt = rdcycle() - t0; sink = acc; return dt;
}
static __attribute__((noinline)) uint32_t emp_plain_loop(volatile uint32_t n) {
    uint32_t cnt = n, t0 = rdcycle();
    for (uint32_t i = 0; i < cnt; i++) asm volatile("" ::: "memory");
    return rdcycle() - t0;
}
static __attribute__((noinline)) uint32_t emp_unroll3_store(uintptr_t val) {
    uint32_t t0 = rdcycle();
    emp_buf[245] = val; emp_buf[246] = val; emp_buf[247] = val;
    return rdcycle() - t0;
}
static __attribute__((noinline)) uint32_t emp_unroll9_plain(volatile uint32_t reps) {
    uint32_t cnt = reps, t0 = rdcycle();
    for (uint32_t i = 0; i < cnt; i++) {
        asm volatile("" ::: "memory"); asm volatile("" ::: "memory"); asm volatile("" ::: "memory");
        asm volatile("" ::: "memory"); asm volatile("" ::: "memory"); asm volatile("" ::: "memory");
        asm volatile("" ::: "memory"); asm volatile("" ::: "memory"); asm volatile("" ::: "memory");
    }
    return rdcycle() - t0;
}

int main(void) {
    pool_init();
#if ALLOC_KIND == 0
    set_mtvec(trap_handler);
#endif

#if T4_ROW == 1
    /* R1: halloc / free-pool (steady 100k, B=200, cnt in register) */
    volatile uint32_t B_vol = 200u;
    uint32_t cnt = B_vol;
    uint32_t w_batches = (WARMUP_N + 199u) / 200u;
    for (uint32_t w = 0; w < w_batches; w++) {
        for (uint32_t i = 0; i < cnt; i++) obj[i] = do_alloc();
        for (uint32_t i = 0; i < cnt; i++) do_free(obj[i]);
    }
    uint32_t batches = OPS_N / 200u;
    uint32_t emp_one = emp_store_loop(cnt, POOL_BASE);
    uint32_t tot_cyc = 0u, fail_cnt = 0u, csum = 0u;
    MARK_START();
    for (uint32_t b = 0; b < batches; b++) {
        uint32_t t0 = rdcycle();
        for (uint32_t i = 0; i < cnt; i++) {
            obj[i] = do_alloc();
            asm volatile("" ::: "memory");
        }
        tot_cyc += (rdcycle() - t0);
        for (uint32_t i = 0; i < cnt; i++) {
            uintptr_t p = obj[i];
            if (!p) fail_cnt++;
            csum ^= (uint32_t)p;
            do_free(p);
        }
    }
    MBOX[0] = tot_cyc; MBOX[1] = emp_one * batches; MBOX[2] = batches * 200u; MBOX[3] = emp_one; MBOX[4] = fail_cnt; MBOX[5] = csum;
    MARK_END();

#elif T4_ROW == 11
    /* R1_FRESH: First-time allocation into never-used MEM_FREE slots & fresh blocks (N=200, no warmup) */
    volatile uint32_t B_vol = 200u;
    uint32_t cnt = B_vol;
    uint32_t emp_one = emp_store_loop(cnt, POOL_BASE);
    uint32_t fail_cnt = 0u, csum = 0u;
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < cnt; i++) {
        obj[i] = do_alloc();
        asm volatile("" ::: "memory");
    }
    uint32_t dt = rdcycle() - t0;
    for (uint32_t i = 0; i < cnt; i++) { if (!obj[i]) fail_cnt++; csum ^= (uint32_t)obj[i]; }
    MBOX[0] = dt; MBOX[1] = emp_one; MBOX[2] = 200u; MBOX[3] = emp_one; MBOX[4] = fail_cnt; MBOX[5] = csum;
    MARK_END();

#elif T4_ROW == 2
    /* R2: halloc / quarantine reuse (both BASE & SEHTAG prefill identical 16 objects then free 16; B=8) */
    for (uint32_t i = 0; i < 16u; i++) obj[i] = do_alloc();
    for (uint32_t i = 0; i < 16u; i++) do_free(obj[i]);
    volatile uint32_t B_vol = 8u;
    uint32_t cnt = B_vol;
    uint32_t w_batches = (WARMUP_N + 7u) / 8u;
    for (uint32_t w = 0; w < w_batches; w++) {
        for (uint32_t i = 0; i < cnt; i++) obj[i] = do_alloc();
        for (uint32_t i = 0; i < cnt; i++) do_free(obj[i]);
    }
    uint32_t batches = OPS_N / 8u;
    uint32_t emp_one = emp_store_loop(cnt, POOL_BASE);
    uint32_t tot_cyc = 0u, fail_cnt = 0u, csum = 0u;
    MARK_START();
    for (uint32_t b = 0; b < batches; b++) {
        uint32_t t0 = rdcycle();
        for (uint32_t i = 0; i < cnt; i++) {
            obj[i] = do_alloc();
            asm volatile("" ::: "memory");
        }
        tot_cyc += (rdcycle() - t0);
        for (uint32_t i = 0; i < cnt; i++) {
            uintptr_t p = obj[i];
            if (!p) fail_cnt++;
            csum ^= (uint32_t)p;
            do_free(p);
        }
    }
    MBOX[0] = tot_cyc; MBOX[1] = emp_one * batches; MBOX[2] = batches * 8u; MBOX[3] = emp_one; MBOX[4] = fail_cnt; MBOX[5] = csum;
    MARK_END();

#elif T4_ROW == 3
    /* R3: halloc / HAT near-full (S2 anchor: 245 live + 8 Q, B=3 unrolled, 99,999 ops) */
    for (uint32_t i = 0; i < 256u; i++) obj[i] = do_alloc();
    for (uint32_t i = 248u; i < 256u; i++) do_free(obj[i]);
    uint32_t w_batches = WARMUP_N / 3u;
    for (uint32_t w = 0; w < w_batches; w++) {
        do_free(obj[245]); do_free(obj[246]); do_free(obj[247]);
        obj[245] = do_alloc(); obj[246] = do_alloc(); obj[247] = do_alloc();
    }
    uint32_t batches = OPS_N / 3u;
    uint32_t emp_one = emp_unroll3_store(POOL_BASE);
    uint32_t tot_cyc = 0u, fail_cnt = 0u, csum = 0u;
    MARK_START();
    for (uint32_t b = 0; b < batches; b++) {
        do_free(obj[245]); do_free(obj[246]); do_free(obj[247]);
        uint32_t t0 = rdcycle();
        uintptr_t p0 = do_alloc();
        uintptr_t p1 = do_alloc();
        uintptr_t p2 = do_alloc();
        obj[245] = p0; obj[246] = p1; obj[247] = p2;
        tot_cyc += (rdcycle() - t0);
        if (!p0 || !p1 || !p2) fail_cnt++;
        csum ^= (uint32_t)(p0 ^ p1 ^ p2);
    }
    MBOX[0] = tot_cyc; MBOX[1] = emp_one * batches; MBOX[2] = batches * 3u; MBOX[3] = emp_one; MBOX[4] = fail_cnt; MBOX[5] = csum;
    MARK_END();

#elif T4_ROW == 4
    /* R4: hfree / normal (B=128, 99,968 ops, cnt in register) */
    volatile uint32_t B_vol = 128u;
    uint32_t cnt = B_vol;
    uint32_t w_batches = (WARMUP_N + 127u) / 128u;
    for (uint32_t w = 0; w < w_batches; w++) {
        for (uint32_t i = 0; i < cnt; i++) obj[i] = do_alloc();
        for (uint32_t i = 0; i < cnt; i++) do_free(obj[i]);
    }
    uint32_t batches = OPS_N / 128u;
    uint32_t emp_one = emp_load_loop(cnt);
    uint32_t tot_cyc = 0u, fail_cnt = 0u;
    MARK_START();
    for (uint32_t b = 0; b < batches; b++) {
        for (uint32_t i = 0; i < cnt; i++) obj[i] = do_alloc();
        uint32_t t0 = rdcycle();
        for (uint32_t i = 0; i < cnt; i++) {
            do_free(obj[i]);
            asm volatile("" ::: "memory");
        }
        tot_cyc += (rdcycle() - t0);
    }
    MBOX[0] = tot_cyc; MBOX[1] = emp_one * batches; MBOX[2] = batches * 128u; MBOX[3] = emp_one; MBOX[4] = fail_cnt; MBOX[5] = 0u;
    MARK_END();

#elif T4_ROW == 14
    /* R4_SPLIT: Separate enqueue-only (Q=0..7, 8 ops) vs full-queue evict (Q=8, 120 ops) */
    for (uint32_t i = 0; i < 128u; i++) obj[i] = do_alloc();
    volatile uint32_t B8 = 8u, B120 = 120u;
    uint32_t c8 = B8, c120 = B120;
    uint32_t emp8 = emp_load_loop(c8), emp120 = emp_load_loop(c120);
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < c8; i++) { do_free(obj[i]); asm volatile("" ::: "memory"); }
    uint32_t dt_enq = rdcycle() - t0;
    MBOX[0] = dt_enq; MBOX[1] = emp8; MBOX[2] = 8u; MBOX[3] = emp8; MBOX[4] = 0u; MBOX[5] = 0u;
    MARK_END();
    MARK_START();
    t0 = rdcycle();
    for (uint32_t i = 0; i < c120; i++) { do_free(obj[8u + i]); asm volatile("" ::: "memory"); }
    uint32_t dt_ev = rdcycle() - t0;
    MBOX[0] = dt_ev; MBOX[1] = emp120; MBOX[2] = 120u; MBOX[3] = emp120; MBOX[4] = 0u; MBOX[5] = 1u;
    MARK_END();

#elif T4_ROW == 5
    /* R5: hfree / double-free (detect-only without trap jump; ALLOW_FAULT=1) */
    set_mtvec((void (*)(void))0);
    uintptr_t p = do_alloc();
    do_free(p);
    for (uint32_t w = 0; w < WARMUP_N; w++) do_free(p);
    uint32_t emp = emp_plain_loop(OPS_N);
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < OPS_N; i++) do_free(p);
    uint32_t dt = rdcycle() - t0;
    MBOX[0] = dt; MBOX[1] = emp; MBOX[2] = OPS_N; MBOX[3] = 0u; MBOX[4] = 0u; MBOX[5] = 0u;
    MARK_END();

#elif T4_ROW == 6
    /* R6: LDMeta / hit */
    uintptr_t p = do_alloc();
    uint32_t acc = 0u;
    for (uint32_t w = 0; w < WARMUP_N; w++) acc = ldmeta_hw(p);
    uint32_t emp = emp_plain_loop(OPS_N);
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < OPS_N; i++) acc = ldmeta_hw(p);
    uint32_t dt = rdcycle() - t0; sink = acc;
    MBOX[0] = dt; MBOX[1] = emp; MBOX[2] = OPS_N; MBOX[3] = 0u; MBOX[4] = 0u; MBOX[5] = acc;
    MARK_END();

#elif T4_ROW == 7
    /* R7: LDMeta / miss (9 objects tag=0xF -> 100% true miss) */
    uintptr_t p0=do_alloc(), p1=do_alloc(), p2=do_alloc(), p3=do_alloc(), p4=do_alloc();
    uintptr_t p5=do_alloc(), p6=do_alloc(), p7=do_alloc(), p8=do_alloc();
    uint32_t acc = 0u, w_reps = (WARMUP_N + 8u) / 9u;
    for (uint32_t w = 0; w < w_reps; w++) {
        acc = ldmeta_hw(p0); acc = ldmeta_hw(p1); acc = ldmeta_hw(p2);
        acc = ldmeta_hw(p3); acc = ldmeta_hw(p4); acc = ldmeta_hw(p5);
        acc = ldmeta_hw(p6); acc = ldmeta_hw(p7); acc = ldmeta_hw(p8);
    }
    uint32_t reps = OPS_N / 9u;
    uint32_t emp = emp_unroll9_plain(reps);
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < reps; i++) {
        acc = ldmeta_hw(p0); acc = ldmeta_hw(p1); acc = ldmeta_hw(p2);
        acc = ldmeta_hw(p3); acc = ldmeta_hw(p4); acc = ldmeta_hw(p5);
        acc = ldmeta_hw(p6); acc = ldmeta_hw(p7); acc = ldmeta_hw(p8);
    }
    uint32_t dt = rdcycle() - t0; sink = acc;
    MBOX[0] = dt; MBOX[1] = emp; MBOX[2] = reps * 9u; MBOX[3] = 0u; MBOX[4] = 0u; MBOX[5] = acc;
    MARK_END();

#elif T4_ROW == 8
    /* R8: Checked load/store / hit (separate Load and Store regions + readback verification) */
    volatile uint32_t *q = (volatile uint32_t *)do_alloc();
    q[0] = 0x55AA1234u;
    for (uint32_t w = 0; w < WARMUP_N; w++) { sink = q[0]; q[0] = 0x55AA1234u; }
    uint32_t emp = emp_plain_loop(OPS_N);
    uint32_t v = 0u;
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < OPS_N; i++) asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q) : "memory");
    uint32_t dt_ld = rdcycle() - t0; sink = v;
    MBOX[0] = dt_ld; MBOX[1] = emp; MBOX[2] = OPS_N; MBOX[3] = 0u; MBOX[4] = (v != 0x55AA1234u); MBOX[5] = v;
    MARK_END();
    MARK_START();
    t0 = rdcycle();
    for (uint32_t i = 0; i < OPS_N; i++) asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q) : "memory");
    uint32_t dt_st = rdcycle() - t0;
    uint32_t rb = q[0];
    MBOX[0] = dt_st; MBOX[1] = emp; MBOX[2] = OPS_N; MBOX[3] = 1u; MBOX[4] = (rb != (OPS_N - 1u)); MBOX[5] = rb;
    MARK_END();

#elif T4_ROW == 9
    /* R9: Checked load/store / miss (9 objects tag=0xF -> 100% miss, separate Load and Store) */
    volatile uint32_t *q0=(volatile uint32_t*)do_alloc(), *q1=(volatile uint32_t*)do_alloc(), *q2=(volatile uint32_t*)do_alloc();
    volatile uint32_t *q3=(volatile uint32_t*)do_alloc(), *q4=(volatile uint32_t*)do_alloc(), *q5=(volatile uint32_t*)do_alloc();
    volatile uint32_t *q6=(volatile uint32_t*)do_alloc(), *q7=(volatile uint32_t*)do_alloc(), *q8=(volatile uint32_t*)do_alloc();
    q0[0]=0; q1[0]=1; q2[0]=2; q3[0]=3; q4[0]=4; q5[0]=5; q6[0]=6; q7[0]=7; q8[0]=8;
    uint32_t v = 0u, w_reps = (WARMUP_N + 8u) / 9u;
    for (uint32_t w = 0; w < w_reps; w++) {
        v=q0[0]; v=q1[0]; v=q2[0]; v=q3[0]; v=q4[0]; v=q5[0]; v=q6[0]; v=q7[0]; v=q8[0];
    }
    uint32_t reps = OPS_N / 9u;
    uint32_t emp = emp_unroll9_plain(reps);
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < reps; i++) {
        asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q0) : "memory"); asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q1) : "memory");
        asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q2) : "memory"); asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q3) : "memory");
        asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q4) : "memory"); asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q5) : "memory");
        asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q6) : "memory"); asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q7) : "memory");
        asm volatile("lw %0, 0(%1)" : "=r"(v) : "r"(q8) : "memory");
    }
    uint32_t dt_ld = rdcycle() - t0; sink = v;
    MBOX[0] = dt_ld; MBOX[1] = emp; MBOX[2] = reps * 9u; MBOX[3] = 0u; MBOX[4] = (v != 8u); MBOX[5] = v;
    MARK_END();
    MARK_START();
    t0 = rdcycle();
    for (uint32_t i = 0; i < reps; i++) {
        asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q0) : "memory"); asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q1) : "memory");
        asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q2) : "memory"); asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q3) : "memory");
        asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q4) : "memory"); asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q5) : "memory");
        asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q6) : "memory"); asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q7) : "memory");
        asm volatile("sw %0, 0(%1)" :: "r"(i), "r"(q8) : "memory");
    }
    uint32_t dt_st = rdcycle() - t0;
    uint32_t rb = q8[0];
    MBOX[0] = dt_st; MBOX[1] = emp; MBOX[2] = reps * 9u; MBOX[3] = 1u; MBOX[4] = (rb != (reps - 1u)); MBOX[5] = rb;
    MARK_END();

#elif T4_ROW == 10
    /* R10: Bounds/UAF detect -> handler (separate OOB & UAF; trap_handler records entry_lat in monitor + full return in sw) */
    volatile uint32_t *q = (volatile uint32_t *)do_alloc();
    uintptr_t uaf_p = do_alloc();
    do_free(uaf_p);
    volatile uint32_t *quaf = (volatile uint32_t *)uaf_p;
    for (uint32_t w = 0; w < WARMUP_N; w++) {
        uint32_t v = 0xCAFE0000u; asm volatile("lw %0, 32(%1)" : "+r"(v) : "r"(q) : "memory");
    }
    uint32_t emp = emp_plain_loop(OPS_N);
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t i = 0; i < OPS_N; i++) {
        uint32_t v = 0xCAFE0001u; asm volatile("lw %0, 32(%1)" : "+r"(v) : "r"(q) : "memory");
    }
    uint32_t dt_oob = rdcycle() - t0;
    MBOX[0] = dt_oob; MBOX[1] = emp; MBOX[2] = OPS_N; MBOX[3] = 0u; MBOX[4] = 0u; MBOX[5] = 0u;
    MARK_END();
    MARK_START();
    t0 = rdcycle();
    for (uint32_t i = 0; i < OPS_N; i++) {
        uint32_t v = 0xCAFE0002u; asm volatile("lw %0, 0(%1)" : "+r"(v) : "r"(quaf) : "memory");
    }
    uint32_t dt_uaf = rdcycle() - t0;
    MBOX[0] = dt_uaf; MBOX[1] = emp; MBOX[2] = OPS_N; MBOX[3] = 1u; MBOX[4] = 0u; MBOX[5] = 0u;
    MARK_END();
#endif

    if (MBOX[4] != 0u) { MARK_FAIL(); for (;;) {} }
    MARK_PASS();
    for (;;) {}
}
