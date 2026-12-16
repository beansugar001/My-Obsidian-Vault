#include <stdint.h>

#define MMIO_CTRL   (*(volatile uint32_t *)0x30000000u)
#define MMIO_RESULT (*(volatile uint32_t *)0x30000004u)
#define MMIO_EXTRA  (*(volatile uint32_t *)0x30000008u)

#ifndef WORKLOAD
#define WORKLOAD 0
#endif

static inline uint32_t rdcycle(void) {
    uint32_t c;
    asm volatile ("csrr %0, 0xC00" : "=r"(c));
    return c;
}

#if WORKLOAD == 0
/* Standard IEEE 802.3 CRC32 (self-check "123456789" -> 0xCBF43926 + 256-byte stream) */
static uint32_t crc32_calc(const uint8_t *buf, uint32_t len) {
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < len; i++) {
        crc ^= (uint32_t)buf[i];
        for (int b = 0; b < 8; b++) {
            uint32_t mask = -(crc & 1u);
            crc = (crc >> 1) ^ (0xEDB88320u & mask);
        }
    }
    return ~crc;
}

int main(void) {
    static const uint8_t vec[9] = {'1','2','3','4','5','6','7','8','9'};
    static uint8_t data[256];
    for (uint32_t i = 0; i < 256u; i++) data[i] = (uint8_t)((i * 37u + 13u) & 0xFFu);
    MMIO_CTRL = 1u; /* start measured window */
    uint32_t c0 = rdcycle();
    uint32_t chk1 = crc32_calc(vec, 9u);
    uint32_t chk2 = 0;
    for (int rep = 0; rep < 4; rep++) chk2 ^= crc32_calc(data, 256u);
    uint32_t c1 = rdcycle();
    MMIO_CTRL = 2u; /* end measured window */
    MMIO_RESULT = chk1;
    MMIO_EXTRA  = c1 - c0;
    MMIO_CTRL   = (chk1 == 0xCBF43926u && chk2 == 0u) ? 0x10u : 0xDEADu;
    return 0;
}

#elif WORKLOAD == 1
/* Standard FIPS-197 AES-128 ECB Encryption (key=2b7e1516..., pt=3243f6a8... -> ct=3925841d02dc09fbdc118597196a0b32) */
static const uint8_t sbox[256] = {
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16
};
static const uint8_t rcon[10] = {0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36};
static inline uint8_t xtime(uint8_t x) { return (uint8_t)((x << 1) ^ ((x & 0x80u) ? 0x1bu : 0u)); }

static void aes_key_exp(const uint8_t key[16], uint8_t rk[176]) {
    for (int i = 0; i < 16; i++) rk[i] = key[i];
    for (int i = 4; i < 44; i++) {
        uint8_t t0 = rk[(i-1)*4+0], t1 = rk[(i-1)*4+1], t2 = rk[(i-1)*4+2], t3 = rk[(i-1)*4+3];
        if ((i & 3) == 0) {
            uint8_t tmp = sbox[t0];
            t0 = sbox[t1] ^ rcon[(i >> 2) - 1]; t1 = sbox[t2]; t2 = sbox[t3]; t3 = tmp;
        }
        rk[i*4+0] = rk[(i-4)*4+0] ^ t0; rk[i*4+1] = rk[(i-4)*4+1] ^ t1;
        rk[i*4+2] = rk[(i-4)*4+2] ^ t2; rk[i*4+3] = rk[(i-4)*4+3] ^ t3;
    }
}

static void aes_enc_block(const uint8_t rk[176], uint8_t st[16]) {
    for (int i = 0; i < 16; i++) st[i] ^= rk[i];
    for (int r = 1; r <= 10; r++) {
        uint8_t t[16];
        for (int i = 0; i < 16; i++) t[i] = sbox[st[i]];
        st[0]=t[0]; st[4]=t[4]; st[8]=t[8];   st[12]=t[12];
        st[1]=t[5]; st[5]=t[9]; st[9]=t[13];  st[13]=t[1];
        st[2]=t[10];st[6]=t[14];st[10]=t[2];  st[14]=t[6];
        st[3]=t[15];st[7]=t[3]; st[11]=t[7];  st[15]=t[11];
        if (r < 10) {
            for (int c = 0; c < 4; c++) {
                uint8_t a0=st[c*4], a1=st[c*4+1], a2=st[c*4+2], a3=st[c*4+3];
                uint8_t xr = a0 ^ a1 ^ a2 ^ a3;
                st[c*4+0] = a0 ^ xr ^ xtime(a0 ^ a1);
                st[c*4+1] = a1 ^ xr ^ xtime(a1 ^ a2);
                st[c*4+2] = a2 ^ xr ^ xtime(a2 ^ a3);
                st[c*4+3] = a3 ^ xr ^ xtime(a3 ^ a0);
            }
        }
        for (int i = 0; i < 16; i++) st[i] ^= rk[r*16 + i];
    }
}

int main(void) {
    static const uint8_t key[16] = {0x2b,0x7e,0x15,0x16,0x28,0xae,0xd2,0xa6,0xab,0xf7,0x15,0x88,0x09,0xcf,0x4f,0x3c};
    static const uint8_t pt[16]  = {0x32,0x43,0xf6,0xa8,0x88,0x5a,0x30,0x8d,0x31,0x31,0x98,0xa2,0xe0,0x37,0x07,0x34};
    static const uint8_t exp[16] = {0x39,0x25,0x84,0x1d,0x02,0xdc,0x09,0xfb,0xdc,0x11,0x85,0x97,0x19,0x6a,0x0b,0x32};
    uint8_t rk[176], st[16];
    MMIO_CTRL = 1u;
    uint32_t c0 = rdcycle();
    aes_key_exp(key, rk);
    uint32_t ok = 1u;
    for (int rep = 0; rep < 8; rep++) {
        for (int i = 0; i < 16; i++) st[i] = pt[i];
        aes_enc_block(rk, st);
        for (int i = 0; i < 16; i++) if (st[i] != exp[i]) ok = 0u;
    }
    uint32_t c1 = rdcycle();
    MMIO_CTRL = 2u;
    uint32_t w0 = ((uint32_t)st[0] << 24) | ((uint32_t)st[1] << 16) | ((uint32_t)st[2] << 8) | st[3];
    MMIO_RESULT = w0;
    MMIO_EXTRA  = c1 - c0;
    MMIO_CTRL   = ok ? 0x10u : 0xDEADu;
    return 0;
}

#elif WORKLOAD == 2
/* HAT Allocation/Free + Checked Heap R/W (same 64-byte pool & verified sum across BASE and SEHTAG) */
#ifdef FW_BASE
static uint32_t used[8];
static uint32_t hint = 0;
static uint32_t sw_alloc(void) {
    for (uint32_t k = 0; k < 256u; k++) {
        uint32_t idx = (hint + k) & 255u;
        if ((used[idx >> 5] & (1u << (idx & 31u))) == 0u) {
            used[idx >> 5] |= (1u << (idx & 31u));
            hint = (idx + 1u) & 255u;
            return 0x20000000u + (idx << 6);
        }
    }
    return 0u;
}
static void sw_free(uint32_t p) {
    uint32_t idx = (p - 0x20000000u) >> 6;
    used[idx >> 5] &= ~(1u << (idx & 31u));
}
#endif

int main(void) {
    uint32_t sum = 0, expect = 0;
    MMIO_CTRL = 1u;
    uint32_t c0 = rdcycle();
    for (uint32_t i = 0; i < 32u; i++) {
        uint32_t a = 0x1000u + i * 7u;
        uint32_t b = 0x2000u + i * 13u;
        expect += (a + b) ^ (a << 1);
#ifdef FW_BASE
        volatile uint32_t *p = (volatile uint32_t *)sw_alloc();
        p[0] = a; p[1] = b; p[2] = a << 1;
        uint32_t r0 = p[0], r1 = p[1], r2 = p[2];
        sum += (r0 + r1) ^ r2;
        sw_free((uint32_t)p);
#else
        uint32_t res;
        asm volatile (
            "li t4, 64\n\t li t5, 5\n\t"
            ".insn r 0x0b, 1, 0, s2, t4, t5\n\t"
            "sw %1, 0(s2)\n\t sw %2, 4(s2)\n\t slli t4, %1, 1\n\t sw t4, 8(s2)\n\t"
            "lw t4, 0(s2)\n\t lw t5, 4(s2)\n\t add %0, t4, t5\n\t"
            "lw t4, 8(s2)\n\t xor %0, %0, t4\n\t"
            ".insn r 0x0b, 2, 0, x0, s2, x0\n\t"
            : "=&r"(res) : "r"(a), "r"(b) : "s2","t4","t5","memory"
        );
        sum += res;
#endif
    }
    uint32_t c1 = rdcycle();
    MMIO_CTRL = 2u;
    MMIO_RESULT = sum;
    MMIO_EXTRA  = c1 - c0;
    MMIO_CTRL   = (sum == expect) ? 0x10u : 0xDEADu;
    return 0;
}

#elif WORKLOAD == 3
/* MetaCache Hit (4 objects) + Miss (10 objects) mixed checked heap workload */
#ifdef FW_BASE
static uint32_t sw_base_addrs[10] = {
    0x20000000u, 0x20000040u, 0x20000080u, 0x200000C0u, 0x20000100u,
    0x20000140u, 0x20000180u, 0x200001C0u, 0x20000200u, 0x20000240u
};
#endif

int main(void) {
    uint32_t acc = 0;
    MMIO_CTRL = 1u;
    uint32_t c0 = rdcycle();
#ifdef FW_BASE
    for (uint32_t i = 0; i < 10u; i++) *(volatile uint32_t *)sw_base_addrs[i] = i + 1u;
    for (uint32_t r = 0; r < 64u; r++) {
        /* 4-object hit phase */
        for (uint32_t i = 0; i < 4u; i++) acc += *(volatile uint32_t *)sw_base_addrs[i];
        /* 10-object miss phase */
        for (uint32_t i = 0; i < 10u; i++) acc += *(volatile uint32_t *)sw_base_addrs[i];
    }
#else
    register uint32_t p0 asm("s2"), p1 asm("s3"), p2 asm("s4"), p3 asm("s5"), p4 asm("s6");
    register uint32_t p5 asm("s7"), p6 asm("s8"), p7 asm("s9"), p8 asm("s10"), p9 asm("s11");
    asm volatile (
        "li t4, 64\n\t li t5, 5\n\t"
        ".insn r 0x0b, 1, 0, %0, t4, t5\n\t .insn r 0x0b, 1, 0, %1, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %2, t4, t5\n\t .insn r 0x0b, 1, 0, %3, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %4, t4, t5\n\t .insn r 0x0b, 1, 0, %5, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %6, t4, t5\n\t .insn r 0x0b, 1, 0, %7, t4, t5\n\t"
        ".insn r 0x0b, 1, 0, %8, t4, t5\n\t .insn r 0x0b, 1, 0, %9, t4, t5\n\t"
        "li t4, 1\n\t sw t4,0(%0)\n\t li t4, 2\n\t sw t4,0(%1)\n\t"
        "li t4, 3\n\t sw t4,0(%2)\n\t li t4, 4\n\t sw t4,0(%3)\n\t"
        "li t4, 5\n\t sw t4,0(%4)\n\t li t4, 6\n\t sw t4,0(%5)\n\t"
        "li t4, 7\n\t sw t4,0(%6)\n\t li t4, 8\n\t sw t4,0(%7)\n\t"
        "li t4, 9\n\t sw t4,0(%8)\n\t li t4, 10\n\t sw t4,0(%9)\n\t"
        : "=r"(p0),"=r"(p1),"=r"(p2),"=r"(p3),"=r"(p4),"=r"(p5),"=r"(p6),"=r"(p7),"=r"(p8),"=r"(p9)
        :: "t4","t5","memory"
    );
    for (uint32_t r = 0; r < 64u; r++) {
        uint32_t t;
        asm volatile (
            "lw t4,0(%1)\n\t lw t5,0(%2)\n\t add %0,t4,t5\n\t"
            "lw t4,0(%3)\n\t lw t5,0(%4)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%1)\n\t lw t5,0(%2)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%3)\n\t lw t5,0(%4)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%5)\n\t lw t5,0(%6)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%7)\n\t lw t5,0(%8)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            "lw t4,0(%9)\n\t lw t5,0(%10)\n\t add %0,%0,t4\n\t add %0,%0,t5\n\t"
            : "=&r"(t)
            : "r"(p0),"r"(p1),"r"(p2),"r"(p3),"r"(p4),"r"(p5),"r"(p6),"r"(p7),"r"(p8),"r"(p9)
            : "t4","t5","memory"
        );
        acc += t;
    }
    asm volatile (
        ".insn r 0x0b, 2, 0, x0, %0, x0\n\t .insn r 0x0b, 2, 0, x0, %1, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %2, x0\n\t .insn r 0x0b, 2, 0, x0, %3, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %4, x0\n\t .insn r 0x0b, 2, 0, x0, %5, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %6, x0\n\t .insn r 0x0b, 2, 0, x0, %7, x0\n\t"
        ".insn r 0x0b, 2, 0, x0, %8, x0\n\t .insn r 0x0b, 2, 0, x0, %9, x0\n\t"
        :: "r"(p0),"r"(p1),"r"(p2),"r"(p3),"r"(p4),"r"(p5),"r"(p6),"r"(p7),"r"(p8),"r"(p9)
        : "memory"
    );
#endif
    uint32_t c1 = rdcycle();
    MMIO_CTRL = 2u;
    MMIO_RESULT = acc;
    MMIO_EXTRA  = c1 - c0;
    MMIO_CTRL   = (acc == 64u * (10u + 55u)) ? 0x10u : 0xDEADu;
    return 0;
}
#endif
