#include "cy63300_runtime.h"

/* MiBench Stringsearch: Boyer-Moore-Horspool over word-packed ASCII (zero sb/sh) */
static uint32_t g_skip[256];
static uint32_t g_text_words[64]; /* 256 bytes */

static uint32_t bmh_search_words(const uint32_t *text_w, uint32_t text_len,
                                 const uint32_t *pat_w, uint32_t pat_len,
                                 uint32_t *first_pos_out)
{
    uint32_t i, count = 0u;
    uint32_t first_pos = 0xFFFFFFFFu;
    if (pat_len == 0u || pat_len > text_len) {
        *first_pos_out = first_pos;
        return 0u;
    }
    for (i = 0; i < 256u; ++i) g_skip[i] = pat_len;
    for (i = 0; i + 1u < pat_len; ++i) {
        uint32_t c = cy_read_u8_from_u32(pat_w, i);
        g_skip[c] = pat_len - 1u - i;
    }

    uint32_t pos = 0u;
    while (pos <= text_len - pat_len) {
        int32_t j = (int32_t)pat_len - 1;
        while (j >= 0 &&
               cy_read_u8_from_u32(text_w, pos + (uint32_t)j) ==
               cy_read_u8_from_u32(pat_w, (uint32_t)j)) {
            j--;
        }
        if (j < 0) {
            if (first_pos == 0xFFFFFFFFu) first_pos = pos;
            count++;
            pos += 1u;
        } else {
            uint32_t last_c = cy_read_u8_from_u32(text_w, pos + pat_len - 1u);
            pos += g_skip[last_c];
        }
    }
    *first_pos_out = first_pos;
    return count;
}

static uint32_t naive_search_words(const uint32_t *text_w, uint32_t text_len,
                                   const uint32_t *pat_w, uint32_t pat_len,
                                   uint32_t *first_pos_out)
{
    uint32_t pos, j, count = 0u, first_pos = 0xFFFFFFFFu;
    for (pos = 0; pos + pat_len <= text_len; ++pos) {
        uint32_t ok = 1u;
        for (j = 0; j < pat_len; ++j) {
            if (cy_read_u8_from_u32(text_w, pos + j) != cy_read_u8_from_u32(pat_w, j)) {
                ok = 0u; break;
            }
        }
        if (ok) {
            if (first_pos == 0xFFFFFFFFu) first_pos = pos;
            count++;
        }
    }
    *first_pos_out = first_pos;
    return count;
}

int main(void)
{
    /* Build 256-byte deterministic ASCII corpus with known embedded patterns */
    uint32_t i;
    for (i = 0; i < 64u; ++i) {
        g_text_words[i] = 0x44434241u; /* "ABCD" repeated */
    }
    /* Embed "SEHTAG" at offsets 20, 100, 220; "RISCV" at 60, 180 */
    const uint32_t pat0[2] = { 0x54484553u, 0x00004741u }; /* "SEHTAG" len=6 */
    const uint32_t pat1[2] = { 0x43534952u, 0x00000056u }; /* "RISCV"  len=5 */
    const uint32_t pat2[2] = { 0x44434241u, 0x00000000u }; /* "ABCD"   len=4 */
    const uint32_t pat3[2] = { 0x5A5A5A5Au, 0x00000000u }; /* "ZZZZ"   len=4 (0 matches) */

    uint32_t offs0[3] = { 20u, 100u, 220u };
    for (i = 0; i < 3u; ++i) {
        uint32_t k;
        for (k = 0; k < 6u; ++k) cy_rmw_write_u8(g_text_words, offs0[i] + k, cy_read_u8_from_u32(pat0, k));
    }
    uint32_t offs1[2] = { 60u, 180u };
    for (i = 0; i < 2u; ++i) {
        uint32_t k;
        for (k = 0; k < 5u; ++k) cy_rmw_write_u8(g_text_words, offs1[i] + k, cy_read_u8_from_u32(pat1, k));
    }

    const uint32_t *pats[4] = { pat0, pat1, pat2, pat3 };
    const uint32_t plens[4] = { 6u, 5u, 4u, 4u };
    uint32_t bmh_cnt[4], bmh_pos[4];

    /* Timed BMH core: 4 pattern searches over 256-byte corpus = 1024 bytes scanned */
    uint64_t c0 = cy_read_cycle64();
    for (i = 0; i < 4u; ++i) {
        bmh_cnt[i] = bmh_search_words(g_text_words, 256u, pats[i], plens[i], &bmh_pos[i]);
    }
    uint64_t c1 = cy_read_cycle64();

    /* Exact reference verification against naive search */
    uint32_t pass = 1u, chk = 0u;
    for (i = 0; i < 4u; ++i) {
        uint32_t ref_pos = 0u;
        uint32_t ref_cnt = naive_search_words(g_text_words, 256u, pats[i], plens[i], &ref_pos);
        if (bmh_cnt[i] != ref_cnt || bmh_pos[i] != ref_pos) pass = 0u;
        chk = (chk << 8) ^ (bmh_cnt[i] + (bmh_pos[i] & 0xFFu));
    }
    if (bmh_cnt[0] != 3u || bmh_cnt[1] != 2u || bmh_cnt[3] != 0u) pass = 0u;

    cy_report_result(8u, pass, chk, c1 - c0, 1024u, bmh_cnt[0]);
    return pass ? 0 : 1;
}
