#include "cy63300_runtime.h"
#include "fft_common.h"

static int32_t g_orig[FFT_N];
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
    /* Multi-tone signal: k=3 + k=11 */
    for (i = 0; i < FFT_N; ++i) {
        g_orig[i] = (cos_sample(3u * i) >> 5) + (cos_sample(11u * i) >> 6);
        g_re[i] = g_orig[i];
        g_im[i] = 0;
    }

    /* Forward FFT first (untimed setup) */
    fft64_q14(g_re, g_im, 0u);

    /* Timed pure IFFT kernel */
    uint64_t c0 = cy_read_cycle64();
    fft64_q14(g_re, g_im, 1u);
    uint64_t c1 = cy_read_cycle64();

    /* Strict reconstruction check: max abs error <= 4 LSB */
    uint32_t pass = 1u;
    int32_t max_err = 0;
    uint32_t chk = 0u;
    for (i = 0; i < FFT_N; ++i) {
        int32_t err = g_re[i] - g_orig[i];
        if (err < 0) err = -err;
        if (err > max_err) max_err = err;
        int32_t ie = g_im[i]; if (ie < 0) ie = -ie;
        if (ie > 4) pass = 0u;
        chk ^= ((uint32_t)g_re[i] + i);
    }
    if (max_err > 4) pass = 0u;

    cy_report_result(12u, pass, chk, c1 - c0, FFT_N, (uint32_t)max_err);
    return pass ? 0 : 1;
}
