#include "cy63300_runtime.h"

/* Standard FIPS-180-4 SHA-1 (big-endian word-only, zero sb/sh) */
static inline uint32_t rol32(uint32_t x, uint32_t n)
{
    return (x << n) | (x >> (32u - n));
}

static void sha1_transform(uint32_t state[5], const uint32_t block_be[16])
{
    uint32_t w[80];
    uint32_t i;
    for (i = 0; i < 16u; ++i) w[i] = block_be[i];
    for (i = 16; i < 80u; ++i) {
        w[i] = rol32(w[i - 3u] ^ w[i - 8u] ^ w[i - 14u] ^ w[i - 16u], 1u);
    }

    uint32_t a = state[0], b = state[1], c = state[2], d = state[3], e = state[4];
    for (i = 0; i < 80u; ++i) {
        uint32_t f, k;
        if (i < 20u) {
            f = (b & c) | ((~b) & d);
            k = 0x5A827999u;
        } else if (i < 40u) {
            f = b ^ c ^ d;
            k = 0x6ED9EBA1u;
        } else if (i < 60u) {
            f = (b & c) | (b & d) | (c & d);
            k = 0x8F1BBCDCu;
        } else {
            f = b ^ c ^ d;
            k = 0xCA62C1D6u;
        }
        uint32_t t = rol32(a, 5u) + f + e + k + w[i];
        e = d; d = c; c = rol32(b, 30u); b = a; a = t;
    }

    state[0] += a; state[1] += b; state[2] += c; state[3] += d; state[4] += e;
}

static uint32_t g_blocks[4][16]; /* 4 blocks = 256 bytes */

int main(void)
{
    /* 1. FIPS-180-4 vector: SHA-1("abc") = a9993e36 4706816a ba3e2571 7850c26c 9cd0d89d */
    uint32_t abc_blk[16];
    uint32_t i, b;
    for (i = 0; i < 16u; ++i) abc_blk[i] = 0u;
    abc_blk[0] = 0x61626380u; /* 'a','b','c', 0x80 */
    abc_blk[15] = 24u;        /* bit length = 3 * 8 = 24 */

    uint32_t st[5] = { 0x67452301u, 0xEFCDAB89u, 0x98BADCFEu, 0x10325476u, 0xC3D2E1F0u };
    sha1_transform(st, abc_blk);

    uint32_t pass = (st[0] == 0xa9993e36u &&
                     st[1] == 0x4706816au &&
                     st[2] == 0xba3e2571u &&
                     st[3] == 0x7850c26cu &&
                     st[4] == 0x9cd0d89du) ? 1u : 0u;

    /* Prepare 4 blocks (256 bytes) */
    for (b = 0; b < 4u; ++b) {
        for (i = 0; i < 16u; ++i) {
            g_blocks[b][i] = (b * 0x10101010u) ^ (i * 0x01020304u) ^ 0x55AA33CCu;
        }
    }

    uint32_t run_st[5] = { 0x67452301u, 0xEFCDAB89u, 0x98BADCFEu, 0x10325476u, 0xC3D2E1F0u };
    uint64_t c0 = cy_read_cycle64();
    for (b = 0; b < 4u; ++b) {
        sha1_transform(run_st, g_blocks[b]);
    }
    uint64_t c1 = cy_read_cycle64();

    uint32_t chk = run_st[0] ^ run_st[1] ^ run_st[2] ^ run_st[3] ^ run_st[4];
    cy_report_result(6u, pass, chk, c1 - c0, 256u, st[0]);
    return pass ? 0 : 1;
}
