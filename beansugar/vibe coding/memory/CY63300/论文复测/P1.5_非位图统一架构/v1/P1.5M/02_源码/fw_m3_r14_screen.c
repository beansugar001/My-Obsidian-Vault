#include "p15j_common.h"

/* M3 R1..R4 Paired Screening (100% Isomorphic Disassembly: cnt=B in register, NO volatile loop reload!)
 * -DALLOC_KIND=0 (SEHTAG) | 1 (BASE_IDX) | 2 (BASE_DIRECT)
 * -DROW_ID=1 (free-pool B=200) | 2 (reuse B=8) | 3 (near-full S2 B=3) | 4 (hfree normal B=128)
 * -DWARMUP_N=1000 | -DOPS_N=4000 (screening) or 100000 (formal)
 */
#ifndef ALLOC_KIND
#define ALLOC_KIND 0
#endif
#ifndef ROW_ID
#define ROW_ID 1
#endif
#ifndef WARMUP_N
#define WARMUP_N 1000u
#endif
#ifndef OPS_N
#define OPS_N 4000u
#endif

#define POOL_N     256u
#define POOL_BASE  0x20000000u
#define POOL_END   (POOL_BASE + (POOL_N << 6))

static volatile uintptr_t obj[260];
static volatile uintptr_t emp_buf[260];
static volatile uint32_t sink;

#if ALLOC_KIND == 1
static uint32_t next_idx[POOL_N];
static uint32_t free_head_idx;
static void pool_init(void) {
    for (uint32_t i = 0; i < POOL_N - 1u; i++) next_idx[i] = i + 1u;
    next_idx[POOL_N - 1u] = 0xFFFFFFFFu;
    free_head_idx = 0u;
}
static inline uintptr_t do_alloc(void) {
    uint32_t h = free_head_idx;
    if (h == 0xFFFFFFFFu) return 0u;
    free_head_idx = next_idx[h];
    return POOL_BASE + (h << 6);
}
static inline void do_free(uintptr_t p) {
    if (p < POOL_BASE || p >= POOL_END || (p & 63u)) return;
    uint32_t idx = (uint32_t)((p - POOL_BASE) >> 6);
    next_idx[idx] = free_head_idx;
    free_head_idx = idx;
}
#elif ALLOC_KIND == 2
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
    for (uint32_t i = 0; i < cnt; i++) {
        emp_buf[i] = val;
        asm volatile("" ::: "memory");
    }
    return rdcycle() - t0;
}

static __attribute__((noinline)) uint32_t emp_load_loop(volatile uint32_t n) {
    uint32_t cnt = n, acc = 0u, t0 = rdcycle();
    for (uint32_t i = 0; i < cnt; i++) {
        acc = (uint32_t)emp_buf[i];
        asm volatile("" ::: "memory");
    }
    uint32_t dt = rdcycle() - t0;
    sink = acc;
    return dt;
}

static __attribute__((noinline)) uint32_t emp_unroll3_store(uintptr_t val) {
    uint32_t t0 = rdcycle();
    emp_buf[245] = val; emp_buf[246] = val; emp_buf[247] = val;
    return rdcycle() - t0;
}

int main(void) {
    pool_init();

#if ROW_ID == 1
    volatile uint32_t B_vol = 200u;
    uint32_t cnt = B_vol;
    uint32_t w_batches = (WARMUP_N + 199u) / 200u;
    for (uint32_t w = 0; w < w_batches; w++) {
        for (uint32_t i = 0; i < cnt; i++) obj[i] = do_alloc();
        for (uint32_t i = 0; i < cnt; i++) do_free(obj[i]);
    }
    uint32_t batches = OPS_N / 200u;
    uint32_t emp_one = emp_store_loop(cnt, POOL_BASE);
    uint32_t tot_cyc = 0u, fail_cnt = 0u;
    MARK_START();
    for (uint32_t b = 0; b < batches; b++) {
        uint32_t t0 = rdcycle();
        for (uint32_t i = 0; i < cnt; i++) {
            obj[i] = do_alloc();
            asm volatile("" ::: "memory");
        }
        tot_cyc += (rdcycle() - t0);
        for (uint32_t i = 0; i < cnt; i++) {
            if (!obj[i]) fail_cnt++;
            do_free(obj[i]);
        }
    }
    MBOX[0] = tot_cyc; MBOX[1] = emp_one * batches; MBOX[2] = batches * 200u; MBOX[3] = emp_one; MBOX[4] = fail_cnt; MBOX[5] = 0u;
    MARK_END();

#elif ROW_ID == 2
    /* Both BASE and SEHTAG prefill identical 16 objects then free 16 (fixes K03 R2 prefill diff!) */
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
    uint32_t tot_cyc = 0u, fail_cnt = 0u;
    MARK_START();
    for (uint32_t b = 0; b < batches; b++) {
        uint32_t t0 = rdcycle();
        for (uint32_t i = 0; i < cnt; i++) {
            obj[i] = do_alloc();
            asm volatile("" ::: "memory");
        }
        tot_cyc += (rdcycle() - t0);
        for (uint32_t i = 0; i < cnt; i++) {
            if (!obj[i]) fail_cnt++;
            do_free(obj[i]);
        }
    }
    MBOX[0] = tot_cyc; MBOX[1] = emp_one * batches; MBOX[2] = batches * 8u; MBOX[3] = emp_one; MBOX[4] = fail_cnt; MBOX[5] = 0u;
    MARK_END();

#elif ROW_ID == 3
    for (uint32_t i = 0; i < 256u; i++) obj[i] = do_alloc();
    for (uint32_t i = 248u; i < 256u; i++) do_free(obj[i]);
    uint32_t w_batches = WARMUP_N / 3u;
    for (uint32_t w = 0; w < w_batches; w++) {
        do_free(obj[245]); do_free(obj[246]); do_free(obj[247]);
        obj[245] = do_alloc(); obj[246] = do_alloc(); obj[247] = do_alloc();
    }
    uint32_t batches = OPS_N / 3u;
    uint32_t emp_one = emp_unroll3_store(POOL_BASE);
    uint32_t tot_cyc = 0u, fail_cnt = 0u;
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
    }
    MBOX[0] = tot_cyc; MBOX[1] = emp_one * batches; MBOX[2] = batches * 3u; MBOX[3] = emp_one; MBOX[4] = fail_cnt; MBOX[5] = 0u;
    MARK_END();

#elif ROW_ID == 4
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
#endif

    if (MBOX[4] != 0u) { MARK_FAIL(); for (;;) {} }
    MARK_PASS();
    for (;;) {}
}
