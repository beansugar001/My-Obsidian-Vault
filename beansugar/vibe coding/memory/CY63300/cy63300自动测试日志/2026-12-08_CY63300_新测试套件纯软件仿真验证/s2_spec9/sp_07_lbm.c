#include "cy63300_runtime.h"

/* 470.lbm: 2D D2Q9 Lattice Boltzmann Method (BGK collision + periodic streaming, Q16 fixed-point, word-only) */
#define LBM_W 8u
#define LBM_N (LBM_W * LBM_W)
#define LBM_STEPS 6u

static int32_t g_f0[LBM_N][9];
static int32_t g_f1[LBM_N][9];

static const int32_t CX[9] = { 0,  1,  0, -1,  0,  1, -1, -1,  1 };
static const int32_t CY[9] = { 0,  0,  1,  0, -1,  1,  1, -1, -1 };
/* D2Q9 weights in Q16: 4/9=29127, 1/9=7282, 1/36=1820 (sum = 29127 + 4*7282 + 4*1820 = 65535) */
static const int32_t W9[9] = { 29127, 7282, 7282, 7282, 7282, 1820, 1820, 1820, 1820 };

static int64_t lbm_total_mass(int32_t (*f)[9])
{
    int64_t mass = 0;
    uint32_t i, q;
    for (i = 0; i < LBM_N; ++i)
        for (q = 0; q < 9u; ++q)
            mass += f[i][q];
    return mass;
}

static void lbm_step(int32_t (*src)[9], int32_t (*dst)[9])
{
    uint32_t x, y, q;
    for (y = 0; y < LBM_W; ++y) {
        for (x = 0; x < LBM_W; ++x) {
            uint32_t idx = y * LBM_W + x;
            int32_t rho = 0, ux_num = 0, uy_num = 0;
            for (q = 0; q < 9u; ++q) {
                int32_t fq = src[idx][q];
                rho += fq;
                ux_num += fq * CX[q];
                uy_num += fq * CY[q];
            }
            /* Q12 velocity */
            int32_t ux = (rho > 0) ? (int32_t)(((int64_t)ux_num << 12) / rho) : 0;
            int32_t uy = (rho > 0) ? (int32_t)(((int64_t)uy_num << 12) / rho) : 0;

            /* BGK collision with omega = 0.5 (exact shift >> 1) + mass-conserving remainder */
            int32_t post[9];
            int32_t post_sum = 0;
            for (q = 0; q < 9u; ++q) {
                int32_t cu = CX[q] * ux + CY[q] * uy; /* Q12 */
                /* feq = w_q * rho * (1 + 3*cu) in Q16 */
                int32_t factor = 4096 + 3 * cu; /* Q12 */
                int32_t feq = (int32_t)((((int64_t)W9[q] * rho) >> 16) * factor >> 12);
                post[q] = src[idx][q] + ((feq - src[idx][q]) >> 1);
                post_sum += post[q];
            }
            /* Restore rounding remainder to rest population q=0 for exact mass conservation */
            post[0] += (rho - post_sum);

            /* Periodic streaming */
            for (q = 0; q < 9u; ++q) {
                uint32_t nx = (uint32_t)((int32_t)x + CX[q] + (int32_t)LBM_W) & (LBM_W - 1u);
                uint32_t ny = (uint32_t)((int32_t)y + CY[q] + (int32_t)LBM_W) & (LBM_W - 1u);
                dst[ny * LBM_W + nx][q] = post[q];
            }
        }
    }
}

int main(void)
{
    uint32_t i, q, s;
    for (i = 0; i < LBM_N; ++i) {
        int32_t rho = (i == 27u || i == 28u) ? 80000 : 65536;
        for (q = 0; q < 9u; ++q) {
            g_f0[i][q] = (int32_t)(((int64_t)W9[q] * rho) >> 16);
        }
    }
    int64_t mass_before = lbm_total_mass(g_f0);

    uint64_t c0 = cy_read_cycle64();
    for (s = 0; s < LBM_STEPS; ++s) {
        if ((s & 1u) == 0u) lbm_step(g_f0, g_f1);
        else                lbm_step(g_f1, g_f0);
    }
    uint64_t c1 = cy_read_cycle64();

    int64_t mass_after = lbm_total_mass(g_f0);
    uint32_t pass = (mass_after == mass_before && mass_before > 0) ? 1u : 0u;
    uint32_t chk = 0u;
    for (i = 0; i < LBM_N; ++i) {
        for (q = 0; q < 9u; ++q) {
            if (g_f0[i][q] < 0) pass = 0u;
            chk ^= (uint32_t)g_f0[i][q];
        }
    }

    cy_report_result(107u, pass, chk, c1 - c0, LBM_N * LBM_STEPS, (uint32_t)(mass_after >> 8));
    return pass ? 0 : 1;
}
