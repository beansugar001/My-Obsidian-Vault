#ifndef ADPCM_COMMON_H
#define ADPCM_COMMON_H

#include <stdint.h>

/* Standard IMA-ADPCM 4-bit codec (word-only int32_t arrays, zero sb/sh) */
static const int32_t IMA_INDEX_TABLE[16] = {
    -1, -1, -1, -1, 2, 4, 6, 8,
    -1, -1, -1, -1, 2, 4, 6, 8
};

static const int32_t IMA_STEP_TABLE[89] = {
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17,
    19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
    50, 55, 60, 66, 73, 80, 88, 97, 107, 118,
    130, 143, 157, 173, 190, 209, 230, 253, 279, 307,
    337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
    876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066,
    2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358,
    5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899,
    15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767
};

typedef struct {
    int32_t valprev;
    int32_t index;
} adpcm_state_t;

static void adpcm_encode(const int32_t *in_pcm, uint32_t *out_nibbles, uint32_t len, adpcm_state_t *st)
{
    int32_t valpred = st->valprev;
    int32_t index = st->index;
    int32_t step = IMA_STEP_TABLE[index];
    uint32_t i;

    for (i = 0; i < len; ++i) {
        int32_t diff = in_pcm[i] - valpred;
        int32_t sign = (diff < 0) ? 8 : 0;
        if (sign) diff = -diff;

        int32_t delta = 0;
        int32_t vpdiff = step >> 3;
        if (diff >= step) { delta = 4; diff -= step; vpdiff += step; }
        step >>= 1;
        if (diff >= step) { delta |= 2; diff -= step; vpdiff += step; }
        step >>= 1;
        if (diff >= step) { delta |= 1; vpdiff += step; }

        if (sign) valpred -= vpdiff; else valpred += vpdiff;
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;

        delta |= sign;
        index += IMA_INDEX_TABLE[delta];
        if (index < 0) index = 0;
        else if (index > 88) index = 88;
        step = IMA_STEP_TABLE[index];

        out_nibbles[i] = (uint32_t)(delta & 0xF);
    }
    st->valprev = valpred;
    st->index = index;
}

static void adpcm_decode(const uint32_t *in_nibbles, int32_t *out_pcm, uint32_t len, adpcm_state_t *st)
{
    int32_t valpred = st->valprev;
    int32_t index = st->index;
    int32_t step = IMA_STEP_TABLE[index];
    uint32_t i;

    for (i = 0; i < len; ++i) {
        int32_t delta = (int32_t)(in_nibbles[i] & 0xFu);
        int32_t sign = delta & 8;
        int32_t vpdiff = step >> 3;
        if (delta & 4) vpdiff += step;
        if (delta & 2) vpdiff += step >> 1;
        if (delta & 1) vpdiff += step >> 2;

        if (sign) valpred -= vpdiff; else valpred += vpdiff;
        if (valpred > 32767) valpred = 32767;
        else if (valpred < -32768) valpred = -32768;

        index += IMA_INDEX_TABLE[delta];
        if (index < 0) index = 0;
        else if (index > 88) index = 88;
        step = IMA_STEP_TABLE[index];

        out_pcm[i] = valpred;
    }
    st->valprev = valpred;
    st->index = index;
}

#endif
