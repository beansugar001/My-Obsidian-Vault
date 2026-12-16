#include "cy63300_runtime.h"
#include "gsm_common.h"

static int32_t g_speech[GSM_FRAME];
static int32_t g_rc[GSM_ORDER];
static int32_t g_resid[GSM_FRAME];

int main(void)
{
    uint32_t i;
    /* Correlated speech-like AR(2) waveform (resonant vowel formant, high predictability) */
    int32_t y1 = 0, y2 = 0;
    for (i = 0; i < GSM_FRAME; ++i) {
        int32_t exc = ((i % 40u) == 0u) ? 2000 : 0;
        int32_t y = exc + ((y1 * 24) >> 4) - ((y2 * 13) >> 4);
        y2 = y1; y1 = y;
        g_speech[i] = y;
    }

    uint64_t c0 = cy_read_cycle64();
    gsm_autocorr_lpc(g_speech, g_rc);
    gsm_analysis_filter(g_speech, g_rc, g_resid);
    uint64_t c1 = cy_read_cycle64();

    /* Self-check: 1) all reflection coeffs stable |rc| < 32768; 2) prediction gain (E_in > 2 * E_res) */
    uint32_t pass = 1u;
    int64_t e_in = 0, e_res = 0;
    uint32_t chk = 0u;
    for (i = 0; i < GSM_ORDER; ++i) {
        if (g_rc[i] <= -32768 || g_rc[i] >= 32768) pass = 0u;
        chk ^= ((uint32_t)g_rc[i] << (i & 7u));
    }
    for (i = 0; i < GSM_FRAME; ++i) {
        e_in  += (int64_t)g_speech[i] * g_speech[i];
        e_res += (int64_t)g_resid[i]  * g_resid[i];
        chk ^= (uint32_t)g_resid[i];
    }
    if (e_in <= 0 || e_res <= 0 || e_in < 2LL * e_res) pass = 0u;

    cy_report_result(15u, pass, chk, c1 - c0, GSM_FRAME, (uint32_t)(e_in / (e_res + 1LL)));
    return pass ? 0 : 1;
}
