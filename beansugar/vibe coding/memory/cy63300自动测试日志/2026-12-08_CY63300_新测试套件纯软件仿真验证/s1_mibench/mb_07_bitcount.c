#include "cy63300_runtime.h"

/* MiBench Bitcount: 4 independent methods cross-checked for exact equality */
static const uint32_t NIBBLE_POP[16] = {
    0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4
};

static uint32_t bc_loop(uint32_t x)
{
    uint32_t n = 0u;
    while (x) { n += (x & 1u); x >>= 1; }
    return n;
}

static uint32_t bc_kernighan(uint32_t x)
{
    uint32_t n = 0u;
    while (x) { x &= (x - 1u); n++; }
    return n;
}

static uint32_t bc_lut4(uint32_t x)
{
    uint32_t n = 0u, i;
    for (i = 0; i < 8u; ++i) {
        n += NIBBLE_POP[x & 0xFu];
        x >>= 4;
    }
    return n;
}

static uint32_t bc_swar(uint32_t x)
{
    x = x - ((x >> 1) & 0x55555555u);
    x = (x & 0x33333333u) + ((x >> 2) & 0x33333333u);
    x = (x + (x >> 4)) & 0x0F0F0F0Fu;
    return (x * 0x01010101u) >> 24;
}

static uint32_t g_inputs[128];

int main(void)
{
    uint32_t i, s = 0x12345678u;
    for (i = 0; i < 128u; ++i) {
        s = s * 1664525u + 1013904223u;
        g_inputs[i] = s;
    }

    uint32_t sum0 = 0u, sum1 = 0u, sum2 = 0u, sum3 = 0u;
    uint32_t pass = 1u;

    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < 128u; ++i) {
        uint32_t x = g_inputs[i];
        uint32_t r0 = bc_loop(x);
        uint32_t r1 = bc_kernighan(x);
        uint32_t r2 = bc_lut4(x);
        uint32_t r3 = bc_swar(x);
        sum0 += r0; sum1 += r1; sum2 += r2; sum3 += r3;
        if (r0 != r1 || r1 != r2 || r2 != r3) pass = 0u;
    }
    uint64_t c1 = cy_read_cycle64();

    /* Known constant check: popcount(0xFFFFFFFF)=32, popcount(0x55555555)=16 */
    if (bc_swar(0xFFFFFFFFu) != 32u || bc_swar(0x55555555u) != 16u || bc_swar(0u) != 0u) {
        pass = 0u;
    }
    if (sum0 != sum1 || sum1 != sum2 || sum2 != sum3) pass = 0u;

    /* 128 inputs x 4 methods = 512 bitcount evaluations */
    cy_report_result(7u, pass, sum0, c1 - c0, 512u, sum3);
    return pass ? 0 : 1;
}
