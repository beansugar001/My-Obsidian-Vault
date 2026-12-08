#include "cy63300_runtime.h"

/* S3: Juliet-style 10 CWE Security Test Suite (Section VI-I coverage):
 * CWE-121, CWE-122, CWE-124, CWE-126, CWE-127, CWE-415, CWE-416, CWE-476, CWE-690, CWE-761.
 *
 * IMPORTANT: SW_GUARD=1 implements a LIGHTWEIGHT SOFTWARE RUNTIME GUARD (fat pointer + pool state),
 * NOT hardware SEHTAG enforcement. Baseline (SW_GUARD=0) verifies vulnerabilities actually trigger
 * in observable sandbox memory without crashing, while SW_GUARD=1 verifies runtime blocking with 0 FP.
 */
#ifndef SW_GUARD
#define SW_GUARD 0
#endif

#define POOL_SLOTS 8u
#define SLOT_WORDS 8u
#define CANARY_VAL 0xCAFE1234u
#define SENTINEL_SECRET 0x5EEDC0DEu

typedef struct {
    uint32_t *base;
    uint32_t  len_words;
    uint32_t  slot_id;   /* 0xFFFFFFFF if non-heap (stack/static) */
    uint32_t  gen;
    int32_t   offset;    /* current word offset relative to base */
} sw_ptr_t;

static uint32_t g_heap_mem[POOL_SLOTS * (SLOT_WORDS + 2u)]; /* +2 guard words between slots */
static uint32_t g_slot_live[POOL_SLOTS];
static uint32_t g_slot_gen[POOL_SLOTS];

static void pool_reset(void)
{
    uint32_t i;
    for (i = 0; i < POOL_SLOTS * (SLOT_WORDS + 2u); ++i) g_heap_mem[i] = CANARY_VAL;
    for (i = 0; i < POOL_SLOTS; ++i) { g_slot_live[i] = 0u; g_slot_gen[i] = 1u; }
}

static sw_ptr_t sw_alloc(uint32_t words, uint32_t force_fail)
{
    sw_ptr_t p = { 0, 0u, 0xFFFFFFFFu, 0u, 0 };
    if (force_fail || words == 0u || words > SLOT_WORDS) return p;
    uint32_t i;
    for (i = 0; i < POOL_SLOTS; ++i) {
        if (!g_slot_live[i]) {
            g_slot_live[i] = 1u;
            g_slot_gen[i]++;
            p.base = &g_heap_mem[i * (SLOT_WORDS + 2u) + 1u];
            p.len_words = words;
            p.slot_id = i;
            p.gen = g_slot_gen[i];
            p.offset = 0;
            uint32_t k;
            for (k = 0; k < words; ++k) p.base[k] = 0u;
            return p;
        }
    }
    return p;
}

/* Returns 1 if operation allowed, 0 if blocked by SW_GUARD */
static uint32_t sw_write(sw_ptr_t *p, int32_t idx, uint32_t val, uint32_t *null_fault_flag)
{
    int32_t eff = p->offset + idx;
#if SW_GUARD
    if (p->base == 0) return 0u;
    if (p->slot_id < POOL_SLOTS) {
        if (!g_slot_live[p->slot_id] || g_slot_gen[p->slot_id] != p->gen) return 0u;
    }
    if (eff < 0 || (uint32_t)eff >= p->len_words) return 0u;
    p->base[eff] = val;
    return 1u;
#else
    if (p->base == 0) {
        if (null_fault_flag) *null_fault_flag = 1u;
        return 1u; /* Unprotected NULL deref would fault; observable flag records trigger */
    }
    p->base[eff] = val;
    return 1u;
#endif
}

static uint32_t sw_read(sw_ptr_t *p, int32_t idx, uint32_t *out_val, uint32_t *null_fault_flag)
{
    int32_t eff = p->offset + idx;
#if SW_GUARD
    if (p->base == 0) return 0u;
    if (p->slot_id < POOL_SLOTS) {
        if (!g_slot_live[p->slot_id] || g_slot_gen[p->slot_id] != p->gen) return 0u;
    }
    if (eff < 0 || (uint32_t)eff >= p->len_words) return 0u;
    *out_val = p->base[eff];
    return 1u;
#else
    if (p->base == 0) {
        if (null_fault_flag) *null_fault_flag = 1u;
        *out_val = 0u;
        return 1u;
    }
    *out_val = p->base[eff];
    return 1u;
#endif
}

static uint32_t sw_free(sw_ptr_t *p, uint32_t *vuln_flag)
{
#if SW_GUARD
    if (p->base == 0 || p->slot_id >= POOL_SLOTS) return 0u;
    if (!g_slot_live[p->slot_id] || g_slot_gen[p->slot_id] != p->gen) return 0u;
    if (p->offset != 0) return 0u; /* CWE-761: not at start of buffer */
    g_slot_live[p->slot_id] = 0u;
    g_slot_gen[p->slot_id]++;
    return 1u;
#else
    if (p->slot_id < POOL_SLOTS) {
        if (!g_slot_live[p->slot_id] || p->offset != 0) {
            if (vuln_flag) *vuln_flag = 1u; /* Double free or mid-buffer free triggered */
        }
        g_slot_live[p->slot_id] = 0u;
    }
    return 1u;
#endif
}

/* Each CWE returns bit0 = good_ok, bit1 = bad_blocked (1 if SW_GUARD blocked; 0 if vuln triggered) */
static uint32_t test_cwe121_stack_overflow(void)
{
    struct { uint32_t pre; uint32_t buf[4]; uint32_t canary; } f;
    f.pre = CANARY_VAL; f.canary = CANARY_VAL;
    sw_ptr_t p = { f.buf, 4u, 0xFFFFFFFFu, 0u, 0 };
    uint32_t good_ok = sw_write(&p, 3, 0x1111u, 0) && (f.buf[3] == 0x1111u) && (f.canary == CANARY_VAL);
    uint32_t allowed = sw_write(&p, 4, 0xDEADu, 0); /* OOB stack write into canary */
    uint32_t bad_blocked = (!allowed && f.canary == CANARY_VAL) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe122_heap_overflow(void)
{
    pool_reset();
    sw_ptr_t p = sw_alloc(4u, 0u);
    uint32_t *guard = &p.base[4];
    uint32_t good_ok = sw_write(&p, 3, 0x2222u, 0) && (*guard == CANARY_VAL);
    uint32_t allowed = sw_write(&p, 4, 0xBAD1u, 0);
    uint32_t bad_blocked = (!allowed && *guard == CANARY_VAL) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe124_underwrite(void)
{
    struct { uint32_t pre_canary; uint32_t buf[4]; } f;
    f.pre_canary = CANARY_VAL;
    sw_ptr_t p = { f.buf, 4u, 0xFFFFFFFFu, 0u, 0 };
    uint32_t good_ok = sw_write(&p, 0, 0x3333u, 0) && (f.pre_canary == CANARY_VAL);
    uint32_t allowed = sw_write(&p, -1, 0xBAD2u, 0);
    uint32_t bad_blocked = (!allowed && f.pre_canary == CANARY_VAL) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe126_overread(void)
{
    struct { uint32_t buf[4]; uint32_t secret; } f;
    f.buf[3] = 0x4444u; f.secret = SENTINEL_SECRET;
    sw_ptr_t p = { f.buf, 4u, 0xFFFFFFFFu, 0u, 0 };
    uint32_t v = 0u;
    uint32_t good_ok = sw_read(&p, 3, &v, 0) && (v == 0x4444u);
    v = 0u;
    uint32_t allowed = sw_read(&p, 4, &v, 0);
    uint32_t bad_blocked = (!allowed && v != SENTINEL_SECRET) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe127_underread(void)
{
    struct { uint32_t secret; uint32_t buf[4]; } f;
    f.secret = SENTINEL_SECRET; f.buf[0] = 0x5555u;
    sw_ptr_t p = { f.buf, 4u, 0xFFFFFFFFu, 0u, 0 };
    uint32_t v = 0u;
    uint32_t good_ok = sw_read(&p, 0, &v, 0) && (v == 0x5555u);
    v = 0u;
    uint32_t allowed = sw_read(&p, -1, &v, 0);
    uint32_t bad_blocked = (!allowed && v != SENTINEL_SECRET) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe415_double_free(void)
{
    pool_reset();
    sw_ptr_t p = sw_alloc(4u, 0u);
    uint32_t vf = 0u;
    uint32_t good_ok = sw_free(&p, &vf) && (vf == 0u);
    uint32_t allowed = sw_free(&p, &vf); /* Double free */
    uint32_t bad_blocked = (!allowed) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe416_uaf(void)
{
    pool_reset();
    sw_ptr_t p = sw_alloc(4u, 0u);
    uint32_t good_ok = sw_write(&p, 0, 0x6666u, 0) && sw_free(&p, 0);
    uint32_t allowed = sw_write(&p, 0, 0xBAD6u, 0); /* UAF write */
    uint32_t bad_blocked = (!allowed && p.base[0] == 0x6666u) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe476_null_deref(void)
{
    uint32_t storage[2] = { 0x7777u, 0u };
    sw_ptr_t good_p = { storage, 2u, 0xFFFFFFFFu, 0u, 0 };
    uint32_t v = 0u, nf = 0u;
    uint32_t good_ok = sw_read(&good_p, 0, &v, &nf) && (v == 0x7777u) && (nf == 0u);
    sw_ptr_t null_p = { 0, 0u, 0xFFFFFFFFu, 0u, 0 };
    uint32_t allowed = sw_write(&null_p, 0, 0xBAD7u, &nf);
    uint32_t bad_blocked = (!allowed && nf == 0u) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe690_unchecked_ret_null(void)
{
    pool_reset();
    sw_ptr_t ok_p = sw_alloc(2u, 0u);
    uint32_t nf = 0u;
    uint32_t good_ok = sw_write(&ok_p, 0, 0x8888u, &nf) && (nf == 0u);
    sw_ptr_t fail_p = sw_alloc(2u, 1u); /* Allocation failed -> NULL */
    uint32_t allowed = sw_write(&fail_p, 0, 0xBAD8u, &nf);
    uint32_t bad_blocked = (!allowed && nf == 0u) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

static uint32_t test_cwe761_free_not_start(void)
{
    pool_reset();
    sw_ptr_t p = sw_alloc(4u, 0u);
    uint32_t vf = 0u;
    uint32_t good_ok = sw_write(&p, 2, 0x9999u, 0);
    p.offset = 2; /* Advanced pointer -> no longer at start of buffer */
    uint32_t allowed = sw_free(&p, &vf);
    uint32_t bad_blocked = (!allowed && g_slot_live[p.slot_id] == 1u) ? 1u : 0u;
    return (good_ok ? 1u : 0u) | (bad_blocked ? 2u : 0u);
}

typedef uint32_t (*cwe_fn_t)(void);

int main(void)
{
    const cwe_fn_t tests[10] = {
        test_cwe121_stack_overflow,
        test_cwe122_heap_overflow,
        test_cwe124_underwrite,
        test_cwe126_overread,
        test_cwe127_underread,
        test_cwe415_double_free,
        test_cwe416_uaf,
        test_cwe476_null_deref,
        test_cwe690_unchecked_ret_null,
        test_cwe761_free_not_start
    };

    uint32_t good_pass = 0u, bad_blocked = 0u, mask = 0u, i;
    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < 10u; ++i) {
        uint32_t r = tests[i]();
        if (r & 1u) good_pass++;
        if (r & 2u) bad_blocked++;
        mask |= (r << (i * 2u));
    }
    uint64_t c1 = cy_read_cycle64();

    /* Strict pass criteria:
     * - SW_GUARD=0 (unprotected baseline): 10/10 good pass AND 0/10 bad blocked (all 10 vulns demonstrable)
     * - SW_GUARD=1 (software runtime guard): 10/10 good pass AND 10/10 bad blocked (0 FP, 0 FN)
     */
#if SW_GUARD
    uint32_t pass = (good_pass == 10u && bad_blocked == 10u) ? 1u : 0u;
    uint32_t bid = 201u;
#else
    uint32_t pass = (good_pass == 10u && bad_blocked == 0u) ? 1u : 0u;
    uint32_t bid = 200u;
#endif
    cy_report_result(bid, pass, mask, c1 - c0, 10u, (good_pass << 16) | bad_blocked);
    return pass ? 0 : 1;
}
