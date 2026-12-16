#include <stdint.h>
static const uint8_t INV_SBOX[256] = { 82,9,106,213,48,54,165,56,191,64,163,158,129,243,215,251,124,227,57,130,155,47,255,135,52,142,67,68,196,222,233,203,84,123,148,50,166,194,35,61,238,76,149,11,66,250,195,78,8,46,161,102,40,217,36,178,118,91,162,73,109,139,209,37,114,248,246,100,134,104,152,22,212,164,92,204,93,101,182,146,108,112,72,80,253,237,185,218,94,21,70,87,167,141,157,132,144,216,171,0,140,188,211,10,247,228,88,5,184,179,69,6,208,44,30,143,202,63,15,2,193,175,189,3,1,19,138,107,58,145,17,65,79,103,220,234,151,242,207,206,240,180,230,115,150,172,116,34,231,173,53,133,226,249,55,232,28,117,223,110,71,241,26,113,29,41,197,137,111,183,98,14,170,24,190,27,252,86,62,75,198,210,121,32,154,219,192,254,120,205,90,244,31,221,168,51,136,7,199,49,177,18,16,89,39,128,236,95,96,81,127,169,25,181,74,13,45,229,122,159,147,201,156,239,160,224,59,77,174,42,245,176,200,235,187,60,131,83,153,97,23,43,4,126,186,119,214,38,225,105,20,99,85,33,12,125 };
static const uint32_t DKEY[44] = { 0x7f1d1113u,0x174a94e3u,0x8ba707f3u,0xc5302b4du,0xbe29aa13u,0xf6af8f9cu,0x80f570f7u,0x03bff700u,0x63a46213u,0x4886258fu,0x765aff6bu,0x834a87f7u,0x74fc828du,0x2b22479cu,0x3edcdae4u,0xf510789cu,0x8d09e372u,0x5fdec511u,0x15fe9d78u,0xcbcca278u,0x2710c42eu,0xd2d72663u,0x4a205869u,0xde323f00u,0x04f5a2a8u,0xf5c7e24du,0x98f77e0au,0x94126769u,0x91e3c6c7u,0xf13240e5u,0x6d309c47u,0x0ce51963u,0x9902dba0u,0x60d18622u,0x9c02dca2u,0x61d58524u,0xf0df568cu,0xf9d35d82u,0xfcd35a80u,0xfdd75986u,0x03020100u,0x07060504u,0x0b0a0908u,0x0f0e0d0cu };
static uint32_t Td0[256], Td1[256], Td2[256], Td3[256];
static uint32_t g_buf[32];

static inline uint32_t rdcycle32(void) {
    uint32_t v;
    __asm__ volatile ("rdcycle %0" : "=r"(v));
    return v;
}
static inline uint32_t xt(uint32_t x) { return ((x << 1) ^ ((x & 0x80u) ? 0x11bu : 0u)); }
static void build_tables(void) {
    for (uint32_t i = 0; i < 256; ++i) {
        uint32_t v = INV_SBOX[i];
        uint32_t x2 = xt(v), x4 = xt(x2), x8 = xt(x4);
        uint32_t w = (x8^x4^x2) | ((x8^v)<<8) | ((x8^x4^v)<<16) | ((x8^x2^v)<<24);
        Td0[i] = w;
        w = (w<<8)|(w>>24); Td1[i] = w;
        w = (w<<8)|(w>>24); Td2[i] = w;
        w = (w<<8)|(w>>24); Td3[i] = w;
    }
}
static void aes_dec_block_tt(uint32_t *blk) {
    uint32_t a0 = blk[0]^DKEY[0], a1 = blk[1]^DKEY[1], a2 = blk[2]^DKEY[2], a3 = blk[3]^DKEY[3];
    for (int r = 1; r < 10; ++r) {
        const uint32_t *k = &DKEY[4*r];
        uint32_t b0 = k[0] ^ Td0[a0&255u] ^ Td1[(a3>>8)&255u] ^ Td2[(a2>>16)&255u] ^ Td3[(a1>>24)&255u];
        uint32_t b1 = k[1] ^ Td0[a1&255u] ^ Td1[(a0>>8)&255u] ^ Td2[(a3>>16)&255u] ^ Td3[(a2>>24)&255u];
        uint32_t b2 = k[2] ^ Td0[a2&255u] ^ Td1[(a1>>8)&255u] ^ Td2[(a0>>16)&255u] ^ Td3[(a3>>24)&255u];
        uint32_t b3 = k[3] ^ Td0[a3&255u] ^ Td1[(a2>>8)&255u] ^ Td2[(a1>>16)&255u] ^ Td3[(a0>>24)&255u];
        a0 = b0; a1 = b1; a2 = b2; a3 = b3;
    }
    const uint32_t *k = &DKEY[40];
    blk[0] = k[0] ^ INV_SBOX[a0&255u] ^ ((uint32_t)INV_SBOX[(a3>>8)&255u]<<8) ^ ((uint32_t)INV_SBOX[(a2>>16)&255u]<<16) ^ ((uint32_t)INV_SBOX[(a1>>24)&255u]<<24);
    blk[1] = k[1] ^ INV_SBOX[a1&255u] ^ ((uint32_t)INV_SBOX[(a0>>8)&255u]<<8) ^ ((uint32_t)INV_SBOX[(a3>>16)&255u]<<16) ^ ((uint32_t)INV_SBOX[(a2>>24)&255u]<<24);
    blk[2] = k[2] ^ INV_SBOX[a2&255u] ^ ((uint32_t)INV_SBOX[(a1>>8)&255u]<<8) ^ ((uint32_t)INV_SBOX[(a0>>16)&255u]<<16) ^ ((uint32_t)INV_SBOX[(a3>>24)&255u]<<24);
    blk[3] = k[3] ^ INV_SBOX[a3&255u] ^ ((uint32_t)INV_SBOX[(a2>>8)&255u]<<8) ^ ((uint32_t)INV_SBOX[(a1>>16)&255u]<<16) ^ ((uint32_t)INV_SBOX[(a0>>24)&255u]<<24);
}
int main(void) {
    build_tables();
    uint32_t t1 = 0;
    for (int i = 0; i < 32; ++i) { g_buf[i] = t1 ^ 0xa55a1234u; t1 += 0x04030201u; }
    g_buf[0]=0x33221100u; g_buf[1]=0x77665544u; g_buf[2]=0xbbaa9988u; g_buf[3]=0xffeeddccu;
    g_buf[4]=0; g_buf[5]=0; g_buf[6]=0; g_buf[7]=0;
    uint32_t c0 = rdcycle32();
    for (int b = 0; b < 8; ++b) aes_dec_block_tt(&g_buf[4*b]);
    uint32_t c1 = rdcycle32();
    volatile uint32_t *mb = (volatile uint32_t *)0x2000f000u;
    mb[0] = 0x41444532u; mb[6] = c0; mb[7] = c1; mb[8] = c1 - c0;
    uint32_t chk = 0; for (int i = 0; i < 32; ++i) chk ^= g_buf[i];
    mb[5] = chk; mb[16] = g_buf[0]; mb[17] = g_buf[1]; mb[18] = g_buf[2]; mb[19] = g_buf[3];
    return 0;
}
