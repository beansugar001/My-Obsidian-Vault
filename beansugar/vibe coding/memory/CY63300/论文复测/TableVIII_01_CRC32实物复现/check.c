#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
#include <string.h>
typedef uint32_t U;
U rom[128],r[32],ram[16384];
int main(){
 FILE *f=fopen("candidate_page.bin","rb");assert(f&&fread(rom,4,128,f)==128);fclose(f);
 for(U base=0;base<=0x100000;base+=0x80000){
 memset(r,0,sizeof r);memset(ram,0xaa,sizeof ram);
 U pc=base,t=0,w=0,park=0;
 while(park<101){
 assert(++t<100000000 && pc-base<512 && !(pc&3));
 U x=rom[(pc-base)/4],d=x>>7&31,a=r[x>>15&31],b=r[x>>20&31],i=(int32_t)x>>20,h=x>>12&7,n=pc+4,m;
 switch(x&127){
 case 0x17:r[d]=pc+(x&~4095u);break;
 case 0x37:r[d]=x&~4095u;break;
 case 0x13:assert(h==0||h==1||h==4||h==5||h==7);r[d]=h==0?a+i:h==1?a<<(i&31):h==4?a^i:h==5?a>>(i&31):a&i;break;
 case 0x33:assert(h==0||h==4);r[d]=h?a^b:(x>>30?a-b:a+b);break;
 case 0x63:assert(h<2);if((a!=b)==h)n=pc+((i&~4095u)|((x&128)<<4)|((x>>20)&2016)|(d&30));break;
 case 0x03:case 0x23:{
 U store=x&32;m=a+(store?((i&~31u)|d):i)-0x20000000;
 assert(h==2&&!(m&3)&&((m>=1024&&m<2048)||(m>=4096&&m<36864)||(m>=61440&&m<=61472)));
 if(store){assert(!park);ram[m/4]=b;w++;}else r[d]=ram[m/4];break;}
 case 0x73:assert(i==0xfffffc00&&h==2&&!a);r[d]=t;break;
 case 0x6f:assert(x==0x4000ef||x==0x6f);r[d]=n;if(x==0x6f){assert(pc==base+344&&r[1]==pc);park++;n=pc;}break;
 default:abort();}
 r[0]=0;pc=n;}
 U *p=ram+15360;
 assert(w==8458&&p[0]==0x43524331&&p[1]==base&&p[2]==32768&&p[3]==250&&p[4]==250&&p[7]-p[6]==p[8]);
 printf("ISS entry=%x crc=%08x writes=%u kernel_instructions=%u\n",base,p[5],w,p[8]);}
}
