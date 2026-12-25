#include "benchmark.h"

typedef uint32_t SHA_LONG;
typedef uint8_t  SHA_BYTE;

#define SHA_BLOCKSIZE 64
#define SHA_DIGESTSIZE 20

typedef struct {
    SHA_LONG digest[5];
    SHA_LONG count_lo, count_hi;
    SHA_LONG data[16];
} SHA_INFO;

#define f1(x,y,z)  ((x & y) | (~x & z))
#define f2(x,y,z)  (x ^ y ^ z)
#define f3(x,y,z)  ((x & y) | (x & z) | (y & z))
#define f4(x,y,z)  (x ^ y ^ z)

#define CONST1 0x5a827999L
#define CONST2 0x6ed9eba1L
#define CONST3 0x8f1bbcdcL
#define CONST4 0xca62c1d6L

#define ROT32(x,n) ((x << n) | (x >> (32 - n)))

#define FUNC(n,i) \
    temp = ROT32(A,5) + f##n(B,C,D) + E + W[i] + CONST##n; \
    E = D; D = C; C = ROT32(B,30); B = A; A = temp

static void sha_transform(SHA_INFO *sha_info)
{
    int i;
    SHA_LONG temp, A, B, C, D, E, W[80];

    for (i = 0; i < 16; ++i)
        W[i] = sha_info->data[i];
    for (i = 16; i < 80; ++i)
        W[i] = W[i-3] ^ W[i-8] ^ W[i-14] ^ W[i-16];

    A = sha_info->digest[0];
    B = sha_info->digest[1];
    C = sha_info->digest[2];
    D = sha_info->digest[3];
    E = sha_info->digest[4];

    for (i = 0; i < 20; ++i) { FUNC(1,i); }
    for (i = 20; i < 40; ++i) { FUNC(2,i); }
    for (i = 40; i < 60; ++i) { FUNC(3,i); }
    for (i = 60; i < 80; ++i) { FUNC(4,i); }

    sha_info->digest[0] += A;
    sha_info->digest[1] += B;
    sha_info->digest[2] += C;
    sha_info->digest[3] += D;
    sha_info->digest[4] += E;
}

static void sha_init(SHA_INFO *sha_info)
{
    sha_info->digest[0] = 0x67452301L;
    sha_info->digest[1] = 0xefcdab89L;
    sha_info->digest[2] = 0x98badcfeL;
    sha_info->digest[3] = 0x10325476L;
    sha_info->digest[4] = 0xc3d2e1f0L;
    sha_info->count_lo = 0L;
    sha_info->count_hi = 0L;
}

static void sha_update(SHA_INFO *sha_info, const SHA_BYTE *buffer, int count)
{
    if ((sha_info->count_lo + ((SHA_LONG)count << 3)) < sha_info->count_lo)
        ++sha_info->count_hi;
    sha_info->count_lo += (SHA_LONG)count << 3;
    sha_info->count_hi += (SHA_LONG)count >> 29;

    while (count >= SHA_BLOCKSIZE) {
        memcpy(sha_info->data, buffer, SHA_BLOCKSIZE);
        sha_transform(sha_info);
        buffer += SHA_BLOCKSIZE;
        count -= SHA_BLOCKSIZE;
    }
    memcpy(sha_info->data, buffer, count);
}

static void sha_final(SHA_INFO *sha_info)
{
    int count;
    SHA_LONG lo_bit_count, hi_bit_count;

    lo_bit_count = sha_info->count_lo;
    hi_bit_count = sha_info->count_hi;
    count = (int)((lo_bit_count >> 3) & 0x3f);

    ((SHA_BYTE *)sha_info->data)[count++] = 0x80;
    if (count > 56) {
        while (count < 64)
            ((SHA_BYTE *)sha_info->data)[count++] = 0;
        sha_transform(sha_info);
        count = 0;
    }
    while (count < 56)
        ((SHA_BYTE *)sha_info->data)[count++] = 0;

    sha_info->data[14] = hi_bit_count;
    sha_info->data[15] = lo_bit_count;
    sha_transform(sha_info);
}

static const uint8_t sha_test_data[] = {
    0x61,0x62,0x63,0x64,0x65,0x66,0x67,0x68,
    0x69,0x6a,0x6b,0x6c,0x6d,0x6e,0x6f,0x70,
    0x71,0x72,0x73,0x74,0x75,0x76,0x77,0x78,
    0x79,0x7a,0x41,0x42,0x43,0x44,0x45,0x46,
    0x47,0x48,0x49,0x4a,0x4b,0x4c,0x4d,0x4e,
    0x4f,0x50,0x51,0x52,0x53,0x54,0x55,0x56,
    0x57,0x58,0x59,0x5a,0x30,0x31,0x32,0x33,
    0x34,0x35,0x36,0x37,0x38,0x39,0x20,0x21
};

#define SHA_ITERATIONS 500

void bench_sha1(void)
{
    SHA_INFO sha_info;
    int i;

    BENCH_START("SHA-1");
    for (i = 0; i < SHA_ITERATIONS; i++) {
        sha_init(&sha_info);
        sha_update(&sha_info, sha_test_data, sizeof(sha_test_data));
        sha_final(&sha_info);
    }
    BENCH_END("SHA-1");
    xprintf("  [SHA-1] digest: ");
    for (i = 0; i < 5; i++)
        xprintf("%08lx", sha_info.digest[i]);
    xprintf("\r\n");
}
