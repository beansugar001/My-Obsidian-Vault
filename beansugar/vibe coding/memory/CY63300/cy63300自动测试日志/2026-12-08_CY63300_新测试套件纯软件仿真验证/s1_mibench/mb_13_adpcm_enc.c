#include "cy63300_runtime.h"
#include "adpcm_common.h"

#define ADPCM_N 128u
static int32_t  g_pcm[ADPCM_N];
static uint32_t g_code[ADPCM_N];
static int32_t  g_rec[ADPCM_N];

int main(void)
{
    uint32_t i;
    /* Zero-start smooth triangle waveform (g_pcm[0]=0, step=300, peak=+-4800) */
    for (i = 0; i < ADPCM_N; ++i) {
        int32_t ph = (int32_t)(i & 63u);
        int32_t tri = (ph < 16) ? ph : ((ph < 48) ? (32 - ph) : (ph - 64));
        g_pcm[i] = tri * 300;
    }

    adpcm_state_t enc_st = { 0, 0 };
    uint64_t c0 = cy_read_cycle64();
    adpcm_encode(g_pcm, g_code, ADPCM_N, &enc_st);
    uint64_t c1 = cy_read_cycle64();

    /* Self-check: decode back and verify MSE/SNR quality (signal energy >> error energy) */
    adpcm_state_t dec_st = { 0, 0 };
    adpcm_decode(g_code, g_rec, ADPCM_N, &dec_st);

    int64_t sig_e = 0, err_e = 0;
    uint32_t chk = 0u;
    for (i = 0; i < ADPCM_N; ++i) {
        int64_t s = g_pcm[i];
        int64_t e = g_rec[i] - g_pcm[i];
        sig_e += s * s;
        err_e += e * e;
        chk = (chk << 1) ^ g_code[i] ^ (chk >> 31);
    }
    /* Real IMA-ADPCM on smooth wave achieves SNR > 15 dB (sig_e > 32 * err_e) */
    uint32_t pass = (enc_st.valprev == dec_st.valprev &&
                     enc_st.index == dec_st.index &&
                     err_e > 0 && sig_e > 32LL * err_e) ? 1u : 0u;

    cy_report_result(13u, pass, chk, c1 - c0, ADPCM_N, (uint32_t)(sig_e / (err_e + 1LL)));
    return pass ? 0 : 1;
}
