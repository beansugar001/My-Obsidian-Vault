
#include "cy63300_runtime_v2.h"
#include "gsm_common.h"
#define GSM_INCLUDE_PCM_IN
#include "gsm_vectors_50f.h"

static int32_t g_in[GSM_FRAME];
static int32_t g_res[GSM_FRAME];
static int32_t g_rec[GSM_FRAME];
static int32_t g_rc[GSM_ORDER];

int main(void) {
    uint32_t i;
    for (i = 0; i < GSM_FRAME; ++i) g_in[i] = (int32_t)GSM_VOICE_PCM_50F[0][i];
#if HIST_MODE == 0
    cy_perf_win_start();
    uint64_t c0 = cy_read_cycle64();
    gsm_autocorr_lpc(g_in, g_rc);
    gsm_analysis_filter(g_in, g_rc, g_res);
    uint64_t c1 = cy_read_cycle64();
    cy_perf_win_stop();
    uint32_t chk = cy_fnv1a_words((const uint32_t *)g_res, GSM_FRAME);
#else
    gsm_autocorr_lpc(g_in, g_rc);
    gsm_analysis_filter(g_in, g_rc, g_res);
    cy_perf_win_start();
    uint64_t c0 = cy_read_cycle64();
    gsm_synthesis_filter(g_res, g_rc, g_rec);
    uint64_t c1 = cy_read_cycle64();
    cy_perf_win_stop();
    uint32_t chk = cy_fnv1a_words((const uint32_t *)g_rec, GSM_FRAME);
#endif
    cy_report_result(HIST_MODE ? 16u : 15u, 1u, chk, c1 - c0, 1u, 0u);
    return 0;
}
