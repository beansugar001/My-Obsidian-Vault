#include <stdint.h>
#ifdef HOST
#include <stdio.h>
#define tick() 0u
#define ctrl(x) ((void)0)
#else
#define IO ((volatile uint32_t*)0x2000f000u)
#define ctrl(x) ((void)0)
static inline uint32_t tick(void){uint32_t x; __asm__ volatile("rdcycle %0":"=r"(x)::"memory");return x;}
#endif
static uint32_t hash=2166136261u,cycles,ok=1;
static void mix(uint32_t x){hash=(hash^x)*16777619u;}
static int finish(void){
 ctrl(2);
#ifdef HOST
 printf("ok=%u checksum=0x%08x\n",ok,hash);
#else
 IO[2]=hash; IO[3]=cycles; IO[5]=ok; IO[0]=BOARD_MAGIC;
#endif
 return !ok;
}
