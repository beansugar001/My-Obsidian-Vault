#ifndef GSM_COMMON_H
#define GSM_COMMON_H

#include <stdint.h>

/* GSM 06.10 8th-order LPC analysis / synthesis core (Q15 fixed-point, word-only int32_t) */
#define GSM_FRAME 160u
#define GSM_ORDER 8u

static void gsm_autocorr_lpc(const int32_t s[GSM_FRAME], int32_t rc_q15[GSM_ORDER])
{
    int64_t r[GSM_ORDER + 1u];
    uint32_t k, n;
    for (k = 0; k <= GSM_ORDER; ++k) {
        int64_t acc = 0;
        for (n = k; n < GSM_FRAME; ++n) {
            acc += (int64_t)s[n] * (int64_t)s[n - k];
        }
        r[k] = acc;
    }

    /* Schur / Levinson-Durbin recursion for reflection coefficients rc_q15[0..7] */
    int64_t p[GSM_ORDER + 1u];
    int64_t q[GSM_ORDER + 1u];
    for (k = 0; k <= GSM_ORDER; ++k) p[k] = r[k];
    for (k = 1u; k <= GSM_ORDER; ++k) q[k] = r[k];

    for (k = 0; k < GSM_ORDER; ++k) {
        if (p[0] <= 0) {
            rc_q15[k] = 0;
            continue;
        }
        int64_t num = -p[1] * 32768LL;
        int32_t ki = (int32_t)(num / p[0]);
        if (ki > 32000) ki = 32000;
        if (ki < -32000) ki = -32000;
        rc_q15[k] = ki;

        if (k + 1u == GSM_ORDER) break;
        p[0] = p[0] + ((ki * p[1]) >> 15);
        uint32_t m;
        for (m = 1u; m < GSM_ORDER - k; ++m) {
            int64_t pm1 = p[m + 1u];
            int64_t qm  = q[m];
            p[m] = pm1 + ((ki * qm) >> 15);
            q[m] = qm  + ((ki * pm1) >> 15);
        }
    }
}

/* Short-term analysis lattice filter: input s -> residual d */
static void gsm_analysis_filter(const int32_t s[GSM_FRAME], const int32_t rc_q15[GSM_ORDER],
                                int32_t d[GSM_FRAME])
{
    int32_t u[GSM_ORDER];
    uint32_t i, k;
    for (i = 0; i < GSM_ORDER; ++i) u[i] = 0;

    for (k = 0; k < GSM_FRAME; ++k) {
        int32_t di = s[k];
        int32_t sav = di;
        for (i = 0; i < GSM_ORDER; ++i) {
            int32_t ui = u[i];
            int32_t ri = rc_q15[i];
            u[i] = sav;
            int32_t next_sav = ui + (int32_t)(((int64_t)ri * di + 16384LL) >> 15);
            di = di + (int32_t)(((int64_t)ri * ui + 16384LL) >> 15);
            sav = next_sav;
        }
        d[k] = di;
    }
}

/* Short-term synthesis lattice filter: residual d -> reconstructed s_hat */
static void gsm_synthesis_filter(const int32_t d[GSM_FRAME], const int32_t rc_q15[GSM_ORDER],
                                 int32_t s_hat[GSM_FRAME])
{
    int32_t v[GSM_ORDER + 1u];
    uint32_t i, k;
    for (i = 0; i <= GSM_ORDER; ++i) v[i] = 0;

    for (k = 0; k < GSM_FRAME; ++k) {
        int32_t sri = d[k];
        int32_t j;
        for (j = (int32_t)GSM_ORDER - 1; j >= 0; --j) {
            int32_t ri = rc_q15[j];
            sri = sri - (int32_t)(((int64_t)ri * v[j] + 16384LL) >> 15);
            v[j + 1] = v[j] + (int32_t)(((int64_t)ri * sri + 16384LL) >> 15);
        }
        v[0] = sri;
        s_hat[k] = sri;
    }
}

#endif
