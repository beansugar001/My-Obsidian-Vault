// Only the aligned word-array copies in the freestanding measurement program.
void *memcpy(void *dst,const void *src,unsigned n){
 if(((unsigned)dst|(unsigned)src|n)&3)__builtin_trap();
 for(unsigned i=0;i<n/4;i++)((unsigned*)dst)[i]=((const unsigned*)src)[i];
 return dst;
}
