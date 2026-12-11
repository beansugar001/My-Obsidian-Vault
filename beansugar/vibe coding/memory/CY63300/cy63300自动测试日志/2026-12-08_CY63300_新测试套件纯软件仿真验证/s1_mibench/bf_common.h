#ifndef BF_COMMON_H
#define BF_COMMON_H

#include <stdint.h>

typedef struct {
    uint32_t P[18];
    uint32_t S[4][256];
} BF_KEY;

#include "bf_pi_const.h"

static inline uint32_t bf_F(const BF_KEY *k, uint32_t x)
{
    uint32_t a = (x >> 24) & 0xFFu;
    uint32_t b = (x >> 16) & 0xFFu;
    uint32_t c = (x >> 8)  & 0xFFu;
    uint32_t d = x & 0xFFu;
    uint32_t y = k->S[0][a] + k->S[1][b];
    y ^= k->S[2][c];
    y += k->S[3][d];
    return y;
}

/* Safe 2-word array interface: fixes original &data_l stack OOB bug */
static void bf_encrypt_block(const BF_KEY *k, uint32_t blk[2])
{
    uint32_t l = blk[0];
    uint32_t r = blk[1];
    uint32_t i;
    for (i = 0; i < 16u; ++i) {
        l ^= k->P[i];
        r ^= bf_F(k, l);
        uint32_t t = l; l = r; r = t;
    }
    uint32_t t = l; l = r; r = t;
    r ^= k->P[16];
    l ^= k->P[17];
    blk[0] = l;
    blk[1] = r;
}

static void bf_decrypt_block(const BF_KEY *k, uint32_t blk[2])
{
    uint32_t l = blk[0];
    uint32_t r = blk[1];
    uint32_t i;
    for (i = 17u; i > 1u; --i) {
        l ^= k->P[i];
        r ^= bf_F(k, l);
        uint32_t t = l; l = r; r = t;
    }
    uint32_t t = l; l = r; r = t;
    r ^= k->P[1];
    l ^= k->P[0];
    blk[0] = l;
    blk[1] = r;
}

static void bf_set_key_words(BF_KEY *k, const uint32_t *key_words, uint32_t nbytes)
{
    uint32_t i, j, idx = 0u;
    for (i = 0; i < 18u; ++i) k->P[i] = bf_init.P[i];
    for (i = 0; i < 4u; ++i)
        for (j = 0; j < 256u; ++j)
            k->S[i][j] = bf_init.S[i][j];

    for (i = 0; i < 18u; ++i) {
        uint32_t w = 0u;
        for (j = 0; j < 4u; ++j) {
            uint32_t b = (key_words[idx >> 2] >> ((idx & 3u) << 3)) & 0xFFu;
            w = (w << 8) | b;
            idx++;
            if (idx >= nbytes) idx = 0u;
        }
        k->P[i] ^= w;
    }

    uint32_t blk[2] = { 0u, 0u };
    for (i = 0; i < 18u; i += 2u) {
        bf_encrypt_block(k, blk);
        k->P[i]     = blk[0];
        k->P[i + 1] = blk[1];
    }
    for (i = 0; i < 4u; ++i) {
        for (j = 0; j < 256u; j += 2u) {
            bf_encrypt_block(k, blk);
            k->S[i][j]     = blk[0];
            k->S[i][j + 1] = blk[1];
        }
    }
}

#endif
