#include "common.h"
#include <stdlib.h>
#include <string.h>
/*AUTHOR_CMP*/
static uint32_t a[4096];
/* A generic in-place quicksort with the qsort ABI. Keep the pivot
 * in the last slot throughout the partition. Recurse on the smaller
 * part only, so at most log2(n) frames are live. */
typedef int (*cmp_t)(const void *,const void *);
static void exchange(unsigned char *a,unsigned char *b,size_t width){
    if(a==b)return;
#if VARIANT==4
    if(width==sizeof(uint32_t) && !(((uintptr_t)a|(uintptr_t)b)&3)){
        uint32_t t=*(uint32_t *)a;*(uint32_t *)a=*(uint32_t *)b;*(uint32_t *)b=t;return;
    }
#endif
#if VARIANT==6 || VARIANT==7
    /* Generic object swap via libc. Bounded scratch, no malloc or VLA. */
    unsigned char tmp[32];
    while(width){
        size_t n=width<sizeof(tmp)?width:sizeof(tmp);
        memcpy(tmp,a,n);memcpy(a,b,n);memcpy(b,tmp,n);
        a+=n;b+=n;width-=n;
    }
#else
    for(size_t i=0;i<width;i++){
        unsigned char tmp=a[i];a[i]=b[i];b[i]=tmp;
    }
#endif
}
static void __attribute__((noinline,noclone)) generic_sort(void *array,size_t n,size_t w,cmp_t cmp){
    unsigned char *data=array;
    while(n>1){
        unsigned char *pivot=data+(n-1)*w;
        size_t lo=0;
        for(unsigned char *p=data;p<pivot;p+=w){
            if(cmp(p,pivot)<0){exchange(data+lo*w,p,w);lo++;}
        }
        exchange(data+lo*w,pivot,w);
        size_t right=n-lo-1;
        if(lo<right){
            if(lo>1)generic_sort(data,lo,w,cmp);
            data+=(lo+1)*w;n=right;
        }else{
            if(right>1)generic_sort(data+(lo+1)*w,right,w,cmp);
            n=lo;
        }
    }
}
static void __attribute__((noinline)) run(void){
#if VARIANT==0 || VARIANT==5
    qsort(a,4096,sizeof(*a),qsort_cmp_u32);
#else
    generic_sort(a,4096,sizeof(*a),qsort_cmp_u32);
#endif
}
int main(void){
    volatile uint32_t *trace=(void*)0x2000e000;
    volatile uint32_t *ref=(void*)0x20000000;
    for(unsigned r=0;r<ROUNDS;r++){
        for(unsigned i=0;i<4096;i++)a[i]=(i*0x9E3779B9u)^(i*0x85EBCA6Bu);
        unsigned start=tick();run();unsigned end=tick();
        cycles+=end-start;
        for(unsigned i=0;i<4096;i++){
            if(i && a[i-1]>a[i])ok=0;
            if(!r)ref[i]=a[i];else if(a[i]!=ref[i])ok=0;
            mix(a[i]);
        }
        trace[3*r]=start;trace[3*r+1]=end;trace[3*r+2]=hash;
    }
    IO[4]=ROUNDS;IO[6]=UNITS;IO[7]=VARIANT;
    return finish();
}
