#include "cy63300_runtime.h"

/* 462.libquantum: Static 6-qubit (64-state) Q14 complex quantum register (ZERO malloc, ZERO OOM).
 * Fixes original libquantum.c 12.58 MB heap explosion.
 */
#define LQ_QUBITS 6u
#define LQ_STATES (1u << LQ_QUBITS)
#define LQ_ONE 16384 /* Q14 = 1.0 */
#define LQ_INV_SQRT2 11585 /* round(16384 / sqrt(2)) */

static int32_t g_re[LQ_STATES];
static int32_t g_im[LQ_STATES];

static void q_hadamard(uint32_t target)
{
    uint32_t mask = 1u << target;
    uint32_t i;
    for (i = 0; i < LQ_STATES; ++i) {
        if ((i & mask) == 0u) {
            uint32_t j = i | mask;
            int32_t r0 = g_re[i], i0 = g_im[i];
            int32_t r1 = g_re[j], i1 = g_im[j];
            g_re[i] = (int32_t)(((int64_t)(r0 + r1) * LQ_INV_SQRT2 + 8192LL) >> 14);
            g_im[i] = (int32_t)(((int64_t)(i0 + i1) * LQ_INV_SQRT2 + 8192LL) >> 14);
            g_re[j] = (int32_t)(((int64_t)(r0 - r1) * LQ_INV_SQRT2 + 8192LL) >> 14);
            g_im[j] = (int32_t)(((int64_t)(i0 - i1) * LQ_INV_SQRT2 + 8192LL) >> 14);
        }
    }
}

static void q_cnot(uint32_t ctrl, uint32_t target)
{
    uint32_t cm = 1u << ctrl, tm = 1u << target;
    uint32_t i;
    for (i = 0; i < LQ_STATES; ++i) {
        if ((i & cm) && !(i & tm)) {
            uint32_t j = i | tm;
            int32_t tr = g_re[i]; g_re[i] = g_re[j]; g_re[j] = tr;
            int32_t ti = g_im[i]; g_im[i] = g_im[j]; g_im[j] = ti;
        }
    }
}

static void q_phase_s(uint32_t target)
{
    /* S gate: |1> -> i*|1> */
    uint32_t mask = 1u << target;
    uint32_t i;
    for (i = 0; i < LQ_STATES; ++i) {
        if (i & mask) {
            int32_t r = g_re[i];
            g_re[i] = -g_im[i];
            g_im[i] = r;
        }
    }
}

static int64_t q_norm2(void)
{
    int64_t n2 = 0;
    uint32_t i;
    for (i = 0; i < LQ_STATES; ++i) {
        n2 += (int64_t)g_re[i] * g_re[i] + (int64_t)g_im[i] * g_im[i];
    }
    return n2;
}

int main(void)
{
    uint32_t i, q;
    for (i = 0; i < LQ_STATES; ++i) { g_re[i] = 0; g_im[i] = 0; }
    g_re[0] = LQ_ONE; /* |000000> */

    /* Timed circuit: H on all 6 qubits -> CNOT entanglement chain -> S -> S^3 -> uncompute CNOT -> H^6 */
    uint64_t c0 = cy_read_cycle64();
    for (q = 0; q < LQ_QUBITS; ++q) q_hadamard(q);
    for (q = 0; q + 1u < LQ_QUBITS; ++q) q_cnot(q, q + 1u);
    q_phase_s(0u);
    q_phase_s(0u);
    q_phase_s(0u);
    q_phase_s(0u); /* S^4 == I */
    for (q = LQ_QUBITS - 1u; q > 0u; --q) q_cnot(q - 1u, q);
    for (q = 0; q < LQ_QUBITS; ++q) q_hadamard(q);
    uint64_t c1 = cy_read_cycle64();

    /* Strict unitary self-check: state must return to |000000> (g_re[0] ~ 16384) and norm conserved */
    int64_t n2 = q_norm2();
    int64_t exp_n2 = (int64_t)LQ_ONE * LQ_ONE;
    int64_t ndiff = n2 - exp_n2; if (ndiff < 0) ndiff = -ndiff;
    int32_t d0 = g_re[0] - LQ_ONE; if (d0 < 0) d0 = -d0;
    uint32_t pass = (d0 <= 32 && ndiff < (exp_n2 >> 7)) ? 1u : 0u;
    for (i = 1u; i < LQ_STATES; ++i) {
        if (g_re[i] > 16 || g_re[i] < -16 || g_im[i] > 16 || g_im[i] < -16) pass = 0u;
    }

    cy_report_result(106u, pass, (uint32_t)g_re[0], c1 - c0, LQ_STATES, (uint32_t)(n2 >> 14));
    return pass ? 0 : 1;
}
