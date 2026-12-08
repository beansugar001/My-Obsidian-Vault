#include "cy63300_runtime.h"
#include "fft_common.h"

static int32_t g_re[FFT_N];
static int32_t g_im[FFT_N];

static int32_t cos_sample(uint32_t idx64)
{
    idx64 &= 63u;
    if (idx64 < 32u) return FFT_COS64[idx64];
    return -FFT_COS64[idx64 - 32u];
}

int main(void)
{
    uint32_t i;
    /* Pure cosine at bin k=5, amplitude = 1024 (>>4 from Q14) -> expected peak at bin 5 & 59 = 32768 */
    for (i = 0; i < FFT_N; ++i) {
        g_re[i] = cos_sample(5u * i) >> 4;
        g_im[i] = 0;
    }

    uint64_t c0 = cy_read_cycle64();
    fft64_q14(g_re, g_im, 0u);
    uint64_t c1 = cy_read_cycle64();

    /* Strict self-check: bins 5 and 59 must be ~32768, all other bins must be ~0 */
    uint32_t pass = 1u;
    int32_t d5  = g_re[5]  - 32768; if (d5  < 0) d5  = -d5;
    int32_t d59 = g_re[59] - 32768; if (d59 < 0) d59 = -d59;
    if (d5 > 64 || d59 > 64) pass = 0u;
    for (i = 0; i < FFT_N; ++i) {
        int32_t ai = g_im[i]; if (ai < 0) ai = -ai;
        if (ai > 64) pass = 0u;
        if (i != 5u && i != 59u) {
            int32_t ar = g_re[i]; if (ar < 0) ar = -ar;
            if (ar > 64) pass = 0u;
        }
    }

    uint32_t chk = (uint32_t)g_re[5] ^ ((uint32_t)g_re[59] << 1);
    cy_report_result(11u, pass, chk, c1 - c0, FFT_N, (uint32_t)g_re[5]);
    return pass ? 0 : 1;
}
