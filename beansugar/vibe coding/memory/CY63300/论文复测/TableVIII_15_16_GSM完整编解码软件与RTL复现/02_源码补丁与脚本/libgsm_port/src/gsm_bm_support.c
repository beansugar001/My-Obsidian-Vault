#include "private.h"
#include "gsm.h"

void *gsm_bm_memcpy(void *dst, const void *src, size_t n)
{
    unsigned char *d = (unsigned char *)dst;
    const unsigned char *s = (const unsigned char *)src;
    size_t i;
    for (i = 0; i < n; ++i) d[i] = s[i];
    return dst;
}

void *gsm_bm_memset(void *dst, int c, size_t n)
{
    unsigned char *d = (unsigned char *)dst;
    size_t i;
    for (i = 0; i < n; ++i) d[i] = (unsigned char)c;
    return dst;
}

void gsm_state_init(struct gsm_state *S)
{
    gsm_bm_memset(S, 0, sizeof(*S));
    S->nrp = 40;
}
