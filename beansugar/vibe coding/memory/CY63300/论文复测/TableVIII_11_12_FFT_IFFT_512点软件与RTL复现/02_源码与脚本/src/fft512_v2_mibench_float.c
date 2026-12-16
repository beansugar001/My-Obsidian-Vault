#include "cy63300_runtime_v2.h"
#include <math.h>

#define FFT_ONLY_CASE 4
#include "fft512_vectors.h"

#ifndef FFT_INVERSE
#define FFT_INVERSE 0
#endif

/* Direct bare-metal port of official MiBench telecomm/FFT (Don Cross fourierf.c + fftmisc.c)
 * ZERO algorithm changes: keeps float arrays, double trig, Chebyshev recurrence, and /NumSamples.
 * Only replaces malloc/fprintf/exit with static arrays and return code.
 */
#define DDC_PI (3.14159265358979323846)

static unsigned NumberOfBitsNeeded(unsigned PowerOfTwo)
{
    unsigned i;
    for (i = 0;; i++) {
        if (PowerOfTwo & (1u << i)) return i;
    }
}

static unsigned ReverseBits(unsigned index, unsigned NumBits)
{
    unsigned i, rev;
    for (i = rev = 0; i < NumBits; i++) {
        rev = (rev << 1) | (index & 1u);
        index >>= 1;
    }
    return rev;
}

static __attribute__((noinline)) void mibench_fft_float(
    unsigned NumSamples, int InverseTransform,
    const float *RealIn, const float *ImagIn,
    float *RealOut, float *ImagOut)
{
    unsigned NumBits = NumberOfBitsNeeded(NumSamples);
    unsigned i, j, k, n;
    unsigned BlockSize, BlockEnd;
    double angle_numerator = 2.0 * DDC_PI;
    double tr, ti;

    if (InverseTransform) angle_numerator = -angle_numerator;

    for (i = 0; i < NumSamples; i++) {
        j = ReverseBits(i, NumBits);
        RealOut[j] = RealIn[i];
        ImagOut[j] = (ImagIn == NULL) ? 0.0f : ImagIn[i];
    }

    BlockEnd = 1;
    for (BlockSize = 2; BlockSize <= NumSamples; BlockSize <<= 1) {
        double delta_angle = angle_numerator / (double)BlockSize;
        double sm2 = sin(-2.0 * delta_angle);
        double sm1 = sin(-delta_angle);
        double cm2 = cos(-2.0 * delta_angle);
        double cm1 = cos(-delta_angle);
        double w = 2.0 * cm1;
        double ar[3], ai[3];

        for (i = 0; i < NumSamples; i += BlockSize) {
            ar[2] = cm2; ar[1] = cm1;
            ai[2] = sm2; ai[1] = sm1;
            for (j = i, n = 0; n < BlockEnd; j++, n++) {
                ar[0] = w * ar[1] - ar[2];
                ar[2] = ar[1]; ar[1] = ar[0];
                ai[0] = w * ai[1] - ai[2];
                ai[2] = ai[1]; ai[1] = ai[0];

                k = j + BlockEnd;
                tr = ar[0] * RealOut[k] - ai[0] * ImagOut[k];
                ti = ar[0] * ImagOut[k] + ai[0] * RealOut[k];

                RealOut[k] = (float)(RealOut[j] - tr);
                ImagOut[k] = (float)(ImagOut[j] - ti);
                RealOut[j] = (float)(RealOut[j] + tr);
                ImagOut[j] = (float)(ImagOut[j] + ti);
            }
        }
        BlockEnd = BlockSize;
    }

    if (InverseTransform) {
        double denom = (double)NumSamples;
        for (i = 0; i < NumSamples; i++) {
            RealOut[i] = (float)(RealOut[i] / denom);
            ImagOut[i] = (float)(ImagOut[i] / denom);
        }
    }
}

static float g_in_re[512];
static float g_in_im[512];
static float g_out_re[512];
static float g_out_im[512];

int main(void)
{
    uint32_t i;
    for (i = 0; i < 512u; ++i) {
#if FFT_INVERSE == 0
        g_in_re[i] = (float)FFT_C4_RE_IN[i];
        g_in_im[i] = (float)FFT_C4_IM_IN[i];
#else
        g_in_re[i] = (float)FFT_C4_IFFT_IN_RE[i];
        g_in_im[i] = (float)FFT_C4_IFFT_IN_IM[i];
#endif
    }

    cy_perf_win_start();
    uint64_t c0 = cy_read_cycle64();
    mibench_fft_float(512u, FFT_INVERSE, g_in_re, g_in_im, g_out_re, g_out_im);
    uint64_t c1 = cy_read_cycle64();
    cy_perf_win_stop();

    /* Rounded int32 checksum for cross-checking */
    uint32_t h = 2166136261u;
    for (i = 0; i < 512u; ++i) {
        int32_t r = (int32_t)(g_out_re[i] >= 0.0f ? (g_out_re[i] + 0.5f) : (g_out_re[i] - 0.5f));
        int32_t m = (int32_t)(g_out_im[i] >= 0.0f ? (g_out_im[i] + 0.5f) : (g_out_im[i] - 0.5f));
        h ^= (uint32_t)r; h *= 16777619u;
        h ^= (uint32_t)m; h *= 16777619u;
    }

    cy_set_aux(0u, 0u, (uint32_t)(uintptr_t)g_out_re, (uint32_t)(uintptr_t)g_out_im);
    cy_report_result(FFT_INVERSE ? 12u : 11u, 1u, h, c1 - c0, 1u, (uint32_t)(c1 - c0));
    return 0;
}
