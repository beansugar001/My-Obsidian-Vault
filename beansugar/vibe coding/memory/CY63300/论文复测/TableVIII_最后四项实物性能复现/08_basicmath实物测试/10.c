#include "common.h"

/* MiBench Basicmath (pure RV32IM integer/Q16.16 fixed-point, zero soft-float, zero sb/sh):
 * 1) Exact integer square root (isqrt)
 * 2) Q16.16 deg<->rad conversion
 * 3) Newton-Raphson cubic root solver for x^3 + a*x^2 + b*x + c = 0 (integer roots verified)
 */
static uint32_t bm_isqrt(uint32_t n)
{
    uint32_t res = 0u;
    uint32_t bit = 1u << 30;
    while (bit > n) bit >>= 2;
    while (bit != 0u) {
        if (n >= res + bit) {
            n -= res + bit;
            res = (res >> 1) + bit;
        } else {
            res >>= 1;
        }
        bit >>= 2;
    }
    return res;
}

/* Solve x^3 + a*x^2 + b*x + c = 0 in Q8 fixed-point via Newton iterations */
static int32_t bm_cubic_root_q8(int32_t a, int32_t b, int32_t c, int32_t x0_q8)
{
    int32_t x = x0_q8;
    int32_t iter;
    for (iter = 0; iter < 12; ++iter) {
        /* f(x) in Q8: ((x*x)>>8)*x>>8 + a*((x*x)>>8) + b*x + (c<<8) */
        int32_t x2 = ((int32_t)x * (int32_t)x) >> 8;
        int32_t f  = ((x2 * (int32_t)x) >> 8) + (int32_t)a * x2 + (int32_t)b * (int32_t)x + ((int32_t)c * 256);
        int32_t df = 3 * x2 + 2 * (int32_t)a * (int32_t)x + ((int32_t)b << 8);
        if (df == 0) break;
        int32_t step = (int32_t)((f * 256) / df);
        x -= step;
        if (step == 0) break;
    }
    return x;
}


int main(void){ctrl(1);
for(unsigned r=0;r<20;r++){
   uint32_t t=tick();
   for(unsigned i=0;i<10000;i++){
    uint32_t n=r*10000+i;
    for(unsigned j=0;j<6;j++){uint32_t x=(n*37+j)&65535u,y=bm_isqrt(x);mix(y);if(y*y>x||(y+1)*(y+1)<=x)ok=0;}
    for(unsigned j=0;j<3;j++){uint32_t deg=(n+j)%360;uint32_t rad=deg*1144u;mix(rad);if(rad>411000)ok=0;}
    int32_t root=bm_cubic_root_q8(-3,1,-3,(4+(n&1))*256);mix(root);if(root<767||root>769)ok=0;
   }cycles+=tick()-t;
  }
return finish();}
