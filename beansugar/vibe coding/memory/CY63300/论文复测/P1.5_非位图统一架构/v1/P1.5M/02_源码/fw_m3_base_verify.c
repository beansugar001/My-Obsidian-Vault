#include "p15j_common.h"

/* M3 BASE_DIRECT Correctness & Functional Self-Test:
 * Verifies:
 *  1. 256 unique 64B-aligned blocks in [0x20000000, 0x20004000)
 *  2. 257th alloc returns NULL (0)
 *  3. Full 64-byte payload write/read integrity while live (no metadata corruption)
 *  4. Invalid pointers (NULL, out-of-range, unaligned) safely rejected by sw_free_direct
 *  5. LIFO order preserved on free -> alloc
 *  6. Full 256-block capacity recovery after freeing all 256 blocks
 */
#define POOL_N     256u
#define POOL_BASE  0x20000000u
#define POOL_END   (POOL_BASE + (POOL_N << 6))

static uintptr_t free_head_ptr;
static uintptr_t objs[POOL_N];
static uint8_t   seen[POOL_N];

static void pool_init(void) {
    for (uint32_t i = 0; i < POOL_N - 1u; i++) {
        uintptr_t cur = POOL_BASE + (i << 6);
        uintptr_t nxt = POOL_BASE + ((i + 1u) << 6);
        *(volatile uintptr_t *)cur = nxt;
    }
    *(volatile uintptr_t *)(POOL_BASE + ((POOL_N - 1u) << 6)) = 0u;
    free_head_ptr = POOL_BASE;
}

static inline uintptr_t sw_alloc_direct(void) {
    uintptr_t p = free_head_ptr;
    if (!p) return 0u;
    free_head_ptr = *(volatile uintptr_t *)p;
    return p;
}

static inline void sw_free_direct(uintptr_t p) {
    if (p < POOL_BASE || p >= POOL_END || (p & 63u)) return;
    *(volatile uintptr_t *)p = free_head_ptr;
    free_head_ptr = p;
}

int main(void) {
    pool_init();
    uint32_t err = 0u;

    /* 1. Alloc all 256, check alignment, range, uniqueness, write full 64B payload */
    for (uint32_t i = 0; i < POOL_N; i++) seen[i] = 0;
    for (uint32_t i = 0; i < POOL_N; i++) {
        uintptr_t p = sw_alloc_direct();
        if (p < POOL_BASE || p >= POOL_END || (p & 63u)) { err |= 1u; break; }
        uint32_t idx = (uint32_t)((p - POOL_BASE) >> 6);
        if (seen[idx]) { err |= 2u; break; }
        seen[idx] = 1;
        objs[i] = p;
        volatile uint32_t *w = (volatile uint32_t *)p;
        for (uint32_t j = 0; j < 16u; j++) w[j] = 0xA5000000u | (i << 8) | j;
    }

    /* 2. Empty pool returns 0 */
    if (sw_alloc_direct() != 0u) err |= 4u;

    /* 3. Verify full 64B payload intact across all 256 live objects */
    for (uint32_t i = 0; i < POOL_N; i++) {
        volatile uint32_t *w = (volatile uint32_t *)objs[i];
        for (uint32_t j = 0; j < 16u; j++) {
            if (w[j] != (0xA5000000u | (i << 8) | j)) { err |= 8u; break; }
        }
    }

    /* 4. Invalid frees rejected without corrupting empty pool */
    sw_free_direct(0u);
    sw_free_direct(POOL_BASE - 64u);
    sw_free_direct(POOL_END);
    sw_free_direct(POOL_BASE + 4u);
    if (sw_alloc_direct() != 0u) err |= 16u;

    /* 5. LIFO order check on 3 frees */
    uintptr_t a = objs[10], b = objs[20], c = objs[30];
    sw_free_direct(a);
    sw_free_direct(b);
    sw_free_direct(c);
    if (sw_alloc_direct() != c) err |= 32u;
    if (sw_alloc_direct() != b) err |= 64u;
    if (sw_alloc_direct() != a) err |= 128u;
    if (sw_alloc_direct() != 0u) err |= 256u;

    /* 6. Free all 256 and recover full 256 capacity */
    for (uint32_t i = 0; i < POOL_N; i++) sw_free_direct(objs[i]);
    uint32_t recovered = 0u;
    for (uint32_t i = 0; i < POOL_N; i++) {
        uintptr_t p = sw_alloc_direct();
        if (p != 0u) recovered++;
    }
    if (recovered != POOL_N || sw_alloc_direct() != 0u) err |= 512u;

    MBOX[0] = err;
    MBOX[1] = recovered;
    MBOX[2] = POOL_N;
    MBOX[3] = 0x50415353u;
    if (err != 0u) { MARK_FAIL(); for (;;) {} }
    MARK_PASS();
    for (;;) {}
}
