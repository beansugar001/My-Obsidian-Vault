#include "cy63300_runtime_v2.h"
#include "fft512_twiddle_q14.h"
#include "fft512_twiddle_q31.h"

#ifndef FFT_ONLY_CASE
#define FFT_ONLY_CASE 4
#endif
#include "fft512_vectors.h"

/* Parameterized FFT/IFFT for controlled single-variable ablations & N-scaling:
 *   FFT_N       : 64, 128, 256, or 512 (default 512)
 *   FFT_VARIANT :
 *     0 = V1_Q14_base       (int64 Q14, runtime bitrev, butterfly-inner)
 *     1 = V1b_Q14_bitrevLUT (int64 Q14, 240-pair LUT bitrev, butterfly-inner; N=512)
 *     2 = V1c_Q14_layoutS12 (int64 Q14, LUT bitrev, Stage1/2 mul-free, twiddle-outer)
 *     3 = V3_Q31_mulh       (Q31 mulh, LUT bitrev, Stage1/2 mul-free, twiddle-outer)
 *     4 = V3b_Q14_mul32safe (32-bit mul Q14, LUT bitrev, Stage1/2 mul-free, twiddle-outer; safe for |x|<=128)
 *   FFT_INVERSE : 0=FFT, 1=IFFT
 *   FFT_ROUNDTRIP : 0=single transform, 1=FFT then IFFT on same buffer
 */
#ifndef FFT_N
#define FFT_N 512u
#endif

#ifndef FFT_VARIANT
#define FFT_VARIANT 3
#endif

#ifndef FFT_INVERSE
#define FFT_INVERSE 0u
#endif

#ifndef FFT_ROUNDTRIP
#define FFT_ROUNDTRIP 0u
#endif

#if FFT_N == 64u
#define FFT_LOGN 6u
#define TW_STRIDE 8u
#elif FFT_N == 128u
#define FFT_LOGN 7u
#define TW_STRIDE 4u
#elif FFT_N == 256u
#define FFT_LOGN 8u
#define TW_STRIDE 2u
#elif FFT_N == 512u
#define FFT_LOGN 9u
#define TW_STRIDE 1u
#else
#error "Unsupported FFT_N"
#endif

#define CAT3_(a, b, c) a##b##c
#define CAT3(a, b, c) CAT3_(a, b, c)
#if FFT_INVERSE == 0u || FFT_ROUNDTRIP == 1u
#define SRC_RE CAT3(FFT_C, FFT_ONLY_CASE, _RE_IN)
#define SRC_IM CAT3(FFT_C, FFT_ONLY_CASE, _IM_IN)
#else
#define SRC_RE CAT3(FFT_C, FFT_ONLY_CASE, _IFFT_IN_RE)
#define SRC_IM CAT3(FFT_C, FFT_ONLY_CASE, _IFFT_IN_IM)
#endif

static int32_t g_re[FFT_N];
static int32_t g_im[FFT_N];

static inline int32_t mulh_s32(int32_t a, int32_t b)
{
    return (int32_t)(((int64_t)a * (int64_t)b) >> 32);
}

static inline uint32_t bitrev_n(uint32_t x)
{
    uint32_t r = 0u, b;
    for (b = 0; b < FFT_LOGN; ++b) {
        r = (r << 1) | (x & 1u);
        x >>= 1;
    }
    return r;
}

static inline void do_bitrev(int32_t * __restrict re, int32_t * __restrict im)
{
    uint32_t i;
#if (FFT_N == 512u) && (FFT_VARIANT >= 1)
    for (i = 0; i < FFT512_BITREV_PAIRS; ++i) {
        uint32_t p = FFT512_BITREV_SWAP[i];
        uint32_t a = p & 0xFFFFu;
        uint32_t b = p >> 16;
        int32_t tr = re[a]; re[a] = re[b]; re[b] = tr;
        int32_t ti = im[a]; im[a] = im[b]; im[b] = ti;
    }
#else
    for (i = 0; i < FFT_N; ++i) {
        uint32_t j = bitrev_n(i);
        if (i < j) {
            int32_t tr = re[i]; re[i] = re[j]; re[j] = tr;
            int32_t ti = im[i]; im[i] = im[j]; im[j] = ti;
        }
    }
#endif
}

static __attribute__((noinline)) void fft_kernel(int32_t * __restrict re,
                                                 int32_t * __restrict im,
                                                 uint32_t inverse)
{
    uint32_t i, s, j, k;
    do_bitrev(re, im);

#if FFT_VARIANT <= 1
    /* Butterfly-inner, all stages 1..LOGN using int64_t Q14 */
    for (s = 1u; s <= FFT_LOGN; ++s) {
        uint32_t m = 1u << s;
        uint32_t half = m >> 1;
        uint32_t step = (FFT_N >> s) * TW_STRIDE;
        for (k = 0; k < FFT_N; k += m) {
            uint32_t tw_idx = 0u;
            for (j = 0; j < half; ++j) {
                int32_t wr = FFT512_COS_Q14[tw_idx];
                int32_t wi = inverse ? FFT512_SIN_Q14[tw_idx] : -FFT512_SIN_Q14[tw_idx];
                int32_t ur = re[k + j];
                int32_t ui = im[k + j];
                int32_t vr = re[k + j + half];
                int32_t vi = im[k + j + half];
                int32_t tr = (int32_t)((((int64_t)vr * wr) - ((int64_t)vi * wi) + (1LL << 13)) >> 14);
                int32_t ti = (int32_t)((((int64_t)vr * wi) + ((int64_t)vi * wr) + (1LL << 13)) >> 14);
                re[k + j]        = ur + tr;
                im[k + j]        = ui + ti;
                re[k + j + half] = ur - tr;
                im[k + j + half] = ui - ti;
                tw_idx += step;
            }
        }
    }
#else
    /* Stage 1 (m=2): W=1 */
    for (k = 0; k < FFT_N; k += 2u) {
        int32_t r0 = re[k], r1 = re[k + 1u];
        int32_t i0 = im[k], i1 = im[k + 1u];
        re[k] = r0 + r1; re[k + 1u] = r0 - r1;
        im[k] = i0 + i1; im[k + 1u] = i0 - i1;
    }
    /* Stage 2 (m=4): W=1, -/+j */
    if (!inverse) {
        for (k = 0; k < FFT_N; k += 4u) {
            int32_t r0 = re[k], r2 = re[k + 2u], i0 = im[k], i2 = im[k + 2u];
            int32_t r1 = re[k + 1u], r3 = re[k + 3u], i1 = im[k + 1u], i3 = im[k + 3u];
            re[k] = r0 + r2; re[k + 2u] = r0 - r2;
            im[k] = i0 + i2; im[k + 2u] = i0 - i2;
            re[k + 1u] = r1 + i3; re[k + 3u] = r1 - i3;
            im[k + 1u] = i1 - r3; im[k + 3u] = i1 + r3;
        }
    } else {
        for (k = 0; k < FFT_N; k += 4u) {
            int32_t r0 = re[k], r2 = re[k + 2u], i0 = im[k], i2 = im[k + 2u];
            int32_t r1 = re[k + 1u], r3 = re[k + 3u], i1 = im[k + 1u], i3 = im[k + 3u];
            re[k] = r0 + r2; re[k + 2u] = r0 - r2;
            im[k] = i0 + i2; im[k + 2u] = i0 - i2;
            re[k + 1u] = r1 - i3; re[k + 3u] = r1 + i3;
            im[k + 1u] = i1 + r3; im[k + 3u] = i1 - r3;
        }
    }
    /* Stages 3..LOGN: twiddle-outer with j=0 peeled */
    for (s = 3u; s <= FFT_LOGN; ++s) {
        uint32_t m = 1u << s;
        uint32_t half = m >> 1;
        uint32_t step = (FFT_N >> s) * TW_STRIDE;
        for (k = 0; k < FFT_N; k += m) {
            int32_t ur = re[k], vr = re[k + half];
            int32_t ui = im[k], vi = im[k + half];
            re[k] = ur + vr; re[k + half] = ur - vr;
            im[k] = ui + vi; im[k + half] = ui - vi;
        }
        uint32_t tw_idx = step;
        for (j = 1u; j < half; ++j, tw_idx += step) {
#if FFT_VARIANT == 3
            int32_t wr = FFT512_COS_Q31[tw_idx];
            int32_t wi = inverse ? FFT512_SIN_Q31[tw_idx] : -FFT512_SIN_Q31[tw_idx];
            int32_t nwi = -wi;
#else
            int32_t wr = FFT512_COS_Q14[tw_idx];
            int32_t wi = inverse ? FFT512_SIN_Q14[tw_idx] : -FFT512_SIN_Q14[tw_idx];
#endif
            int32_t *pr0 = re + j, *pi0 = im + j;
            int32_t *pr1 = pr0 + half, *pi1 = pi0 + half;
            for (k = 0; k < FFT_N; k += m) {
                int32_t vr = *pr1, vi = *pi1;
#if FFT_VARIANT == 2
                int32_t tr = (int32_t)((((int64_t)vr * wr) - ((int64_t)vi * wi) + (1LL << 13)) >> 14);
                int32_t ti = (int32_t)((((int64_t)vr * wi) + ((int64_t)vi * wr) + (1LL << 13)) >> 14);
#elif FFT_VARIANT == 3
                int32_t tr = (mulh_s32(wr, vr) - mulh_s32(wi, vi)) << 1;
                int32_t ti = (mulh_s32(wr, vi) - mulh_s32(nwi, vr)) << 1;
#elif FFT_VARIANT == 4
                /* Provably overflow-free 32-bit mul when |x_in| <= 128: |v| <= 65536, |v*w| <= 2^30 < 2^31 */
                int32_t tr = (vr * wr - vi * wi + (1 << 13)) >> 14;
                int32_t ti = (vr * wi + vi * wr + (1 << 13)) >> 14;
#endif
                int32_t ur = *pr0, ui = *pi0;
                *pr0 = ur + tr; *pi0 = ui + ti;
                *pr1 = ur - tr; *pi1 = ui - ti;
                pr0 += m; pi0 += m; pr1 += m; pi1 += m;
            }
        }
    }
#endif

    if (inverse) {
        int32_t rnd = (int32_t)(FFT_N >> 1);
        for (i = 0; i < FFT_N; ++i) {
            int32_t rv = re[i], iv = im[i];
            re[i] = (rv >= 0) ? ((rv + rnd) >> FFT_LOGN) : -((-rv + rnd) >> FFT_LOGN);
            im[i] = (iv >= 0) ? ((iv + rnd) >> FFT_LOGN) : -((-iv + rnd) >> FFT_LOGN);
        }
    }
}

int main(void)
{
    uint32_t i;
    for (i = 0; i < FFT_N; ++i) {
        g_re[i] = SRC_RE[i];
        g_im[i] = SRC_IM[i];
#if FFT_VARIANT == 4
        /* Scale down by 16x for provably overflow-free 32-bit Q14 demonstration (|x| <= 128) */
        g_re[i] >>= 4;
        g_im[i] >>= 4;
#endif
    }

    __asm__ volatile ("" : : "r"(g_re), "r"(g_im) : "memory");
    cy_perf_win_start();
    uint64_t c0 = cy_read_cycle64();
#if FFT_ROUNDTRIP == 1u
    fft_kernel(g_re, g_im, 0u);
    fft_kernel(g_re, g_im, 1u);
#else
    fft_kernel(g_re, g_im, FFT_INVERSE);
#endif
    uint64_t c1 = cy_read_cycle64();
    cy_perf_win_stop();
    __asm__ volatile ("" : : "r"(g_re), "r"(g_im) : "memory");

    uint64_t dc = c1 - c0;
    uint32_t chk = cy_fnv1a_words((const uint32_t *)g_re, FFT_N)
                 ^ (cy_fnv1a_words((const uint32_t *)g_im, FFT_N) << 1);

    uint32_t pass = 1u;
    uint32_t max_rt_err = 0u;
#if FFT_ROUNDTRIP == 1u
    for (i = 0; i < FFT_N; ++i) {
        int32_t dr = g_re[i] - SRC_RE[i];
        int32_t di = g_im[i] - SRC_IM[i];
        if (dr < 0) dr = -dr;
        if (di < 0) di = -di;
        if ((uint32_t)dr > max_rt_err) max_rt_err = (uint32_t)dr;
        if ((uint32_t)di > max_rt_err) max_rt_err = (uint32_t)di;
    }
    if (max_rt_err > 4u) pass = 0u;
#endif

#if !defined(__riscv) && defined(HOST_DUMP_OUT)
    for (i = 0; i < FFT_N; ++i) {
        printf("PT %u %d %d\n", i, g_re[i], g_im[i]);
    }
#endif
    cy_set_aux(FFT_N, FFT_VARIANT, max_rt_err, (uint32_t)(uintptr_t)g_re);
    cy_report_result(FFT_INVERSE ? 12u : 11u, pass, chk, dc, 1u, max_rt_err);
    return pass ? 0 : 1;
}
