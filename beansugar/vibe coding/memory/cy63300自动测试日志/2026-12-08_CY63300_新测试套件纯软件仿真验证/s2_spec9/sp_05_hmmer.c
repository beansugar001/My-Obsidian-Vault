#include "cy63300_runtime.h"

/* 456.hmmer: Profile-HMM Viterbi + Forward DP in overflow-safe scaled log-odds (word-only int32_t).
 * Eliminates original hmmer.c 32-bit signed overflow (Forward=-1809069719).
 */
#define HMM_M 16u
#define HMM_L 32u
#define HMM_ALPHA 8u
#define HMM_NEG_INF (-10000000)

static int32_t g_emit[HMM_M][HMM_ALPHA];
static int32_t g_seq[HMM_L];
static int32_t g_vit_prev[HMM_M + 1u];
static int32_t g_vit_curr[HMM_M + 1u];
static int32_t g_fwd_prev[HMM_M + 1u];
static int32_t g_fwd_curr[HMM_M + 1u];

static inline int32_t logsumexp_approx(int32_t a, int32_t b)
{
    if (a <= HMM_NEG_INF / 2) return b;
    if (b <= HMM_NEG_INF / 2) return a;
    int32_t hi = (a > b) ? a : b;
    int32_t diff = (a > b) ? (a - b) : (b - a);
    /* Q8 log2(1 + 2^(-diff/256)) piecewise linear approximation */
    int32_t bonus = (diff < 256) ? (177 - (diff >> 1)) : ((diff < 512) ? (113 - (diff >> 2)) : 0);
    if (bonus < 0) bonus = 0;
    return hi + bonus;
}

int main(void)
{
    uint32_t m, a, i;
    for (m = 0; m < HMM_M; ++m) {
        for (a = 0; a < HMM_ALPHA; ++a) {
            g_emit[m][a] = ((m & 7u) == a) ? 180 : -40;
        }
    }
    for (i = 0; i < HMM_L; ++i) {
        g_seq[i] = (int32_t)(i & 7u);
    }

    int32_t vit_best = HMM_NEG_INF;
    int32_t fwd_best = HMM_NEG_INF;

    uint64_t c0 = cy_read_cycle64();
    for (m = 0; m <= HMM_M; ++m) {
        g_vit_prev[m] = (m == 0u) ? 0 : HMM_NEG_INF;
        g_fwd_prev[m] = (m == 0u) ? 0 : HMM_NEG_INF;
    }

    for (i = 0; i < HMM_L; ++i) {
        int32_t sym = g_seq[i];
        g_vit_curr[0] = 0;
        g_fwd_curr[0] = 0;
        for (m = 1u; m <= HMM_M; ++m) {
            int32_t e = g_emit[m - 1u][sym];
            /* Match from m-1 (-10) or self-insert from m (-60) */
            int32_t vm = g_vit_prev[m - 1u] - 10;
            int32_t vi = g_vit_prev[m] - 60;
            g_vit_curr[m] = ((vm > vi) ? vm : vi) + e;

            int32_t fm = g_fwd_prev[m - 1u] - 10;
            int32_t fi = g_fwd_prev[m] - 60;
            g_fwd_curr[m] = logsumexp_approx(fm, fi) + e;
        }
        for (m = 0; m <= HMM_M; ++m) {
            g_vit_prev[m] = g_vit_curr[m];
            g_fwd_prev[m] = g_fwd_curr[m];
        }
        if (g_vit_curr[HMM_M] > vit_best) vit_best = g_vit_curr[HMM_M];
        if (g_fwd_curr[HMM_M] > fwd_best) fwd_best = g_fwd_curr[HMM_M];
    }
    uint64_t c1 = cy_read_cycle64();

    /* Fundamental HMM self-check: no signed overflow, positive match score, Forward >= Viterbi */
    uint32_t pass = (vit_best > 0 && fwd_best >= vit_best && fwd_best < 1000000) ? 1u : 0u;
    cy_report_result(105u, pass, (uint32_t)fwd_best, c1 - c0, HMM_M * HMM_L, (uint32_t)vit_best);
    return pass ? 0 : 1;
}
