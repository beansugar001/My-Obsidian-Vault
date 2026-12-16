#include <stdint.h>
#include "private.h"
#include "gsm.h"
#define GSM_INCLUDE_PCM_IN
#define GSM_INCLUDE_GSM_IN
#include "gsm_vectors_50f.h"
#define M ((volatile unsigned*)0x2000f000)
#define E ((volatile unsigned*)0x2000f100)
#define D ((volatile unsigned*)0x20009000)
#define ENC ((unsigned char*)0x20004000)
#define DEC ((short*)0x20005000)
static struct gsm_state s;
static short pcm[160];
static unsigned char frame[36];
static inline unsigned tick(){unsigned v;asm volatile("csrr %0,0xc00":"=r"(v)::"memory");return v;}
static unsigned hash(unsigned char*p,unsigned n){unsigned h=2166136261u;for(unsigned i=0;i<n;i++)h=(h^p[i])*16777619u;return h;}
extern void park(void);
void bench(unsigned entry){
 M[1]=entry;M[2]=F;M[3]=R;M[4]=0;M[9]=M[9]+1;M[11]=1;M[12]=(unsigned)park;
 unsigned ok=1;M[6]=tick();
 for(int j=0;j<2;j++){
 unsigned sum=0,h=0,k=0;
 for(unsigned r=0;r<R;r++){
 gsm_state_init(&s);
 for(unsigned i=0;i<F;i++){
 unsigned dt;
 if(j==0){
 gsm_bm_memcpy(pcm,GSM_VOICE_PCM_50F[i],320);
 unsigned char*p=ENC+i*33;
 unsigned t=tick();gsm_encode(&s,pcm,p);dt=tick()-t;
 h=hash(p,33);if(h!=GSM_EXP_ENC_FNV[i])ok=0;
 }else{
 gsm_bm_memcpy(frame,GSM_REF_STREAM_50F[i],33);
 short*p=DEC+i*160;
 unsigned t=tick();int rc=gsm_decode(&s,frame,p);dt=tick()-t;
 h=hash((unsigned char*)p,320);if(rc||h!=GSM_EXP_DEC_FNV[i])ok=0;
 }
 sum+=dt;D[j*800+2*k]=dt;D[j*800+2*k+1]=h;k++;}
 M[4]=r+1;}
 E[j*4]=sum;E[j*4+1]=h;E[j*4+2]=k;M[11]=2+j;}
 M[7]=tick();M[8]=M[7]-M[6];M[5]=ok;M[10]=M[9];M[14]=tick();M[15]=0x47534d16;M[0]=0x47534d16;
}