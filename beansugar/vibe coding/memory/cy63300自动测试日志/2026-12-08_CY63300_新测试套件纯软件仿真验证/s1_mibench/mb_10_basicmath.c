#include "cy63300_runtime.h"

/* MiBench Basicmath (pure RV32IM integer/Q16.16 fixed-point, zero soft-float, zero sb/sh):
 * 1) Exact integer square root (isqrt)
 * 2) Q16.16 deg<->rad conversion
 * 3) Newton-Raphson cubic root solver for x^3 + a*x^2 + b*x + c = 0 (integer roots verified)
 */
static uint32_t bm_isqrt(uint32_t n)
{
    uint32_t res = 0u;
    uint32_t bit = 1u << 30;
    while (bit > n) bit >>= 2;
    while (bit != 0u) {
        if (n >= res + bit) {
            n -= res + bit;
            res = (res >> 1) + bit;
        } else {
            res >>= 1;
        }
        bit >>= 2;
    }
    return res;
}

/* Solve x^3 + a*x^2 + b*x + c = 0 in Q8 fixed-point via Newton iterations */
static int32_t bm_cubic_root_q8(int32_t a, int32_t b, int32_t c, int32_t x0_q8)
{
    int32_t x = x0_q8;
    int32_t iter;
    for (iter = 0; iter < 12; ++iter) {
        /* f(x) in Q8: ((x*x)>>8)*x>>8 + a*((x*x)>>8) + b*x + (c<<8) */
        int64_t x2 = ((int64_t)x * (int64_t)x) >> 8;
        int64_t f  = ((x2 * (int64_t)x) >> 8) + (int64_t)a * x2 + (int64_t)b * (int64_t)x + ((int64_t)c << 8);
        int64_t df = 3 * x2 + 2 * (int64_t)a * (int64_t)x + ((int64_t)b << 8);
        if (df == 0) break;
        int32_t step = (int32_t)((f << 8) / df);
        x -= step;
        if (step == 0) break;
    }
    return x;
}

int main(void)
{
    uint32_t i, pass = 1u, chk = 0u;
    uint32_t sq_inputs[32];
    uint32_t sq_out[32];

    for (i = 0; i < 32u; ++i) {
        sq_inputs[i] = (i + 1u) * (i + 1u) * 37u + i * 13u;
    }

    /* Timed pure math kernel: 32 isqrt + 16 deg/rad + 4 cubics = 52 ops */
    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < 32u; ++i) {
        sq_out[i] = bm_isqrt(sq_inputs[i]);
    }
    /* Q16.16 deg2rad (pi/180 in Q16 = 1144) and rad2deg (180/pi in Q16 = 3754936) */
    int32_t rad_acc = 0;
    for (i = 0; i < 16u; ++i) {
        int32_t deg = (int32_t)(i * 22u);
        int32_t rad_q16 = deg * 1144;
        int32_t back = (int32_t)(((int64_t)rad_q16 * 3754936LL) >> 32);
        rad_acc += back;
    }
    /* Known exact integer roots:
     * (x-3)(x^2+1) = x^3 - 3x^2 + x - 3 => root x=3 (768 in Q8)
     * (x+5)(x^2+4) = x^3 + 5x^2 + 4x + 20 => root x=-5 (-1280 in Q8)
     * (x-2)(x-4)(x+1) = x^3 - 5x^2 + 2x + 8 => root x=4 (1024 in Q8) from x0=6
     * (x-1)(x^2+9) = x^3 - x^2 + 9x - 9 => root x=1 (256 in Q8)
     */
    int32_t r0 = bm_cubic_root_q8(-3, 1, -3, 5 << 8);
    int32_t r1 = bm_cubic_root_q8( 5, 4, 20, -8 << 8);
    int32_t r2 = bm_cubic_root_q8(-5, 2,  8, 6 << 8);
    int32_t r3 = bm_cubic_root_q8(-1, 9, -9, 3 << 8);
    uint64_t c1 = cy_read_cycle64();

    /* Strict verification */
    for (i = 0; i < 32u; ++i) {
        uint32_t r = sq_out[i];
        if ((uint64_t)r * r > sq_inputs[i] || (uint64_t)(r + 1u) * (r + 1u) <= sq_inputs[i]) {
            pass = 0u;
        }
        chk ^= (r << (i & 15u));
    }
    int32_t d0 = r0 - (3 << 8);  if (d0 < 0) d0 = -d0; if (d0 > 2) pass = 0u;
    int32_t d1 = r1 - (-5 << 8); if (d1 < 0) d1 = -d1; if (d1 > 2) pass = 0u;
    int32_t d2 = r2 - (4 << 8);  if (d2 < 0) d2 = -d2; if (d2 > 2) pass = 0u;
    int32_t d3 = r3 - (1 << 8);  if (d3 < 0) d3 = -d3; if (d3 > 2) pass = 0u;

    chk ^= (uint32_t)(r0 + r1 + r2 + r3 + rad_acc);
    cy_report_result(10u, pass, chk, c1 - c0, 52u, (uint32_t)r0);
    return pass ? 0 : 1;
}
