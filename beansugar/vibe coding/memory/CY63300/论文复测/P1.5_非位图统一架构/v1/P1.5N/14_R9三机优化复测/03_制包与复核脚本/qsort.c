#include "common.h"
#include <stdlib.h>
/*AUTHOR_CMP*/
static uint32_t a[4096];
static int (*volatile compare)(const void *, const void *)=qsort_cmp_u32;
static int cmp(const uint32_t *x,const uint32_t *y){
#if VARIANT==1
    return compare(x,y);
#else
    return qsort_cmp_u32(x,y);
#endif
}
static void __attribute__((noinline)) run(void){
#if VARIANT==0
    qsort(a,4096,sizeof(*a),qsort_cmp_u32);
#else
    int stack[32][2],top=0,lo=0,hi=4095;
    for(;;){
        while(lo<hi){
            int i=lo,j=hi;
            uint32_t p=a[(lo+hi)/2];
            while(i<=j){
                while(cmp(&a[i],&p)<0)i++;
                while(cmp(&a[j],&p)>0)j--;
                if(i<=j){uint32_t tmp=a[i];a[i++]=a[j];a[j--]=tmp;}
            }
            if(top>=32){ok=0;return;}
            if(j-lo<hi-i){
                if(i<hi){stack[top][0]=i;stack[top++][1]=hi;}
                hi=j;
            }else{
                if(lo<j){stack[top][0]=lo;stack[top++][1]=j;}
                lo=i;
            }
        }
        if(!top)break;
        --top;lo=stack[top][0];hi=stack[top][1];
    }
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
