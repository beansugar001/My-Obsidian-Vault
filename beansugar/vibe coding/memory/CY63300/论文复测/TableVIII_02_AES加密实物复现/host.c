#include <stdio.h>
#include <stdint.h>
#include <assert.h>
#include "aes_common.h"
#include "repo.inc"
static void emit(const char *label,unsigned char *b){printf("%s ",label);for(int i=0;i<16;i++)printf("%02x",b[i]);puts("");}
static void repo(const char* label,const unsigned char *k,const unsigned char *p){
 aes_ctx ctx;unsigned char q[16];aes_set_key(&ctx,k,16);aes_encrypt(&ctx,p,q);emit(label,q);}
int main(){
 uint32_t key[]={0x00010203,0x04050607,0x08090a0b,0x0c0d0e0f},rk[44],data[4096],zero[4]={0};
 unsigned char z[16]={0},k[16],p[16];
 for(int i=0;i<16;i++){k[i]=i;p[i]=17*i;}
 repo("repo_fips",k,p);repo("repo_zero",z,z);repo("repo_own",aes_key,aes_plain);
 aes128_key_expand(zero,rk);aes128_encrypt_block(zero,zero,rk);
 for(int i=0;i<4;i++)zero[i]=__builtin_bswap32(zero[i]);emit("suite_zero",(void*)zero);
 aes128_key_expand(key,rk);
 FILE *f=fopen("keys.bin","wb");for(int i=0;i<44;i++){uint32_t w=__builtin_bswap32(rk[i]);fwrite(&w,4,1,f);}fclose(f);
 f=fopen("b0.bin","rb");assert(fread(data,4,4096,f)==4096);fclose(f);
 for(int i=0;i<4096;i++)data[i]=__builtin_bswap32(data[i]);
 for(int n=1;n<=140;n++){
 for(int i=0;i<4096;i+=4)aes128_encrypt_block(data+i,data+i,rk);
 if(n<=3||n==140){char path[32];sprintf(path,"b%d.bin",n);f=fopen(path,"rb");for(int i=0;i<4096;i++){uint32_t w;assert(fread(&w,4,1,f)==1&&__builtin_bswap32(w)==data[i]);}fclose(f);printf("suite %d x 16 KiB MATCH\n",n);}
 }
}
