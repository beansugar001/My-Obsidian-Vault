#include "fft512_v3_opt.h"
#include "packed.h"
#define M ((volatile unsigned*)0x2000f000)
#define E ((volatile unsigned*)0x2000f100)
#define D ((volatile unsigned*)0x20006000)
#define A ((int32_t*)0x20004000)
#define X ((int32_t*)0x20001000)
static inline unsigned tick(){unsigned t;asm volatile("csrr %0,0xc00":"=r"(t)::"memory");return t;}
static unsigned hash(int32_t*p){unsigned h=2166136261u;for(int i=0;i<512;i++){unsigned w=p[i];for(int k=0;k<4;k++){h=(h^(w&255))*16777619u;w>>=8;}}return h;}
extern void park(void);
void bench(unsigned entry){
 M[1]=entry;M[2]=512;M[3]=N;M[4]=0;M[9]=M[9]+1;M[11]=1;M[12]=(unsigned)park;
 for(unsigned i=0;i<512;i++){X[i]=(int32_t)(fw[i/2]<<(16-16*(i%2)))>>16;X[i+512]=0;}
 for(unsigned i=0;i<1024;i++)X[1024+i]=(int32_t)(iv[i/4]<<(24-8*(i%4)))>>24;
 for(unsigned i=0;i<sizeof(exceptions)/4;i+=2)X[1024+exceptions[i]]=exceptions[i+1];
 unsigned ok=1;M[6]=tick();
 for(unsigned j=0;j<2;j++){
 int32_t *p=A+1024*j;
 unsigned sum=0,h=0;
 for(unsigned r=0;r<N;r++){
 for(int i=0;i<1024;i++)p[i]=X[1024*j+i];
 unsigned a=tick();fft512_v3_opt(p,p+512,j);unsigned dt=tick()-a;
 h=hash(p)^(hash(p+512)<<1);
 if(h!=(j?0x0b8294bbu:0xed5bd70fu))ok=0;
 sum+=dt;D[j*500+2*r]=dt;D[j*500+2*r+1]=h;M[4]=r+1;}
 E[j*4]=sum;E[j*4+1]=h;E[j*4+2]=N;M[11]=2+j;}
 M[7]=tick();M[8]=M[7]-M[6];M[5]=ok;M[10]=M[9];M[14]=tick();
 M[15]=0x46541211;M[0]=0x46541211;
}