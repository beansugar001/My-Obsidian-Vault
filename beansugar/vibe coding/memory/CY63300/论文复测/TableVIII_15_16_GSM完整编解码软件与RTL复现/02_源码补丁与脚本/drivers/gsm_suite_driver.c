
#include "cy63300_runtime_v2.h"
#include "private.h"
#include "gsm.h"
#include "gsm_input_suites.h"

static struct gsm_state g_st;
static int16_t g_pcm[160];
static uint8_t g_gsm[33];

static uint32_t fnv1a_bytes(const uint8_t *p, uint32_t n) {
    uint32_t h = 2166136261u, i;
    for (i = 0; i < n; ++i) { h ^= p[i]; h *= 16777619u; }
    return h;
}

int main(void) {
    uint32_t f, fail = 0u, agg = 2166136261u;
    uint64_t tot = 0ULL;
    gsm_state_init(&g_st);
    for (f = 0; f < 5u; ++f) {
#if GSM_MODE == 0
        gsm_bm_memcpy(g_pcm, SUITE_PCM[f], sizeof(g_pcm));
        if (f == 0u) cy_perf_win_start();
        uint64_t c0 = cy_read_cycle64();
        gsm_encode(&g_st, g_pcm, g_gsm);
        uint64_t c1 = cy_read_cycle64();
        if (f == 0u) cy_perf_win_stop();
        tot += (c1 - c0);
        uint32_t chk = fnv1a_bytes(g_gsm, 33u);
        if (chk != SUITE_ENC_FNV[f]) fail++;
#else
        gsm_bm_memcpy(g_gsm, SUITE_GSM[f], 33u);
        if (f == 0u) cy_perf_win_start();
        uint64_t c0 = cy_read_cycle64();
        int rc = gsm_decode(&g_st, g_gsm, g_pcm);
        uint64_t c1 = cy_read_cycle64();
        if (f == 0u) cy_perf_win_stop();
        tot += (c1 - c0);
        uint32_t chk = fnv1a_bytes((const uint8_t *)g_pcm, 320u);
        if (rc != 0 || chk != SUITE_DEC_FNV[f]) fail++;
#endif
        agg ^= chk; agg *= 16777619u;
    }
    cy_report_result(GSM_MODE ? 16u : 15u, fail == 0u, agg, tot, 5u, 0u);
    return fail ? 1 : 0;
}
