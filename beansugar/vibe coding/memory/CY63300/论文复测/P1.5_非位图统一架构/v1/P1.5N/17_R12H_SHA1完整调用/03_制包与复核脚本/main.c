/* Fixed 32 KiB assay. Byte stream in memory, including original FW05 word order.
 * Logical SHA-1 input is identical across implementations. No MMIO in timer. */
#include <stdint.h>
typedef uint32_t word;
typedef unsigned char byte;
typedef struct {word h[5],lo,hi,data[16];} Context;
#define NI __attribute__((noinline,noclone))
#define PTR(addr) ((volatile word *)(uintptr_t)(addr))
static inline word now(void){word n;__asm__ volatile("rdcycle %0":"=r"(n)::"memory");return n;}
static inline word loadBE(const byte *b){
 return (word)b[0]<<24 | (word)b[1]<<16 | (word)b[2]<<8 | (word)b[3];
}
#if VARIANT==1
/*AUTHOR_TRANSFORM*/
#else
extern void transform(word *h,const word *block);
#endif
static NI void init(Context *c){
 c->h[0]=0x67452301;c->h[1]=0xefcdab89;c->h[2]=0x98badcfe;c->h[3]=0x10325476;c->h[4]=0xc3d2e1f0;
 c->lo=0;c->hi=0;
}
static NI void update(Context *c,const word *p,word len){
 /* Fixed-length benchmark: input always consists of whole blocks. */
 c->lo=len*8;c->hi=len>>29;
 for(word b=0;b<len/64;b++,p+=16){
#if VARIANT<=3
 #if VARIANT==3
 #pragma GCC unroll 16
 #endif
 for(word i=0;i<16;i++)c->data[i]=p[i];
 transform(c->h,c->data);
#else
 transform(c->h,p);
#endif
 }
}
static NI void final(Context *c, word *digest){
 /* One tail block when len % 64 == 0. */
 c->data[0]=0x80u;
 for(int i=1;i<14;i++)c->data[i]=0;
 c->data[14]=__builtin_bswap32(c->hi);
 c->data[15]=__builtin_bswap32(c->lo);
 transform(c->h,c->data);
 for(int i=0;i<5;i++)digest[i]=__builtin_bswap32(c->h[i]);
}
int main(void){
 word *input=(word*)0x20004000u;
 word x=0x12345678;
 for(word i=0;i<8192;i++){
  x+=0x01020304;
  input[i]=__builtin_bswap32(x^0x55aa33cc);
 }
 volatile word *out=PTR(0x2000f000);
 Context c;
 word total=0, digest[5];
 for(word r=0;r<ROUNDS;r++){
  word a=now();init(&c);
  word b=now();update(&c,input,32768);
  word d=now();final(&c,digest);
  word e=now();
  volatile word *trace=PTR(0x20000000)+r*9;
  trace[0]=a;trace[1]=b;trace[2]=d;trace[3]=e;
  for(int i=0;i<5;i++)trace[4+i]=digest[i];
  total+=e-a;
 }
 out[2]=32768;out[3]=ROUNDS;out[4]=ROUNDS;out[5]=VARIANT;
 out[8]=total;out[12]=0x3ff4;
 for(word i=0;i<5;i++)PTR(0x2000f100)[i]=c.h[i];
 out[15]=out[0]=0x48313206;
 return 0;
}
