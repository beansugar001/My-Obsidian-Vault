#include "cy63300_runtime.h"
#include "aes_common.h"

static uint32_t g_rk[44];
static uint32_t g_buf[4 * 8]; /* 8 blocks = 128 bytes */

int main(void)
{
    /* FIPS-197 Appendix B test vector */
    const uint32_t key[4] = { 0x2b7e1516u, 0x28aed2a6u, 0xabf71588u, 0x09cf4f3cu };
    const uint32_t pt[4]  = { 0x3243f6a8u, 0x885a308du, 0x313198a2u, 0xe0370734u };
    const uint32_t exp[4] = { 0x3925841du, 0x02dc09fbu, 0xdc118597u, 0x196a0b32u };
    uint32_t ct[4];
    uint32_t i;

    aes128_key_expand(key, g_rk);
    aes128_encrypt_block(pt, ct, g_rk);

    uint32_t pass = (ct[0] == exp[0] && ct[1] == exp[1] &&
                     ct[2] == exp[2] && ct[3] == exp[3]) ? 1u : 0u;

    for (i = 0; i < 32u; ++i) g_buf[i] = pt[i & 3u] ^ (i * 0x11111111u);

    /* Steady-state kernel: 8 blocks = 128 bytes */
    uint64_t c0 = cy_read_cycle64();
    aes128_key_expand(key, g_rk);
    for (i = 0; i < 8u; ++i) {
        aes128_encrypt_block(&g_buf[i * 4u], &g_buf[i * 4u], g_rk);
    }
    uint64_t c1 = cy_read_cycle64();

    uint32_t chk = 0u;
    for (i = 0; i < 32u; ++i) chk ^= g_buf[i];

    cy_report_result(2u, pass, chk, c1 - c0, 128u, ct[0]);
    return pass ? 0 : 1;
}
