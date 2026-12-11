#ifndef FFT_COMMON_H
#define FFT_COMMON_H

#include <stdint.h>

/* 64-point Radix-2 DIT fixed-point Q14 FFT/IFFT (word-only int32_t, zero sb/sh) */
#define FFT_N 64u
#define FFT_LOGN 6u

/* cos(2*pi*k/64) * 16384 for k = 0..31 */
static const int32_t FFT_COS64[32] = {
    16384,  16305,  16069,  15679,  15137,  14449,  13623,  12665,
    11585,  10394,   9102,   7723,   6270,   4756,   3196,   1606,
        0,  -1606,  -3196,  -4756,  -6270,  -7723,  -9102, -10394,
   -11585, -12665, -13623, -14449, -15137, -15679, -16069, -16305
};

/* sin(2*pi*k/64) * 16384 for k = 0..31 */
static const int32_t FFT_SIN64[32] = {
        0,   1606,   3196,   4756,   6270,   7723,   9102,  10394,
    11585,  12665,  13623,  14449,  15137,  15679,  16069,  16305,
    16384,  16305,  16069,  15679,  15137,  14449,  13623,  12665,
    11585,  10394,   9102,   7723,   6270,   4756,   3196,   1606
};

static uint32_t bitrev6(uint32_t x)
{
    uint32_t r = 0u, i;
    for (i = 0; i < FFT_LOGN; ++i) {
        r = (r << 1) | (x & 1u);
        x >>= 1;
    }
    return r;
}

/* inverse == 0: forward FFT (W = e^{-j*2*pi*k/N}); inverse == 1: IFFT (W = e^{+j*2*pi*k/N}, /N) */
static void fft64_q14(int32_t re[FFT_N], int32_t im[FFT_N], uint32_t inverse)
{
    uint32_t i, s, j, k;
    for (i = 0; i < FFT_N; ++i) {
        uint32_t r = bitrev6(i);
        if (i < r) {
            int32_t tr = re[i]; re[i] = re[r]; re[r] = tr;
            int32_t ti = im[i]; im[i] = im[r]; im[r] = ti;
        }
    }

    for (s = 1u; s <= FFT_LOGN; ++s) {
        uint32_t m = 1u << s;
        uint32_t half = m >> 1;
        uint32_t step = FFT_N >> s;
        for (k = 0; k < FFT_N; k += m) {
            for (j = 0; j < half; ++j) {
                uint32_t tw_idx = j * step;
                int32_t wr = FFT_COS64[tw_idx];
                int32_t wi = inverse ? FFT_SIN64[tw_idx] : -FFT_SIN64[tw_idx];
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
        for (i = 0; i < FFT_N; ++i) {
            re[i] = (re[i] >= 0) ? ((re[i] + 32) >> 6) : -((-re[i] + 32) >> 6);
            im[i] = (im[i] >= 0) ? ((im[i] + 32) >> 6) : -((-im[i] + 32) >> 6);
        }
    }
}

#endif
