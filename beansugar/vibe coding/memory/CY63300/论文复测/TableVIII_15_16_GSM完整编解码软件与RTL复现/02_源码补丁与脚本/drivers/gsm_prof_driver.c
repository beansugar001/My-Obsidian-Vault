
#include "cy63300_runtime_v2.h"
#include "private.h"
#include "gsm.h"
#include "gsm_prof_stages.h"
#if GSM_MODE == 0
#define GSM_INCLUDE_PCM_IN
#else
#define GSM_INCLUDE_GSM_IN
#endif
#include "gsm_vectors_50f.h"

volatile uint32_t g_prof_enc[8];
volatile uint32_t g_prof_dec[8];
static struct gsm_state g_st;
static int16_t g_pcm[160];
static uint8_t g_gsm[33];

static uint32_t fnv1a_bytes(const uint8_t *p, uint32_t n) {
    uint32_t h = 2166136261u, i;
    for (i = 0; i < n; ++i) { h ^= p[i]; h *= 16777619u; }
    return h;
}

int main(void) {
    uint32_t i, f, fail = 0u, agg = 2166136261u;
    uint64_t tot = 0ULL;
    for (i = 0; i < 8; ++i) { g_prof_enc[i] = 0u; g_prof_dec[i] = 0u; }
    gsm_state_init(&g_st);
    for (f = 0; f < GSM_FRAMES; ++f) {
#if GSM_MODE == 0
        gsm_bm_memcpy(g_pcm, GSM_VOICE_PCM_50F[f], sizeof(g_pcm));
        uint64_t c0 = cy_read_cycle64();
        gsm_encode(&g_st, g_pcm, g_gsm);
        uint64_t c1 = cy_read_cycle64();
        tot += (c1 - c0);
        uint32_t chk = fnv1a_bytes(g_gsm, 33u);
        if (chk != GSM_EXP_ENC_FNV[f]) fail++;
#else
        gsm_bm_memcpy(g_gsm, GSM_REF_STREAM_50F[f], 33u);
        uint64_t c0 = cy_read_cycle64();
        int rc = gsm_decode(&g_st, g_gsm, g_pcm);
        uint64_t c1 = cy_read_cycle64();
        tot += (c1 - c0);
        uint32_t chk = fnv1a_bytes((const uint8_t *)g_pcm, 320u);
        if (rc != 0 || chk != GSM_EXP_DEC_FNV[f]) fail++;
#endif
        agg ^= chk; agg *= 16777619u;
    }
    cy_report_result(GSM_MODE ? 16u : 15u, fail == 0u, agg, tot, GSM_FRAMES, 0u);
    return fail ? 1 : 0;
}
