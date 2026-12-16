#ifndef FFT512_V3_OPT_H
#define FFT512_V3_OPT_H

#include <stdint.h>
#include "fft512_twiddle_q31.h"

/* V3: Optimized RV32IM 512-point Radix-2 DIT fixed-point FFT/IFFT
 * - Pure C, 100% bit-identical between PC x86 and RV32IM RTL (zero asm, zero sb/sh).
 * - Q31 twiddles + mulh-mapped ((int64_t)a * b) >> 32 (compiles to single RV32M mulh instruction,
 *   provably overflow-free for |x_in| <= 2^20 since |intermediate| <= 512 * 2^20 = 2^29 < 2^30).
 * - Precomputed 240-pair bit-reversal swap LUT (no runtime bitrev loop).
 * - Dedicated multiplier-free Stage 1 (m=2, W=1) and Stage 2 (m=4, W=1, +/-j).
 * - Twiddle-outer loop for Stages 3..9 with j=0 (W=1) peeled out to minimize RIB Flash/SRAM loads.
 */
static inline int32_t mulh_s32(int32_t a, int32_t b)
{
    return (int32_t)(((int64_t)a * (int64_t)b) >> 32);
}

static __attribute__((noinline)) void fft512_v3_opt(int32_t * __restrict re,
                                                    int32_t * __restrict im,
                                                    uint32_t inverse)
{
    uint32_t i, s, j, k;

    /* 1. Precomputed 240-pair bit-reversal swap */
    for (i = 0; i < FFT512_BITREV_PAIRS; ++i) {
        uint32_t p = FFT512_BITREV_SWAP[i];
        uint32_t a = p & 0xFFFFu;
        uint32_t b = p >> 16;
        int32_t tr = re[a]; re[a] = re[b]; re[b] = tr;
        int32_t ti = im[a]; im[a] = im[b]; im[b] = ti;
    }

    /* 2. Stage 1 (m=2, half=1): W = 1 (zero multiplies) */
    for (k = 0; k < FFT512_N; k += 2u) {
        int32_t r0 = re[k],     r1 = re[k + 1u];
        int32_t i0 = im[k],     i1 = im[k + 1u];
        re[k]      = r0 + r1;   re[k + 1u] = r0 - r1;
        im[k]      = i0 + i1;   im[k + 1u] = i0 - i1;
    }

    /* 3. Stage 2 (m=4, half=2): j=0 has W=1; j=1 has W = -j (fwd) or +j (inv) (zero multiplies) */
    if (!inverse) {
        for (k = 0; k < FFT512_N; k += 4u) {
            int32_t r0 = re[k],      r2 = re[k + 2u];
            int32_t i0 = im[k],      i2 = im[k + 2u];
            int32_t r1 = re[k + 1u], r3 = re[k + 3u];
            int32_t i1 = im[k + 1u], i3 = im[k + 3u];
            re[k]      = r0 + r2;    re[k + 2u] = r0 - r2;
            im[k]      = i0 + i2;    im[k + 2u] = i0 - i2;
            /* W = -j => tr = vi = i3, ti = -vr = -r3 */
            re[k + 1u] = r1 + i3;    re[k + 3u] = r1 - i3;
            im[k + 1u] = i1 - r3;    im[k + 3u] = i1 + r3;
        }
    } else {
        for (k = 0; k < FFT512_N; k += 4u) {
            int32_t r0 = re[k],      r2 = re[k + 2u];
            int32_t i0 = im[k],      i2 = im[k + 2u];
            int32_t r1 = re[k + 1u], r3 = re[k + 3u];
            int32_t i1 = im[k + 1u], i3 = im[k + 3u];
            re[k]      = r0 + r2;    re[k + 2u] = r0 - r2;
            im[k]      = i0 + i2;    im[k + 2u] = i0 - i2;
            /* W = +j => tr = -vi = -i3, ti = vr = r3 */
            re[k + 1u] = r1 - i3;    re[k + 3u] = r1 + i3;
            im[k + 1u] = i1 + r3;    im[k + 3u] = i1 - r3;
        }
    }

    /* 4. Stages 3..9 (m = 8..512): twiddle-outer with j=0 peeled out */
    for (s = 3u; s <= FFT512_LOGN; ++s) {
        uint32_t m = 1u << s;
        uint32_t half = m >> 1;
        uint32_t step = FFT512_N >> s;

        /* j = 0: W = 1 (zero multiplies) */
        for (k = 0; k < FFT512_N; k += m) {
            int32_t ur = re[k],        vr = re[k + half];
            int32_t ui = im[k],        vi = im[k + half];
            re[k]        = ur + vr;    re[k + half] = ur - vr;
            im[k]        = ui + vi;    im[k + half] = ui - vi;
        }

        /* j = 1..half-1: load twiddle ONCE per j across all N/m blocks */
        uint32_t tw_idx = step;
        for (j = 1u; j < half; ++j, tw_idx += step) {
            int32_t wr = FFT512_COS_Q31[tw_idx];
            int32_t wi = inverse ? FFT512_SIN_Q31[tw_idx] : -FFT512_SIN_Q31[tw_idx];
            int32_t nwi = -wi;
            int32_t *pr0 = re + j;
            int32_t *pi0 = im + j;
            int32_t *pr1 = pr0 + half;
            int32_t *pi1 = pi0 + half;
            for (k = 0; k < FFT512_N; k += m) {
                int32_t vr = *pr1;
                int32_t vi = *pi1;
                int32_t tr = (mulh_s32(wr, vr) - mulh_s32(wi, vi)) << 1;
                int32_t ti = (mulh_s32(wr, vi) - mulh_s32(nwi, vr)) << 1;
                int32_t ur = *pr0;
                int32_t ui = *pi0;
                *pr0 = ur + tr;
                *pi0 = ui + ti;
                *pr1 = ur - tr;
                *pi1 = ui - ti;
                pr0 += m; pi0 += m;
                pr1 += m; pi1 += m;
            }
        }
    }

    if (inverse) {
        for (i = 0; i < FFT512_N; ++i) {
            int32_t rv = re[i];
            int32_t iv = im[i];
            re[i] = (rv >= 0) ? ((rv + 256) >> 9) : -((-rv + 256) >> 9);
            im[i] = (iv >= 0) ? ((iv + 256) >> 9) : -((-iv + 256) >> 9);
        }
    }
}

#endif
