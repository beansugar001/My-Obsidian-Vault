
#include <stdint.h>

static const int32_t STEP_TBL[89] = {
    7,8,9,10,11,12,13,14,16,17,19,21,23,25,28,31,34,37,41,45,
    50,55,60,66,73,80,88,97,107,118,130,143,157,173,190,209,230,253,279,307,
    337,371,408,449,494,544,598,658,724,796,876,963,1060,1166,1282,1411,1552,1707,1878,2066,
    2272,2499,2749,3024,3327,3660,4026,4428,4871,5358,5894,6484,7132,7845,8630,9493,10442,11487,12635,13899,
    15289,16818,18500,20350,22385,24623,27086,29794,32767
};
static const int32_t IDX_TBL[16] = { -1,-1,-1,-1,2,4,6,8,-1,-1,-1,-1,2,4,6,8 };

static inline uint32_t rdcycle(void) {
    uint32_t v;
    asm volatile("rdcycle %0" : "=r"(v));
    return v;
}

#define N_SAMP 256u
static volatile uint32_t *const MB = (volatile uint32_t *)0x2000F000u;
static volatile uint32_t *const EX = (volatile uint32_t *)0x2000F100u;
static int32_t  g_pcm_w[N_SAMP];
static uint32_t g_nib_w[N_SAMP];
static int32_t  g_rec_w[N_SAMP];
static uint32_t g_pcm_p[N_SAMP / 2];
static uint32_t g_nib_p[N_SAMP / 8];
static uint32_t g_rec_p[N_SAMP / 2];

__attribute__((noinline))
static uint32_t enc_std_c(const int32_t *in_p, uint32_t *out_n, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    for (uint32_t i = 0; i < n; ++i) {
        int32_t diff = in_p[i] - valpred;
        int32_t sign = (diff < 0) ? 8 : 0;
        if (sign) diff = -diff;
        int32_t delta = 0, vpdiff = step >> 3;
        if (diff >= step) { delta = 4; diff -= step; vpdiff += step; }
        step >>= 1;
        if (diff >= step) { delta |= 2; diff -= step; vpdiff += step; }
        step >>= 1;
        if (diff >= step) { delta |= 1; vpdiff += step; }
        valpred = sign ? (valpred - vpdiff) : (valpred + vpdiff);
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;
        delta |= sign;
        index += IDX_TBL[delta];
        if (index < 0) index = 0; else if (index > 88) index = 88;
        step = STEP_TBL[index];
        out_n[i] = (uint32_t)delta;
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

__attribute__((noinline))
static uint32_t dec_std_c(const uint32_t *in_n, int32_t *out_p, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    for (uint32_t i = 0; i < n; ++i) {
        int32_t delta = (int32_t)(in_n[i] & 0xFu);
        int32_t sign = delta & 8;
        int32_t vpdiff = step >> 3;
        if (delta & 4) vpdiff += step;
        if (delta & 2) vpdiff += step >> 1;
        if (delta & 1) vpdiff += step >> 2;
        valpred = sign ? (valpred - vpdiff) : (valpred + vpdiff);
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;
        index += IDX_TBL[delta];
        if (index < 0) index = 0; else if (index > 88) index = 88;
        step = STEP_TBL[index];
        out_p[i] = valpred;
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

__attribute__((noinline))
static uint32_t enc_packed_c(const uint32_t *in_p, uint32_t *out_p, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    uint32_t acc = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t pw = in_p[i >> 1];
        int32_t samp = (i & 1u) ? ((int32_t)pw >> 16) : ((int32_t)(pw << 16) >> 16);
        int32_t diff = samp - valpred;
        int32_t sign = (diff < 0) ? 8 : 0;
        if (sign) diff = -diff;
        int32_t delta = sign, vpdiff = step >> 3;
        if (diff >= step) { delta |= 4; diff -= step; vpdiff += step; }
        int32_t sh = step >> 1;
        if (diff >= sh) { delta |= 2; diff -= sh; vpdiff += sh; }
        int32_t sq = step >> 2;
        if (diff >= sq) { delta |= 1; vpdiff += sq; }
        valpred = sign ? (valpred - vpdiff) : (valpred + vpdiff);
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;
        index += IDX_TBL[delta];
        if (index < 0) index = 0; else if (index > 88) index = 88;
        step = STEP_TBL[index];
        uint32_t bidx = (i >> 1) & 3u;
        uint32_t shift = (bidx << 3) + ((i & 1u) ? 0u : 4u);
        acc |= ((uint32_t)(delta & 0xF) << shift);
        if ((i & 7u) == 7u) { out_p[i >> 3] = acc; acc = 0; }
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

__attribute__((noinline))
static uint32_t dec_packed_c(const uint32_t *in_p, uint32_t *out_p, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    uint32_t pair = 0;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t nw = in_p[i >> 3];
        uint32_t bidx = (i >> 1) & 3u;
        uint32_t shift = (bidx << 3) + ((i & 1u) ? 0u : 4u);
        int32_t delta = (int32_t)((nw >> shift) & 0xFu);
        int32_t sign = delta & 8;
        int32_t vpdiff = step >> 3;
        if (delta & 4) vpdiff += step;
        if (delta & 2) vpdiff += step >> 1;
        if (delta & 1) vpdiff += step >> 2;
        valpred = sign ? (valpred - vpdiff) : (valpred + vpdiff);
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;
        index += IDX_TBL[delta];
        if (index < 0) index = 0; else if (index > 88) index = 88;
        step = STEP_TBL[index];
        if ((i & 1u) == 0u) pair = (uint32_t)(valpred & 0xFFFF);
        else out_p[i >> 1] = pair | ((uint32_t)(valpred & 0xFFFF) << 16);
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

#define ONE_DEC_STEP(DELTA_EXPR, DST_VAR) do { \
    int32_t _d = (DELTA_EXPR); \
    int32_t _v = step >> 3; \
    if (_d & 4) _v += step; \
    if (_d & 2) _v += step >> 1; \
    if (_d & 1) _v += step >> 2; \
    valpred = (_d & 8) ? (valpred - _v) : (valpred + _v); \
    if (valpred > 32767) valpred = 32767; \
    else if (valpred < -32768) valpred = -32768; \
    index += IDX_TBL[_d]; \
    if (index < 0) index = 0; else if (index > 88) index = 88; \
    step = STEP_TBL[index]; \
    DST_VAR = valpred; \
} while (0)

__attribute__((noinline))
static uint32_t dec_unroll2_c(const uint32_t *in_p, uint32_t *out_p, uint32_t n) {
    int32_t valpred = 0, index = 0, step = STEP_TBL[0];
    for (uint32_t i = 0; i < n; i += 2) {
        uint32_t nw = in_p[i >> 3];
        uint32_t sh = ((i >> 1) & 3u) << 3;
        uint32_t bytev = (nw >> sh) & 0xFFu;
        int32_t s0, s1;
        ONE_DEC_STEP((int32_t)(bytev >> 4), s0);
        ONE_DEC_STEP((int32_t)(bytev & 0xFu), s1);
        out_p[i >> 1] = (uint32_t)(s0 & 0xFFFF) | ((uint32_t)(s1 & 0xFFFF) << 16);
    }
    return ((uint32_t)(valpred & 0xFFFF) << 16) | (uint32_t)index;
}

int main(void) {
    /* Input PCM pre-loaded at 0x20008000 (int32_t[256]) by host test harness, or default speech_tri */
    volatile int32_t *ext_pcm = (volatile int32_t *)0x20008000u;
    uint32_t use_ext = MB[15];
    for (uint32_t i = 0; i < N_SAMP; ++i) {
        int32_t s;
        if (use_ext == 0x57415645u) {
            s = ext_pcm[i];
        } else {
            int32_t ph1 = (int32_t)(i & 63u);
            int32_t t1 = (ph1 < 16) ? ph1 : ((ph1 < 48) ? (32 - ph1) : (ph1 - 64));
            int32_t ph2 = (int32_t)(i & 255u);
            int32_t t2 = (ph2 < 64) ? ph2 : ((ph2 < 192) ? (128 - ph2) : (ph2 - 256));
            s = t1 * 300 + t2 * 96;
        }
        g_pcm_w[i] = s;
    }
    for (uint32_t i = 0; i < N_SAMP; i += 2) {
        g_pcm_p[i >> 1] = ((uint32_t)(g_pcm_w[i] & 0xFFFF)) | ((uint32_t)(g_pcm_w[i + 1] & 0xFFFF) << 16);
    }

    uint32_t t0, t1, r0, r1, r2, r3, r4;
    t0 = rdcycle(); r0 = enc_std_c(g_pcm_w, g_nib_w, N_SAMP); t1 = rdcycle(); EX[0] = t1 - t0; EX[1] = r0;
    t0 = rdcycle(); r1 = dec_std_c(g_nib_w, g_rec_w, N_SAMP); t1 = rdcycle(); EX[2] = t1 - t0; EX[3] = r1;
    t0 = rdcycle(); r2 = enc_packed_c(g_pcm_p, g_nib_p, N_SAMP); t1 = rdcycle(); EX[4] = t1 - t0; EX[5] = r2;
    t0 = rdcycle(); r3 = dec_packed_c(g_nib_p, g_rec_p, N_SAMP); t1 = rdcycle(); EX[6] = t1 - t0; EX[7] = r3;
    t0 = rdcycle(); r4 = dec_unroll2_c(g_nib_p, g_rec_p, N_SAMP); t1 = rdcycle(); EX[8] = t1 - t0; EX[9] = r4;

    MB[0] = 0x4144504Fu;
    MB[1] = (r0 == r1 && r0 == r2 && r2 == r3 && r3 == r4) ? 1u : 0u;
    MB[11] = 4u;
    return 0;
}
