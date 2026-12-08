#include "cy63300_runtime.h"

/* 433.milc (NEW - missing in Repo_Fanglongrui):
 * SU(3) 3x3 complex matrix lattice gauge plaquette kernel in Q14 fixed-point (word-only int32_t).
 */
#define Q14_ONE 16384
#define MILC_LINKS 16u

typedef struct {
    int32_t re[3][3];
    int32_t im[3][3];
} su3_t;

static su3_t g_U[MILC_LINKS];

static void su3_ident(su3_t *m)
{
    uint32_t r, c;
    for (r = 0; r < 3u; ++r)
        for (c = 0; c < 3u; ++c) {
            m->re[r][c] = (r == c) ? Q14_ONE : 0;
            m->im[r][c] = 0;
        }
}

/* C = A * B in Q14 */
static void su3_mul(const su3_t *a, const su3_t *b, su3_t *out)
{
    uint32_t r, c, k;
    for (r = 0; r < 3u; ++r) {
        for (c = 0; c < 3u; ++c) {
            int64_t sr = 0, si = 0;
            for (k = 0; k < 3u; ++k) {
                sr += (int64_t)a->re[r][k] * b->re[k][c] - (int64_t)a->im[r][k] * b->im[k][c];
                si += (int64_t)a->re[r][k] * b->im[k][c] + (int64_t)a->im[r][k] * b->re[k][c];
            }
            out->re[r][c] = (int32_t)((sr + (sr >= 0 ? 8192LL : -8192LL)) >> 14);
            out->im[r][c] = (int32_t)((si + (si >= 0 ? 8192LL : -8192LL)) >> 14);
        }
    }
}

/* C = A * B^dagger in Q14 */
static void su3_mul_adj(const su3_t *a, const su3_t *b, su3_t *out)
{
    uint32_t r, c, k;
    for (r = 0; r < 3u; ++r) {
        for (c = 0; c < 3u; ++c) {
            int64_t sr = 0, si = 0;
            for (k = 0; k < 3u; ++k) {
                /* B^dagger[k][c] = conj(B[c][k]) = (b->re[c][k], -b->im[c][k]) */
                sr += (int64_t)a->re[r][k] * b->re[c][k] + (int64_t)a->im[r][k] * b->im[c][k];
                si += (int64_t)a->im[r][k] * b->re[c][k] - (int64_t)a->re[r][k] * b->im[c][k];
            }
            out->re[r][c] = (int32_t)((sr + (sr >= 0 ? 8192LL : -8192LL)) >> 14);
            out->im[r][c] = (int32_t)((si + (si >= 0 ? 8192LL : -8192LL)) >> 14);
        }
    }
}

static int32_t su3_real_trace(const su3_t *m)
{
    return m->re[0][0] + m->re[1][1] + m->re[2][2];
}

int main(void)
{
    /* Exact Pythagorean SU(2) embedded in SU(3): cos = 3/5 (9830), sin = 4/5 (13107) in Q14
     * (9830^2 + 13107^2 = 268422349 vs 16384^2 = 268435456 -> unitary to <1e-4!)
     */
    su3_t rot01, rot12;
    su3_ident(&rot01);
    rot01.re[0][0] =  9830; rot01.re[0][1] = -13107;
    rot01.re[1][0] = 13107; rot01.re[1][1] =   9830;

    su3_ident(&rot12);
    rot12.re[1][1] =  9830; rot12.im[1][2] =  13107;
    rot12.im[2][1] = 13107; rot12.re[2][2] =   9830;

    uint32_t i, r, c;
    for (i = 0; i < MILC_LINKS; ++i) {
        if ((i & 3u) == 0u) g_U[i] = rot01;
        else if ((i & 3u) == 1u) g_U[i] = rot12;
        else if ((i & 3u) == 2u) su3_mul(&rot01, &rot12, &g_U[i]);
        else su3_ident(&g_U[i]);
    }

    /* Timed lattice plaquette loop: 16 plaquettes = 16 x (3 SU(3) matrix multiplies) */
    int32_t plaq_sum = 0;
    su3_t t1, t2, pmat;
    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < MILC_LINKS; ++i) {
        const su3_t *u1 = &g_U[i];
        const su3_t *u2 = &g_U[(i + 1u) & (MILC_LINKS - 1u)];
        const su3_t *u3 = &g_U[(i + 2u) & (MILC_LINKS - 1u)];
        const su3_t *u4 = &g_U[(i + 3u) & (MILC_LINKS - 1u)];
        su3_mul(u1, u2, &t1);
        su3_mul_adj(&t1, u3, &t2);
        su3_mul_adj(&t2, u4, &pmat);
        plaq_sum += su3_real_trace(&pmat);
    }
    uint64_t c1 = cy_read_cycle64();

    /* Strict unitarity & trace self-checks:
     * 1) g_U[2] * g_U[2]^dagger == I within <= 4 LSB
     * 2) Tr(I) == 3 * Q14_ONE (49152)
     * 3) |plaq_sum| <= 16 * 3 * Q14_ONE and non-zero
     */
    su3_t id_chk;
    su3_mul_adj(&g_U[2], &g_U[2], &id_chk);
    uint32_t pass = 1u;
    int32_t max_uerr = 0;
    for (r = 0; r < 3u; ++r) {
        for (c = 0; c < 3u; ++c) {
            int32_t er = id_chk.re[r][c] - ((r == c) ? Q14_ONE : 0);
            int32_t ei = id_chk.im[r][c];
            if (er < 0) er = -er;
            if (ei < 0) ei = -ei;
            if (er > max_uerr) max_uerr = er;
            if (ei > max_uerr) max_uerr = ei;
        }
    }
    if (max_uerr > 4) pass = 0u;
    if (su3_real_trace(&id_chk) < 3 * Q14_ONE - 12 || su3_real_trace(&id_chk) > 3 * Q14_ONE + 12) pass = 0u;
    if (plaq_sum == 0 || plaq_sum > (int32_t)(MILC_LINKS * 3u * Q14_ONE) || plaq_sum < -(int32_t)(MILC_LINKS * 3u * Q14_ONE)) pass = 0u;

    cy_report_result(109u, pass, (uint32_t)plaq_sum, c1 - c0, MILC_LINKS, (uint32_t)max_uerr);
    return pass ? 0 : 1;
}
