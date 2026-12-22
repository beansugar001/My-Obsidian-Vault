#include "p15j_common.h"

/* L08 Table VIII Real Full-CPU XSim CRC32 Benchmark:
 *   1. Self-check IEEE 802.3 "123456789" -> 0xCBF43926
 *   2. Paired BASE (1-byte table) vs OPT4 (4-byte word-load unrolled) on 4,096 B buffer (x 8 rounds = 32,768 B)
 *   3. Verifies bit-exact identical CRC between BASE and OPT4!
 */
static uint32_t crc_tab[256];
static uint32_t data_buf[1024]; /* 4,096 B */

static void init_crc(void) {
    for (uint32_t i = 0; i < 256u; i++) {
        uint32_t c = i;
        for (int j = 0; j < 8; j++) c = (c & 1u) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
        crc_tab[i] = c;
    }
}

static __attribute__((noinline)) uint32_t crc32_base(const uint8_t *buf, uint32_t len, uint32_t init) {
    uint32_t c = init ^ 0xFFFFFFFFu;
    for (uint32_t i = 0; i < len; i++) c = crc_tab[(c ^ buf[i]) & 0xFFu] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}

static __attribute__((noinline)) uint32_t crc32_opt4(const uint32_t *wbuf, uint32_t nwords, uint32_t init) {
    uint32_t c = init ^ 0xFFFFFFFFu;
    const uint32_t *tab = crc_tab;
    for (uint32_t i = 0; i < nwords; i++) {
        c ^= wbuf[i];
        c = tab[c & 0xFFu] ^ (c >> 8);
        c = tab[c & 0xFFu] ^ (c >> 8);
        c = tab[c & 0xFFu] ^ (c >> 8);
        c = tab[c & 0xFFu] ^ (c >> 8);
    }
    return c ^ 0xFFFFFFFFu;
}

int main(void) {
    init_crc();
    /* Test vector "123456789" -> 0xCBF43926 */
    uint8_t tv[9] = {'1','2','3','4','5','6','7','8','9'};
    uint32_t c_tv = crc32_base(tv, 9u, 0u);
    if (c_tv != 0xCBF43926u) { MBOX[0] = c_tv; MARK_FAIL(); }

    for (uint32_t i = 0; i < 1024u; i++) data_buf[i] = (i * 2654435761u) ^ 0xA5A55A5Au;

    /* Region 0: BASE 1-byte table (8 x 4096 B = 32,768 B, chained seed prevents DCE!) */
    uint32_t c_base = 0;
    MARK_START();
    uint32_t t0 = rdcycle();
    for (uint32_t r = 0; r < 8u; r++) {
        c_base = crc32_base((const uint8_t *)data_buf, 4096u, c_base);
        asm volatile("" : "+r"(c_base) :: "memory");
    }
    uint32_t dt_base = rdcycle() - t0;
    MBOX[0] = dt_base; MBOX[1] = 32768u; MBOX[2] = c_base; MBOX[3] = c_tv;
    MARK_END();

    /* Region 1: OPT4 4-byte word-load unrolled (8 x 4096 B = 32,768 B, chained seed!) */
    uint32_t c_opt = 0;
    MARK_START();
    t0 = rdcycle();
    for (uint32_t r = 0; r < 8u; r++) {
        c_opt = crc32_opt4(data_buf, 1024u, c_opt);
        asm volatile("" : "+r"(c_opt) :: "memory");
    }
    uint32_t dt_opt = rdcycle() - t0;
    MBOX[0] = dt_opt; MBOX[1] = 32768u; MBOX[2] = c_opt; MBOX[3] = (c_opt == c_base) ? 1u : 0u;
    MARK_END();

    if (c_opt != c_base) MARK_FAIL();
    MARK_PASS();
    for (;;) {}
}
