
#include <stdint.h>
void *memcpy(void *dst, const void *src, unsigned n) {
    uint8_t *d = (uint8_t *)dst; const uint8_t *s = (const uint8_t *)src;
    for (unsigned i = 0; i < n; ++i) d[i] = s[i];
    return dst;
}
typedef struct { uint32_t P[18]; uint32_t S[4][256]; } BF_KEY;
#include "bf_pi_const.h"

static inline uint32_t rdcycle(void) { uint32_t v; asm volatile("rdcycle %0" : "=r"(v)); return v; }

static volatile uint32_t *const MB = (volatile uint32_t *)0x2000F000u;
static volatile uint32_t *const EX = (volatile uint32_t *)0x2000F100u;

static BF_KEY g_key;
static uint32_t g_buf[32]; /* 16 blocks = 128 B */

static inline uint32_t bf_F(const BF_KEY *k, uint32_t x) {
    return (((k->S[0][(x >> 24) & 0xFFu] + k->S[1][(x >> 16) & 0xFFu]) ^
              k->S[2][(x >> 8) & 0xFFu]) + k->S[3][x & 0xFFu]);
}

__attribute__((noinline))
static void enc_rolled(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b], r = buf[2*b+1];
        for (uint32_t i = 0; i < 16u; ++i) { l ^= k->P[i]; r ^= bf_F(k, l); uint32_t t = l; l = r; r = t; }
        uint32_t t = l; l = r; r = t;
        buf[2*b] = l ^ k->P[17]; buf[2*b+1] = r ^ k->P[16];
    }
}

__attribute__((noinline))
static void dec_rolled(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b], r = buf[2*b+1];
        for (uint32_t i = 17u; i > 1u; --i) { l ^= k->P[i]; r ^= bf_F(k, l); uint32_t t = l; l = r; r = t; }
        uint32_t t = l; l = r; r = t;
        buf[2*b] = l ^ k->P[0]; buf[2*b+1] = r ^ k->P[1];
    }
}

__attribute__((noinline))
static void enc_pair(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b] ^ p[0], r = buf[2*b+1];
        for (uint32_t i = 1u; i < 16u; i += 2u) {
            r ^= (((s0[(l>>24)&255] + s1[(l>>16)&255]) ^ s2[(l>>8)&255]) + s3[l&255]) ^ p[i];
            l ^= (((s0[(r>>24)&255] + s1[(r>>16)&255]) ^ s2[(r>>8)&255]) + s3[r&255]) ^ p[i+1];
        }
        buf[2*b] = r ^ p[17]; buf[2*b+1] = l;
    }
}

__attribute__((noinline))
static void dec_pair(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b] ^ p[17], r = buf[2*b+1];
        for (uint32_t i = 16u; i > 0u; i -= 2u) {
            r ^= (((s0[(l>>24)&255] + s1[(l>>16)&255]) ^ s2[(l>>8)&255]) + s3[l&255]) ^ p[i];
            l ^= (((s0[(r>>24)&255] + s1[(r>>16)&255]) ^ s2[(r>>8)&255]) + s3[r&255]) ^ p[i-1];
        }
        buf[2*b] = r ^ p[0]; buf[2*b+1] = l;
    }
}

#define RND(A, B, PI) B ^= ((((s0[(A>>24)&255] + s1[(A>>16)&255]) ^ s2[(A>>8)&255]) + s3[A&255]) ^ (PI))

__attribute__((noinline))
static void enc_unroll16(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b] ^ p[0], r = buf[2*b+1];
        RND(l, r, p[1]);  RND(r, l, p[2]);  RND(l, r, p[3]);  RND(r, l, p[4]);
        RND(l, r, p[5]);  RND(r, l, p[6]);  RND(l, r, p[7]);  RND(r, l, p[8]);
        RND(l, r, p[9]);  RND(r, l, p[10]); RND(l, r, p[11]); RND(r, l, p[12]);
        RND(l, r, p[13]); RND(r, l, p[14]); RND(l, r, p[15]); RND(r, l, p[16]);
        buf[2*b] = r ^ p[17]; buf[2*b+1] = l;
    }
}

__attribute__((noinline))
static void dec_unroll16(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = buf[2*b] ^ p[17], r = buf[2*b+1];
        RND(l, r, p[16]); RND(r, l, p[15]); RND(l, r, p[14]); RND(r, l, p[13]);
        RND(l, r, p[12]); RND(r, l, p[11]); RND(l, r, p[10]); RND(r, l, p[9]);
        RND(l, r, p[8]);  RND(r, l, p[7]);  RND(l, r, p[6]);  RND(r, l, p[5]);
        RND(l, r, p[4]);  RND(r, l, p[3]);  RND(l, r, p[2]);  RND(r, l, p[1]);
        buf[2*b] = r ^ p[0]; buf[2*b+1] = l;
    }
}

__attribute__((noinline))
static void enc_cbc_pair(const BF_KEY *k, uint32_t *buf, uint32_t nblk) {
    const uint32_t *p = k->P;
    const uint32_t *s0 = k->S[0], *s1 = k->S[1], *s2 = k->S[2], *s3 = k->S[3];
    uint32_t ivl = 0x01234567u, ivr = 0x89ABCDEFu;
    for (uint32_t b = 0; b < nblk; ++b) {
        uint32_t l = (buf[2*b] ^ ivl) ^ p[0], r = buf[2*b+1] ^ ivr;
        for (uint32_t i = 1u; i < 16u; i += 2u) {
            r ^= (((s0[(l>>24)&255] + s1[(l>>16)&255]) ^ s2[(l>>8)&255]) + s3[l&255]) ^ p[i];
            l ^= (((s0[(r>>24)&255] + s1[(r>>16)&255]) ^ s2[(r>>8)&255]) + s3[r&255]) ^ p[i+1];
        }
        ivl = r ^ p[17]; ivr = l;
        buf[2*b] = ivl; buf[2*b+1] = ivr;
    }
}

__attribute__((noinline))
static void bf_set_key(BF_KEY *k) {
    const uint32_t kw[7] = { 0x64636261u, 0x68676665u, 0x6c6b6a69u, 0x706f6e6du, 0x74737271u, 0x78777675u, 0x00007a79u };
    for (uint32_t i = 0; i < 18u; ++i) k->P[i] = bf_init.P[i];
    for (uint32_t s = 0; s < 4u; ++s) for (uint32_t j = 0; j < 256u; ++j) k->S[s][j] = bf_init.S[s][j];
    uint32_t idx = 0;
    for (uint32_t i = 0; i < 18u; ++i) {
        uint32_t w = 0;
        for (uint32_t j = 0; j < 4u; ++j) {
            uint32_t b = (kw[idx >> 2] >> ((idx & 3u) << 3)) & 0xFFu;
            w = (w << 8) | b;
            idx++; if (idx >= 26u) idx = 0;
        }
        k->P[i] ^= w;
    }
    uint32_t blk[2] = { 0, 0 };
    for (uint32_t i = 0; i < 18u; i += 2u) { enc_pair(k, blk, 1); k->P[i] = blk[0]; k->P[i+1] = blk[1]; }
    for (uint32_t s = 0; s < 4u; ++s)
        for (uint32_t j = 0; j < 256u; j += 2u) { enc_pair(k, blk, 1); k->S[s][j] = blk[0]; k->S[s][j+1] = blk[1]; }
}

int main(void) {
    uint32_t t0, t1;
    t0 = rdcycle(); bf_set_key(&g_key); t1 = rdcycle(); EX[0] = t1 - t0;
    uint32_t kat[2] = { 0x424c4f57u, 0x46495348u };
    enc_unroll16(&g_key, kat, 1);
    uint32_t ok = (kat[0] == 0x324ed0feu && kat[1] == 0xf413a203u) ? 1u : 0u;
    dec_unroll16(&g_key, kat, 1);
    ok &= (kat[0] == 0x424c4f57u && kat[1] == 0x46495348u) ? 1u : 0u;

    for (uint32_t i = 0; i < 32u; ++i) g_buf[i] = 0x13572468u ^ (i * 0x01020304u);
    t0 = rdcycle(); enc_rolled(&g_key, g_buf, 16); t1 = rdcycle(); EX[1] = t1 - t0;
    t0 = rdcycle(); dec_rolled(&g_key, g_buf, 16); t1 = rdcycle(); EX[2] = t1 - t0;
    for (uint32_t i = 0; i < 32u; ++i) ok &= (g_buf[i] == (0x13572468u ^ (i * 0x01020304u)));

    t0 = rdcycle(); enc_pair(&g_key, g_buf, 16); t1 = rdcycle(); EX[3] = t1 - t0;
    t0 = rdcycle(); dec_pair(&g_key, g_buf, 16); t1 = rdcycle(); EX[4] = t1 - t0;
    for (uint32_t i = 0; i < 32u; ++i) ok &= (g_buf[i] == (0x13572468u ^ (i * 0x01020304u)));

    t0 = rdcycle(); enc_unroll16(&g_key, g_buf, 16); t1 = rdcycle(); EX[5] = t1 - t0;
    t0 = rdcycle(); dec_unroll16(&g_key, g_buf, 16); t1 = rdcycle(); EX[6] = t1 - t0;
    for (uint32_t i = 0; i < 32u; ++i) ok &= (g_buf[i] == (0x13572468u ^ (i * 0x01020304u)));

    t0 = rdcycle(); enc_cbc_pair(&g_key, g_buf, 16); t1 = rdcycle(); EX[7] = t1 - t0;

    MB[0] = 0x42464F50u;
    MB[1] = ok;
    MB[11] = 4u;
    return 0;
}
