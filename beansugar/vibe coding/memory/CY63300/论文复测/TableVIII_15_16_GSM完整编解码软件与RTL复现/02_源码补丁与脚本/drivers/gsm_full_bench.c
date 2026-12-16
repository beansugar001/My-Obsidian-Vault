#include "cy63300_runtime_v2.h"
#include "private.h"
#include "gsm.h"

#ifndef GSM_MODE
#define GSM_MODE 0 /* 0=encode, 1=decode */
#endif

#ifndef GSM_FRAMES
#define GSM_FRAMES 50u
#endif

#ifndef GSM_ROUNDS
#define GSM_ROUNDS 1u
#endif

#ifndef GSM_RESET_PER_ROUND
#define GSM_RESET_PER_ROUND 1u
#endif

#if GSM_MODE == 0
#define GSM_INCLUDE_PCM_IN
#define BENCH_ID 15u
#else
#define GSM_INCLUDE_GSM_IN
#define BENCH_ID 16u
#endif
#include "gsm_vectors_50f.h"

static struct gsm_state g_st;
volatile uint32_t g_frame_cyc[400];
volatile uint32_t g_frame_chk[400];

#if GSM_MODE == 0
static int16_t g_pcm_buf[160];
uint8_t g_enc_all[50 * 33]; /* 1650 bytes: stores last round's full 50 encoded frames */
#else
static uint8_t g_gsm_buf[33];
int16_t g_dec_all[50 * 160]; /* 16000 bytes: stores last round's full 50 decoded PCM frames */
#endif

static uint32_t fnv1a_bytes(const uint8_t *p, uint32_t n)
{
    uint32_t h = 2166136261u;
    uint32_t i;
    for (i = 0; i < n; ++i) {
        h ^= (uint32_t)p[i];
        h *= 16777619u;
    }
    return h;
}

int main(void)
{
    uint32_t r, f, idx = 0u;
    uint64_t total_kernel_cyc = 0ULL;
    uint64_t total_prep_cyc   = 0ULL;
    uint64_t total_init_cyc   = 0ULL;
    uint32_t fail_cnt = 0u;
    uint32_t agg_chk  = 2166136261u;

    uint64_t t_ov0 = cy_read_cycle64();
    uint64_t t_ov1 = cy_read_cycle64();
    uint32_t timer_ovh = (uint32_t)(t_ov1 - t_ov0);

    if (!GSM_RESET_PER_ROUND) {
        uint64_t i0 = cy_read_cycle64();
        gsm_state_init(&g_st);
        uint64_t i1 = cy_read_cycle64();
        total_init_cyc += (i1 - i0);
    }

    for (r = 0; r < GSM_ROUNDS; ++r) {
        if (GSM_RESET_PER_ROUND) {
            uint64_t i0 = cy_read_cycle64();
            gsm_state_init(&g_st);
            uint64_t i1 = cy_read_cycle64();
            total_init_cyc += (i1 - i0);
        }

        for (f = 0; f < GSM_FRAMES; ++f) {
#if GSM_MODE == 0
            /* Copy prepared PCM frame from Flash .rodata to mutable RAM buffer (gsm_encode takes non-const) */
            uint64_t p0 = cy_read_cycle64();
            gsm_bm_memcpy(g_pcm_buf, GSM_VOICE_PCM_50F[f], sizeof(g_pcm_buf));
            uint64_t p1 = cy_read_cycle64();
            total_prep_cyc += (p1 - p0);

            uint8_t *out_ptr = &g_enc_all[f * 33u];
            __asm__ volatile ("" : : "r"(g_pcm_buf), "r"(out_ptr) : "memory");
            if (idx == 0u) cy_perf_win_start();
            uint64_t c0 = cy_read_cycle64();
            gsm_encode(&g_st, g_pcm_buf, out_ptr);
            uint64_t c1 = cy_read_cycle64();
            if (idx == 0u) cy_perf_win_stop();
            __asm__ volatile ("" : : "r"(out_ptr) : "memory");

            uint32_t dc = (uint32_t)(c1 - c0);
            total_kernel_cyc += dc;
            uint32_t chk = fnv1a_bytes(out_ptr, 33u);
            if (GSM_RESET_PER_ROUND && chk != GSM_EXP_ENC_FNV[f]) {
                fail_cnt++;
            }
#else
            uint64_t p0 = cy_read_cycle64();
            gsm_bm_memcpy(g_gsm_buf, GSM_REF_STREAM_50F[f], 33u);
            uint64_t p1 = cy_read_cycle64();
            total_prep_cyc += (p1 - p0);

            int16_t *out_ptr = &g_dec_all[f * 160u];
            __asm__ volatile ("" : : "r"(g_gsm_buf), "r"(out_ptr) : "memory");
            if (idx == 0u) cy_perf_win_start();
            uint64_t c0 = cy_read_cycle64();
            int rc = gsm_decode(&g_st, g_gsm_buf, out_ptr);
            uint64_t c1 = cy_read_cycle64();
            if (idx == 0u) cy_perf_win_stop();
            __asm__ volatile ("" : : "r"(out_ptr) : "memory");

            uint32_t dc = (uint32_t)(c1 - c0);
            total_kernel_cyc += dc;
            uint32_t chk = fnv1a_bytes((const uint8_t *)out_ptr, 320u);
            if (rc != 0 || (GSM_RESET_PER_ROUND && chk != GSM_EXP_DEC_FNV[f])) {
                fail_cnt++;
            }
#endif
            if (idx < 400u) {
                g_frame_cyc[idx] = dc;
                g_frame_chk[idx] = chk;
            }
            agg_chk ^= chk;
            agg_chk *= 16777619u;
            idx++;
        }
    }

    uint32_t pass = (fail_cnt == 0u) ? 1u : 0u;
    cy_set_aux(timer_ovh, (uint32_t)total_prep_cyc, (uint32_t)(uintptr_t)g_frame_cyc,
#if GSM_MODE == 0
               (uint32_t)(uintptr_t)g_enc_all
#else
               (uint32_t)(uintptr_t)g_dec_all
#endif
    );
    cy_report_result(BENCH_ID, pass, agg_chk, total_kernel_cyc, idx, g_frame_cyc[0]);
    return pass ? 0 : 1;
}
