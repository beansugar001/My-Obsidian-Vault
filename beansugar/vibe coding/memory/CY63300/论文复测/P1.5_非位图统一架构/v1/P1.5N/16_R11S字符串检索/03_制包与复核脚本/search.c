#include "common.h"
/*PUBLIC_CODE*/
#define N 32768
#define PAT 32
static const char word[]="Sphinx of black quartz judge my ";
_Static_assert(sizeof(word)==33,"pattern");
_Static_assert(NUM_PATTERNS==20 && sizeof(search_text)==940,"source");
static uint32_t *const buf=(void*)0x20000000;
static volatile uint32_t *const trace=(void*)0x2000D000;
static volatile uint32_t *const material=(void*)0x2000E000;
static volatile uint32_t *const out=(void*)0x20008000;
typedef struct { volatile uint32_t *dest;unsigned count,prev; } Writer;
static inline void record(Writer *w,unsigned pos){
    if(w->count>=HITS){ok=0;return;}
    if(w->count&1)w->dest[w->count/2]=w->prev|(pos<<16);
    else w->prev=pos&65535u;
    w->count++;
}
static void init(void){
    unsigned i=0;
    for(unsigned j=0;j<N/4;j++){
        unsigned x=0;
        for(unsigned k=0;k<4;k++){
            x|=((unsigned char)search_text[i])<<(8*k);
            if(++i==sizeof(search_text)-1)i=0;
        }
        buf[j]=x;
    }
    for(unsigned j=0;j<PAT;j++)material[j]=word[j];
}
static __attribute__((noinline,noclone)) unsigned search_round(volatile uint32_t *dest){
    Writer w={dest,0,0};
    const char *t=(const char*)buf;
#if VARIANT==4
    for(int j=0;j<NUM_PATTERNS;j++){
        int plen=0;
        while(patterns[j][plen])plen++;
        record(&w,boyer_moore(search_text,sizeof(search_text)-1,patterns[j],plen));
    }
#elif VARIANT==5
    record(&w,boyer_moore(t,N,word,PAT));
#elif VARIANT==6
    int skip[256];
    for(int j=0;j<256;j++)skip[j]=PAT;
    for(int j=0;j<PAT-1;j++)skip[(unsigned char)word[j]]=PAT-1-j;
    for(int k=PAT-1;k<N;){
        int j=PAT-1;
        while(j>=0 && t[k-PAT+1+j]==word[j])j--;
        if(j<0){record(&w,k-PAT+1);k++;}
        else k+=skip[(unsigned char)t[k]];
    }
#elif VARIANT==7
    for(int i=0;i<=N-PAT;i++){
        int j=0;
        while(j<PAT && t[i+j]==word[j])j++;
        if(j==PAT)record(&w,i);
    }
#elif VARIANT==8
    for(int i=0;i<=N-PAT;i++){
        int j=PAT-1;
        while(j>=0 && t[i+j]==word[j])j--;
        if(j<0)record(&w,i);
    }
#elif VARIANT==9
    for(const char *p=t,*end=t+N-PAT;p<=end;p++){
        if(*p!=word[0])continue;
        int j=1;
        while(j<PAT && p[j]==word[j])j++;
        if(j==PAT)record(&w,(unsigned)(p-t));
    }
#elif VARIANT>=10 && VARIANT<=13
    /* Shift-Or: 0 in bit j means pattern[0..j] ends at this byte. */
    uint32_t state=~0u;
#if VARIANT==13
    static uint32_t masks[256];
#else
    uint32_t masks[256];
#endif
#if VARIANT>=12
#define FULL_MATCH(x) __builtin_expect((int32_t)(x)>=0,0)
#else
#define FULL_MATCH(x) ((int32_t)(x)>=0)
#endif
    for(int i=0;i<256;i++)masks[i]=~0u;
    for(int i=0;i<PAT;i++)masks[(unsigned char)word[i]]&=~(1u<<i);
#define STEP(at) do { \
    state=(state<<1)|masks[(unsigned char)t[(at)]]; \
    if(FULL_MATCH(state))record(&w,(at)+1-PAT); \
} while(0)
#if VARIANT==10
    for(unsigned i=0;i<N;i++)STEP(i);
#else
    _Static_assert(N%4==0,"unroll");
    for(unsigned i=0;i<N;i+=4){STEP(i);STEP(i+1);STEP(i+2);STEP(i+3);}
#endif
#undef STEP
#endif
    if(w.count&1)dest[w.count/2]=w.prev|0xffff0000u;
    return w.count;
}
_Static_assert(ROUNDS*((HITS+1)/2)*4<=0x4800,"trace overlap");
int main(void){
    init();
    unsigned seen=0;
    for(int i=0;i<ROUNDS;i++){
        volatile uint32_t *dest=out+i*((HITS+1)/2);
        unsigned a=tick();
        unsigned c=search_round(dest);
        unsigned b=tick();
        trace[i*2]=a;trace[i*2+1]=b;
        cycles+=b-a;
        if(c!=HITS)ok=0;
        seen+=c;
        for(int j=0;j<(HITS+1)/2;j++)mix(dest[j]);
    }
    IO[4]=ROUNDS;IO[6]=seen;IO[7]=VARIANT;
    IO[8]=sizeof(search_text)-1;IO[9]=PAT;
    return finish();
}
