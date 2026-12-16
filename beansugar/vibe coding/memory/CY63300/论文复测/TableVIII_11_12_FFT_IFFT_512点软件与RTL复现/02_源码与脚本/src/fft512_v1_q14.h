#ifndef FFT512_V1_Q14_H
#define FFT512_V1_Q14_H

#include <stdint.h>
#include "fft512_twiddle_q14.h"

/* V1: Direct unoptimized 512-point extension of historical new_test_suite/s1_mibench/fft_common.h
 * 9-stage Radix-2 DIT fixed-point Q14 (int64_t intermediate multiply + rounding >> 14, word-only int32_t).
 * Zero sb/sh. Exact symmetric /512 rounding for both positive and negative values on IFFT.
 */
static uint32_t bitrev9(uint32_t x)
{
    uint32_t r = 0u, i;
    for (i = 0; i < FFT512_LOGN; ++i) {
        r = (r << 1) | (x & 1u);
        x >>= 1;
    }
    return r;
}

static __attribute__((noinline)) void fft512_v1_q14(int32_t re[FFT512_N], int32_t im[FFT512_N], uint32_t inverse)
{
    uint32_t i, s, j, k;
    for (i = 0; i < FFT512_N; ++i) {
        uint32_t r = bitrev9(i);
        if (i < r) {
            int32_t tr = re[i]; re[i] = re[r]; re[r] = tr;
            int32_t ti = im[i]; im[i] = im[r]; im[r] = ti;
        }
    }

    for (s = 1u; s <= FFT512_LOGN; ++s) {
        uint32_t m = 1u << s;
        uint32_t half = m >> 1;
        uint32_t step = FFT512_N >> s;
        for (k = 0; k < FFT512_N; k += m) {
            for (j = 0; j < half; ++j) {
                uint32_t tw_idx = j * step;
                int32_t wr = FFT512_COS_Q14[tw_idx];
                int32_t wi = inverse ? FFT512_SIN_Q14[tw_idx] : -FFT512_SIN_Q14[tw_idx];
                int32_t ur = re[k + j];
                int32_t ui = im[k + j];
                int32_t vr = re[k + j + half];
                int32_t vi = im[k + j + half];
                int32_t tr = (int32_t)(((int64_t)wr * vr - (int64_t)wi * vi + 8192LL) >> 14);
                int32_t ti = (int32_t)(((int64_t)wr * vi + (int64_t)wi * vr + 8192LL) >> 14);
                re[k + j]        = ur + tr;
                im[k + j]        = ui + ti;
                re[k + j + half] = ur - tr;
                im[k + j + half] = ui - ti;
            }
        }
    }

    if (inverse) {
        for (i = 0; i < FFT512_N; ++i) {
            re[i] = (re[i] >= 0) ? ((re[i] + 256) >> 9) : -((-re[i] + 256) >> 9);
            im[i] = (im[i] >= 0) ? ((im[i] + 256) >> 9) : -((-im[i] + 256) >> 9);
        }
    }
}

#endif
