#include "cy63300_runtime_v2.h"
#include "ulaw_tables.h"
#define GSM_INCLUDE_PCM_IN
#include "gsm_vectors_50f.h"

static uint8_t g_ulaw[160];
static int16_t g_pcm[160];

int main(void)
{
    uint32_t i;
    for (i = 0; i < 160u; ++i) {
        g_ulaw[i] = s2u[(GSM_VOICE_PCM_50F[0][i] >> 3) & 0x1FFFu];
    }
    __asm__ volatile ("" : : "r"(g_ulaw), "r"(g_pcm) : "memory");
    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < 160u; ++i) {
        g_pcm[i] = (int16_t)u2s[g_ulaw[i]];
    }
    uint64_t c1 = cy_read_cycle64();
    for (i = 0; i < 160u; ++i) {
        g_ulaw[i] = s2u[(g_pcm[i] >> 3) & 0x1FFFu];
    }
    uint64_t c2 = cy_read_cycle64();
    __asm__ volatile ("" : : "r"(g_ulaw), "r"(g_pcm) : "memory");

    uint32_t chk = cy_fnv1a_words((const uint32_t *)g_ulaw, 40u);
    /* mb4..5 = u2s+s2u total, aux0 = u2s_160, mb9 = s2u_160 */
    cy_set_aux((uint32_t)(c2 - c1), (uint32_t)(c1 - c0), 0u, 0u);
    cy_report_result(16u, 1u, chk, (c2 - c0), 1u, (uint32_t)(c1 - c0));
    return 0;
}
