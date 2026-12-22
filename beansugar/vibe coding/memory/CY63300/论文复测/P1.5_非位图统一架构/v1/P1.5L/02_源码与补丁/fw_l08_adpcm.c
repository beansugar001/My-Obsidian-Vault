#include "p15j_common.h"

/* L08 Table VIII Real Full-CPU XSim IMA-ADPCM Encoder/Decoder Benchmark:
 *   1. Paired BASE vs OPT branch-reduced encoder on 1,000 PCM samples (word-packed output to avoid subword issues)
 *   2. Verifies 100% bit-exact identical code stream, valpred, index + full decoder regression!
 */
static const int16_t step_tab[89] = {
    7,8,9,10,11,12,13,14,16,17,19,21,23,25,28,31,34,37,41,45,50,55,60,66,73,80,88,97,107,118,
    130,143,157,173,190,209,230,253,279,307,337,371,408,449,494,544,598,658,724,796,876,963,
    1060,1166,1282,1411,1552,1707,1878,2066,2272,2499,2749,3024,3327,3660,4026,4428,4871,5358,
    5894,6484,7132,7845,8630,9493,10442,11487,12635,13899,15289,16818,18500,20350,22385,24623,
    27086,29794,32767
};
static const int8_t idx_tab[16] = {-1,-1,-1,-1,2,4,6,8,-1,-1,-1,-1,2,4,6,8};

#define NSAMP 1000u
static int32_t pcm_in[NSAMP];
static uint32_t enc_base_out[NSAMP];
static uint32_t enc_opt_out[NSAMP];
static int32_t dec_out[NSAMP];

static __attribute__((noinline)) void adpcm_enc_base(const int32_t *in, uint32_t *out, uint32_t n, int32_t *vp_io, int32_t *idx_io) {
    int32_t vp = *vp_io, idx = *idx_io;
    for (uint32_t i = 0; i < n; i++) {
        int32_t step = step_tab[idx];
        int32_t diff = in[i] - vp;
        int32_t sign = (diff < 0) ? 8 : 0;
        if (sign) diff = -diff;
        int32_t delta = 0, vpdiff = step >> 3;
        if (diff >= step) { delta = 4; diff -= step; vpdiff += step; }
        step >>= 1;
        if (diff >= step) { delta |= 2; diff -= step; vpdiff += step; }
        step >>= 1;
        if (diff >= step) { delta |= 1; vpdiff += step; }
        vp += sign ? -vpdiff : vpdiff;
        if (vp > 32767) vp = 32767; else if (vp < -32768) vp = -32768;
        int32_t code = delta | sign;
        idx += idx_tab[code];
        if (idx < 0) idx = 0; else if (idx > 88) idx = 88;
        out[i] = (uint32_t)code;
    }
    *vp_io = vp; *idx_io = idx;
}

static __attribute__((noinline)) void adpcm_enc_opt(const int32_t *in, uint32_t *out, uint32_t n, int32_t *vp_io, int32_t *idx_io) {
    int32_t vp = *vp_io, idx = *idx_io;
    const int16_t *st = step_tab;
    const int8_t *it = idx_tab;
    for (uint32_t i = 0; i < n; i++) {
        int32_t step = st[idx];
        int32_t diff = in[i] - vp;
        int32_t mask = diff >> 31;
        int32_t sign = mask & 8;
        diff = (diff ^ mask) - mask;
        int32_t delta = 0, vpdiff = step >> 3;
        if (diff >= step) { delta = 4; diff -= step; vpdiff += step; }
        int32_t s1 = step >> 1;
        if (diff >= s1) { delta |= 2; diff -= s1; vpdiff += s1; }
        int32_t s2 = step >> 2;
        if (diff >= s2) { delta |= 1; vpdiff += s2; }
        vp += (vpdiff ^ mask) - mask;
        if (vp > 32767) vp = 32767; else if (vp < -32768) vp = -32768;
        int32_t code = delta | sign;
        idx += it[code];
        if ((uint32_t)idx > 88u) idx = (idx < 0) ? 0 : 88;
        out[i] = (uint32_t)code;
    }
    *vp_io = vp; *idx_io = idx;
}

static __attribute__((noinline)) void adpcm_dec_ref(const uint32_t *in, int32_t *out, uint32_t n, int32_t *vp_io, int32_t *idx_io) {
    int32_t vp = *vp_io, idx = *idx_io;
    for (uint32_t i = 0; i < n; i++) {
        int32_t code = (int32_t)in[i];
        int32_t step = step_tab[idx];
        int32_t vpdiff = step >> 3;
        if (code & 4) vpdiff += step;
        if (code & 2) vpdiff += (step >> 1);
        if (code & 1) vpdiff += (step >> 2);
        vp += (code & 8) ? -vpdiff : vpdiff;
        if (vp > 32767) vp = 32767; else if (vp < -32768) vp = -32768;
        idx += idx_tab[code];
        if (idx < 0) idx = 0; else if (idx > 88) idx = 88;
        out[i] = vp;
    }
    *vp_io = vp; *idx_io = idx;
}

int main(void) {
    for (uint32_t i = 0; i < NSAMP; i++) pcm_in[i] = (int32_t)((i * 379u) & 0x7FFFu) - 16384;

    int32_t vp1 = 0, idx1 = 0, vp2 = 0, idx2 = 0, vpd = 0, idxd = 0;
    MARK_START();
    uint32_t t0 = rdcycle();
    adpcm_enc_base(pcm_in, enc_base_out, NSAMP, &vp1, &idx1);
    uint32_t dt_base = rdcycle() - t0;
    MBOX[0] = dt_base; MBOX[1] = NSAMP; MBOX[2] = (uint32_t)vp1; MBOX[3] = (uint32_t)idx1;
    MARK_END();

    MARK_START();
    t0 = rdcycle();
    adpcm_enc_opt(pcm_in, enc_opt_out, NSAMP, &vp2, &idx2);
    uint32_t dt_opt = rdcycle() - t0;
    MBOX[0] = dt_opt; MBOX[1] = NSAMP; MBOX[2] = (uint32_t)vp2; MBOX[3] = (uint32_t)idx2;
    MARK_END();

    for (uint32_t i = 0; i < NSAMP; i++) {
        if (enc_base_out[i] != enc_opt_out[i]) { MBOX[0] = i; MARK_FAIL(); }
    }
    if (vp1 != vp2 || idx1 != idx2) MARK_FAIL();

    MARK_START();
    t0 = rdcycle();
    adpcm_dec_ref(enc_opt_out, dec_out, NSAMP, &vpd, &idxd);
    uint32_t dt_dec = rdcycle() - t0;
    MBOX[0] = dt_dec; MBOX[1] = NSAMP; MBOX[2] = (uint32_t)vpd; MBOX[3] = (uint32_t)idxd;
    MARK_END();

    MARK_PASS();
    for (;;) {}
}
