#include "cy63300_runtime.h"

/* 401.bzip2: BWT + MTF + inverse MTF + inverse BWT (LF-mapping), word-only uint32_t */
#define BZ_N 64u
#define BZ_ALPHA 32u

static uint32_t g_src[BZ_N];
static uint32_t g_perm[BZ_N];
static uint32_t g_bwt[BZ_N];
static uint32_t g_mtf[BZ_N];
static uint32_t g_inv_bwt[BZ_N];
static uint32_t g_rec[BZ_N];
static uint32_t g_count[BZ_ALPHA];
static uint32_t g_occ[BZ_N];
static uint32_t g_list[BZ_ALPHA];

static int32_t bwt_cmp(uint32_t a, uint32_t b)
{
    uint32_t k;
    for (k = 0; k < BZ_N; ++k) {
        uint32_t va = g_src[(a + k) & (BZ_N - 1u)];
        uint32_t vb = g_src[(b + k) & (BZ_N - 1u)];
        if (va != vb) return (va < vb) ? -1 : 1;
    }
    return 0;
}

static uint32_t bwt_forward(void)
{
    uint32_t i, j;
    for (i = 0; i < BZ_N; ++i) g_perm[i] = i;
    /* Insertion sort of cyclic rotations (deterministic, zero recursion) */
    for (i = 1u; i < BZ_N; ++i) {
        uint32_t key = g_perm[i];
        j = i;
        while (j > 0u && bwt_cmp(g_perm[j - 1u], key) > 0) {
            g_perm[j] = g_perm[j - 1u];
            j--;
        }
        g_perm[j] = key;
    }
    uint32_t primary = 0u;
    for (i = 0; i < BZ_N; ++i) {
        if (g_perm[i] == 0u) primary = i;
        g_bwt[i] = g_src[(g_perm[i] + BZ_N - 1u) & (BZ_N - 1u)];
    }
    return primary;
}

static void mtf_encode(void)
{
    uint32_t i, j;
    for (i = 0; i < BZ_ALPHA; ++i) g_list[i] = i;
    for (i = 0; i < BZ_N; ++i) {
        uint32_t sym = g_bwt[i];
        uint32_t pos = 0u;
        while (g_list[pos] != sym) pos++;
        g_mtf[i] = pos;
        for (j = pos; j > 0u; --j) g_list[j] = g_list[j - 1u];
        g_list[0] = sym;
    }
}

static void mtf_decode(void)
{
    uint32_t i, j;
    for (i = 0; i < BZ_ALPHA; ++i) g_list[i] = i;
    for (i = 0; i < BZ_N; ++i) {
        uint32_t pos = g_mtf[i];
        uint32_t sym = g_list[pos];
        g_inv_bwt[i] = sym;
        for (j = pos; j > 0u; --j) g_list[j] = g_list[j - 1u];
        g_list[0] = sym;
    }
}

static void bwt_inverse(uint32_t primary)
{
    uint32_t i, sum = 0u;
    for (i = 0; i < BZ_ALPHA; ++i) g_count[i] = 0u;
    for (i = 0; i < BZ_N; ++i) {
        uint32_t s = g_inv_bwt[i];
        g_occ[i] = g_count[s];
        g_count[s]++;
    }
    for (i = 0; i < BZ_ALPHA; ++i) {
        uint32_t c = g_count[i];
        g_count[i] = sum;
        sum += c;
    }
    uint32_t idx = primary;
    for (i = BZ_N; i > 0u; --i) {
        uint32_t s = g_inv_bwt[idx];
        g_rec[i - 1u] = s;
        idx = g_count[s] + g_occ[idx];
    }
}

int main(void)
{
    uint32_t i;
    for (i = 0; i < BZ_N; ++i) {
        g_src[i] = ((i * 7u + (i >> 2) * 3u) ^ (i & 3u)) & (BZ_ALPHA - 1u);
    }

    uint64_t c0 = cy_read_cycle64();
    uint32_t primary = bwt_forward();
    mtf_encode();
    mtf_decode();
    bwt_inverse(primary);
    uint64_t c1 = cy_read_cycle64();

    /* Exact lossless roundtrip check */
    uint32_t pass = 1u, chk = primary;
    for (i = 0; i < BZ_N; ++i) {
        if (g_rec[i] != g_src[i]) pass = 0u;
        chk = (chk * 31u) ^ g_mtf[i];
    }

    cy_report_result(101u, pass, chk, c1 - c0, BZ_N, primary);
    return pass ? 0 : 1;
}
