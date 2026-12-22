#include "p15j_common.h"

/* M2 Unified Multi-Trajectory Template (BASE_IDX, BASE_DIRECT, SEHTAG + Isomorphic & Plain Empty Windows)
 * Compile-time flags:
 *   -DALLOC_KIND=0  (SEHTAG hardware halloc/hfree)
 *   -DALLOC_KIND=1  (BASE_IDX: K03 next_idx[] + shift)
 *   -DALLOC_KIND=2  (BASE_DIRECT: M3 intrusive direct-pointer free list)
 *   -DTRAJ_MODE=1   (S1 low: slots 0..2)
 *   -DTRAJ_MODE=2   (S2 high: slots 245..247, K03 anchor)
 *   -DTRAJ_MODE=3   (S3 mixed hot/cold, seed=TRAJ_SEED)
 *   -DTRAJ_SEED=17  (17 for S3, or 20261222 for holdout)
 *   -DWARMUP_N=1000
 *   -DOPS_N=2046
 */
#ifndef ALLOC_KIND
#define ALLOC_KIND 0
#endif
#ifndef TRAJ_MODE
#define TRAJ_MODE 2
#endif
#ifndef TRAJ_SEED
#define TRAJ_SEED 17u
#endif
#ifndef WARMUP_N
#define WARMUP_N 1000u
#endif
#ifndef OPS_N
#define OPS_N 2046u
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

static __attribute__((noinline)) uint32_t emp_iso_unroll3(uint32_t k, uintptr_t val) {
    uint32_t t0 = rdcycle();
    emp_buf[k] = val;
    emp_buf[k + 1u] = val;
    emp_buf[k + 2u] = val;
    return rdcycle() - t0;
}

static __attribute__((noinline)) uint32_t emp_plain_3(void) {
    uint32_t t0 = rdcycle();
    asm volatile("" ::: "memory");
    asm volatile("" ::: "memory");
    asm volatile("" ::: "memory");
    return rdcycle() - t0;
}

static inline uint32_t next_k(uint32_t step, uint32_t *seed_io) {
#if TRAJ_MODE == 1
    (void)step; (void)seed_io;
    return 0u;
#elif TRAJ_MODE == 2
    (void)step; (void)seed_io;
    return 245u;
#else
    uint32_t s = ((*seed_io) * 109u + 89u) & 65535u;
    *seed_io = s;
    return (step & 3u) ? (s % 21u) : (s % 245u);
#endif
}

int main(void) {
    pool_init();

    /* Prefill 256 live, then free 248..255 -> 248 live (+ 8 Q in SEHTAG) */
    for (uint32_t i = 0; i < 256u; i++) obj[i] = do_alloc();
    for (uint32_t i = 248u; i < 256u; i++) do_free(obj[i]);

    uint32_t seed = (uint32_t)(TRAJ_SEED & 65535u);
    uint32_t w_batches = WARMUP_N / 3u;
    for (uint32_t w = 0; w < w_batches; w++) {
        uint32_t k = next_k(w, &seed);
        do_free(obj[k]); do_free(obj[k + 1u]); do_free(obj[k + 2u]);
        obj[k] = do_alloc(); obj[k + 1u] = do_alloc(); obj[k + 2u] = do_alloc();
    }

    uint32_t batches = OPS_N / 3u;
    uint32_t emp_iso_one = emp_iso_unroll3(245u, POOL_BASE);
    uint32_t emp_pln_one = emp_plain_3();
    uint32_t tot_cyc = 0u, traj_hash = 2166136261u, fail_cnt = 0u;

    MARK_START();
    for (uint32_t r = 0; r < batches; r++) {
        uint32_t k = next_k(r, &seed);
        traj_hash = (traj_hash ^ k) * 16777619u;
        do_free(obj[k]);
        do_free(obj[k + 1u]);
        do_free(obj[k + 2u]);

        uint32_t t0 = rdcycle();
        uintptr_t p0 = do_alloc();
        uintptr_t p1 = do_alloc();
        uintptr_t p2 = do_alloc();
        obj[k]      = p0;
        obj[k + 1u] = p1;
        obj[k + 2u] = p2;
        tot_cyc += (rdcycle() - t0);

        if (!p0 || !p1 || !p2) fail_cnt++;
    }
    sink = traj_hash;
    MBOX[0] = tot_cyc;
    MBOX[1] = emp_iso_one * batches;
    MBOX[2] = batches * 3u;
    MBOX[3] = emp_pln_one * batches;
    MBOX[4] = traj_hash;
    MBOX[5] = fail_cnt;
    MARK_END();

    if (fail_cnt != 0u) { MARK_FAIL(); for (;;) {} }
    MARK_PASS();
    for (;;) {}
}
