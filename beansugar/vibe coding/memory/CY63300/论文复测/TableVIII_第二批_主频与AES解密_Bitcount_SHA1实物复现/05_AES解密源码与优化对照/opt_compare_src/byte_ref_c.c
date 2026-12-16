#include <stdint.h>
static const uint8_t INV_SBOX[256] = { 82,9,106,213,48,54,165,56,191,64,163,158,129,243,215,251,124,227,57,130,155,47,255,135,52,142,67,68,196,222,233,203,84,123,148,50,166,194,35,61,238,76,149,11,66,250,195,78,8,46,161,102,40,217,36,178,118,91,162,73,109,139,209,37,114,248,246,100,134,104,152,22,212,164,92,204,93,101,182,146,108,112,72,80,253,237,185,218,94,21,70,87,167,141,157,132,144,216,171,0,140,188,211,10,247,228,88,5,184,179,69,6,208,44,30,143,202,63,15,2,193,175,189,3,1,19,138,107,58,145,17,65,79,103,220,234,151,242,207,206,240,180,230,115,150,172,116,34,231,173,53,133,226,249,55,232,28,117,223,110,71,241,26,113,29,41,197,137,111,183,98,14,170,24,190,27,252,86,62,75,198,210,121,32,154,219,192,254,120,205,90,244,31,221,168,51,136,7,199,49,177,18,16,89,39,128,236,95,96,81,127,169,25,181,74,13,45,229,122,159,147,201,156,239,160,224,59,77,174,42,245,176,200,235,187,60,131,83,153,97,23,43,4,126,186,119,214,38,225,105,20,99,85,33,12,125 };
static const uint32_t EKEY[44] = { 0x03020100u,0x07060504u,0x0b0a0908u,0x0f0e0d0cu,0xfd74aad6u,0xfa72afd2u,0xf178a6dau,0xfe76abd6u,0x0bcf92b6u,0xf1bd3d64u,0x00c59bbeu,0xfeb33068u,0x4e74ffb6u,0xbfc9c2d2u,0xbf0c596cu,0x41bf6904u,0xbcf7f747u,0x033e3595u,0xbc326cf9u,0xfd8d05fdu,0xe8a3aa3cu,0xeb9d9fa9u,0x57aff350u,0xaa22f6adu,0x7d0f395eu,0x9692a6f7u,0xc13d55a7u,0x6b1fa30au,0x1a70f914u,0x8ce25fe3u,0x4ddf0a44u,0x26c0a94eu,0x35874347u,0xb9651ca4u,0xf4ba16e0u,0xd27abfaeu,0xd1329954u,0x685785f0u,0x9ced9310u,0x4e972cbeu,0x7f1d1113u,0x174a94e3u,0x8ba707f3u,0xc5302b4du };
static uint32_t g_buf[32];

static inline uint32_t rdcycle32(void) {
    uint32_t v;
    __asm__ volatile ("rdcycle %0" : "=r"(v));
    return v;
}
static inline uint8_t xtime(uint8_t x) { return (uint8_t)((x << 1) ^ ((x & 0x80u) ? 0x1bu : 0u)); }
static inline uint8_t gmul(uint8_t a, uint8_t b) {
    uint8_t p = 0;
    for (int i = 0; i < 8; ++i) { if (b & 1u) p ^= a; a = xtime(a); b >>= 1; }
    return p;
}
static void aes_dec_block_byte(uint32_t *blk) {
    uint8_t s[16], t[16];
    for (int c = 0; c < 4; ++c) {
        uint32_t w = blk[c] ^ EKEY[40 + c];
        s[4*c+0] = w & 255u; s[4*c+1] = (w>>8)&255u; s[4*c+2] = (w>>16)&255u; s[4*c+3] = (w>>24)&255u;
    }
    for (int rnd = 9; rnd >= 0; --rnd) {
        for (int c = 0; c < 4; ++c) {
            for (int r = 0; r < 4; ++r) {
                t[4*c+r] = INV_SBOX[s[4*((c - r) & 3) + r]];
            }
            uint32_t kw = EKEY[4*rnd + c];
            t[4*c+0] ^= kw & 255u; t[4*c+1] ^= (kw>>8)&255u; t[4*c+2] ^= (kw>>16)&255u; t[4*c+3] ^= (kw>>24)&255u;
        }
        if (rnd > 0) {
            for (int c = 0; c < 4; ++c) {
                uint8_t a0 = t[4*c+0], a1 = t[4*c+1], a2 = t[4*c+2], a3 = t[4*c+3];
                s[4*c+0] = gmul(0x0e,a0) ^ gmul(0x0b,a1) ^ gmul(0x0d,a2) ^ gmul(0x09,a3);
                s[4*c+1] = gmul(0x09,a0) ^ gmul(0x0e,a1) ^ gmul(0x0b,a2) ^ gmul(0x0d,a3);
                s[4*c+2] = gmul(0x0d,a0) ^ gmul(0x09,a1) ^ gmul(0x0e,a2) ^ gmul(0x0b,a3);
                s[4*c+3] = gmul(0x0b,a0) ^ gmul(0x0d,a1) ^ gmul(0x09,a2) ^ gmul(0x0e,a3);
            }
        } else {
            for (int i = 0; i < 16; ++i) s[i] = t[i];
        }
    }
    for (int c = 0; c < 4; ++c) {
        blk[c] = (uint32_t)s[4*c+0] | ((uint32_t)s[4*c+1]<<8) | ((uint32_t)s[4*c+2]<<16) | ((uint32_t)s[4*c+3]<<24);
    }
}
int main(void) {
    uint32_t t1 = 0;
    for (int i = 0; i < 32; ++i) { g_buf[i] = t1 ^ 0xa55a1234u; t1 += 0x04030201u; }
    g_buf[0]=0x33221100u; g_buf[1]=0x77665544u; g_buf[2]=0xbbaa9988u; g_buf[3]=0xffeeddccu;
    g_buf[4]=0; g_buf[5]=0; g_buf[6]=0; g_buf[7]=0;
    uint32_t c0 = rdcycle32();
    for (int b = 0; b < 8; ++b) aes_dec_block_byte(&g_buf[4*b]);
    uint32_t c1 = rdcycle32();
    volatile uint32_t *mb = (volatile uint32_t *)0x2000f000u;
    mb[0] = 0x41444532u; mb[6] = c0; mb[7] = c1; mb[8] = c1 - c0;
    uint32_t chk = 0; for (int i = 0; i < 32; ++i) chk ^= g_buf[i];
    mb[5] = chk; mb[16] = g_buf[0]; mb[17] = g_buf[1]; mb[18] = g_buf[2]; mb[19] = g_buf[3];
    return 0;
}
