#include "cy63300_runtime.h"

/* Standard IEEE 802.3 CRC32 (poly 0xEDB88320), word-only SRAM accesses */
static uint32_t g_crc_table[256];
static uint32_t g_data_words[64]; /* 256 bytes packed in 64 x uint32_t */

static void crc32_init_table(void)
{
    uint32_t i, j;
    for (i = 0; i < 256u; ++i) {
        uint32_t c = i;
        for (j = 0; j < 8u; ++j) {
            c = (c & 1u) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
        }
        g_crc_table[i] = c;
    }
}

static uint32_t crc32_words(const uint32_t *words, uint32_t nbytes, uint32_t crc)
{
    uint32_t i;
    crc = ~crc;
    for (i = 0; i < nbytes; ++i) {
        uint32_t b = (words[i >> 2] >> ((i & 3u) << 3)) & 0xFFu;
        crc = g_crc_table[(crc ^ b) & 0xFFu] ^ (crc >> 8);
    }
    return ~crc;
}

int main(void)
{
    uint32_t i;
    uint32_t vec_words[3] = {
        0x34333231u, /* "1234" */
        0x38373635u, /* "5678" */
        0x00000039u  /* "9"    */
    };

    crc32_init_table();

    /* 1. Standard IEEE 802.3 self-check: CRC32("123456789") == 0xCBF43926 */
    uint32_t std_crc = crc32_words(vec_words, 9u, 0u);
    uint32_t pass = (std_crc == 0xCBF43926u) ? 1u : 0u;

    /* Prepare 256-byte deterministic payload (word-only writes) */
    for (i = 0; i < 64u; ++i) {
        g_data_words[i] = (i * 0x04030201u) ^ 0xA55A1234u;
    }

    /* 2. Pure steady-state timed kernel: 4 x 256 B = 1024 B */
    uint32_t crc = 0u;
    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < 4u; ++i) {
        crc = crc32_words(g_data_words, 256u, crc);
    }
    uint64_t c1 = cy_read_cycle64();

    /* Consistency check: repeating the same 4-iter CRC must match */
    uint32_t crc_check = 0u;
    for (i = 0; i < 4u; ++i) {
        crc_check = crc32_words(g_data_words, 256u, crc_check);
    }
    if (crc != crc_check || crc == 0u) {
        pass = 0u;
    }

    cy_report_result(1u, pass, crc, c1 - c0, 1024u, std_crc);
    return pass ? 0 : 1;
}
