#include "cy63300_runtime.h"
#include "gsm_common.h"

static int32_t g_speech[GSM_FRAME];
static int32_t g_rc[GSM_ORDER];
static int32_t g_resid[GSM_FRAME];
static int32_t g_synth[GSM_FRAME];

int main(void)
{
    uint32_t i;
    int32_t y1 = 0, y2 = 0;
    for (i = 0; i < GSM_FRAME; ++i) {
        int32_t exc = ((i % 20u) == 0u) ? 4000 : ((i % 20u == 1u) ? -2000 : 0);
        int32_t y = exc + ((y1 * 12) >> 4) - ((y2 * 6) >> 4);
        y2 = y1; y1 = y;
        g_speech[i] = y;
    }

    gsm_autocorr_lpc(g_speech, g_rc);
    gsm_analysis_filter(g_speech, g_rc, g_resid);

    /* Timed pure synthesis filter */
    uint64_t c0 = cy_read_cycle64();
    gsm_synthesis_filter(g_resid, g_rc, g_synth);
    uint64_t c1 = cy_read_cycle64();

    /* Strict self-check: synthesis lattice must reconstruct g_speech within small Q15 rounding error */
    int32_t max_err = 0;
    uint32_t chk = 0u;
    for (i = 0; i < GSM_FRAME; ++i) {
        int32_t e = g_synth[i] - g_speech[i];
        if (e < 0) e = -e;
        if (e > max_err) max_err = e;
        chk ^= ((uint32_t)g_synth[i] + i);
    }
    uint32_t pass = (max_err <= 20) ? 1u : 0u;

    cy_report_result(16u, pass, chk, c1 - c0, GSM_FRAME, (uint32_t)max_err);
    return pass ? 0 : 1;
}
