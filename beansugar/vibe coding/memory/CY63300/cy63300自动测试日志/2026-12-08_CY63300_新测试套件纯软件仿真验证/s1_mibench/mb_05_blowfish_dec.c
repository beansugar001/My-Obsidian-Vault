#include "cy63300_runtime.h"
#include "bf_common.h"

static BF_KEY g_bf_key;
static uint32_t g_buf[32]; /* 16 blocks = 128 bytes */

int main(void)
{
    const uint32_t key_w[7] = {
        0x64636261u, 0x68676665u, 0x6c6b6a69u, 0x706f6e6du,
        0x74737271u, 0x78777675u, 0x00007a79u
    };
    uint32_t blk[2] = { 0x324ed0feu, 0xf413a203u };
    uint32_t i;

    bf_set_key_words(&g_bf_key, key_w, 26u);
    bf_decrypt_block(&g_bf_key, blk);

    uint32_t pass = (blk[0] == 0x424c4f57u && blk[1] == 0x46495348u) ? 1u : 0u;

    for (i = 0; i < 32u; ++i) g_buf[i] = 0x24681357u ^ (i * 0x04030201u);

    /* Steady-state kernel: 16 blocks = 128 bytes */
    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < 16u; ++i) {
        bf_decrypt_block(&g_bf_key, &g_buf[i * 2u]);
    }
    uint64_t c1 = cy_read_cycle64();

    uint32_t chk = 0u;
    for (i = 0; i < 32u; ++i) chk ^= g_buf[i];

    cy_report_result(5u, pass, chk, c1 - c0, 128u, blk[0]);
    return pass ? 0 : 1;
}
