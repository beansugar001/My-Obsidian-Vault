#include <stdint.h>
#define SEHTAG_COUNTERS_AVAILABLE 1
#include "reference/common/perf_counter.h"
#define result ((volatile unsigned *)0x2000e000)
#ifdef BASE_MODE
static volatile uintptr_t head;
static void init_pool(void){
 head=0x20000000;
 for(unsigned i=0;i<256;i++) *(volatile uintptr_t*)(head+64*i)=i==255?0:head+64*(i+1);
}
static inline uintptr_t sehtag_halloc_const(unsigned size,unsigned tag){
 uintptr_t p=head;if(p)head=*(volatile uintptr_t*)p;return p;
}
static inline void sehtag_hfree(uintptr_t p){*(volatile uintptr_t*)p=head;head=p;}
#else
static void init_pool(void){}
static inline uintptr_t sehtag_halloc_const(unsigned size,unsigned tag){
 uintptr_t p;
 asm volatile(".insn r 0x0b,1,0,%0,%1,%2":"=r"(p):"r"(size),"r"(tag):"memory");
 return p;
}
static inline void sehtag_hfree(uintptr_t p){asm volatile(".insn r 0x0b,2,0,x0,%0,x0"::"r"(p):"memory");}
#endif
static inline unsigned sehtag_ldmeta(uintptr_t p){
 unsigned x;asm volatile(".insn r 0x0b,3,0,%0,%1,x0":"=r"(x):"r"(p):"memory");return x;
}
