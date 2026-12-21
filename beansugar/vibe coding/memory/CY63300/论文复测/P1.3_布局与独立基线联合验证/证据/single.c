static void bench_alloc_free_pair(void){
 volatile uintptr_t slots[ITERATIONS];
 for(unsigned i=0;i<PRECOUNT;i++){
  uintptr_t v=sehtag_halloc_const(32,15);
  if(v!=0x20000000u+64*i)return;
 }
#if DOFREE
 for(unsigned i=0;i<ITERATIONS;i++){
  slots[i]=sehtag_halloc_const(32,15);
  if(slots[i]!=0x20000000u+64*(PRECOUNT+i))return;
 }
#endif
 uint64_t empty=empty_loop_cost(ITERATIONS);
 perf_snapshot_t start=perf_snapshot();
 for(unsigned i=0;i<ITERATIONS;i++){
#if DOFREE
  sehtag_hfree(slots[i]);
#else
  slots[i]=sehtag_halloc_const(32,15);
#endif
 }
 log_measured("standalone",0,ITERATIONS,start,empty,1);
 for(unsigned i=0;i<ITERATIONS;i++)if(slots[i]!=0x20000000u+64*(PRECOUNT+i))result[8]=0;
#ifdef BASE_MODE
 if(head!=(DOFREE?slots[ITERATIONS-1]:PRECOUNT+ITERATIONS==256?0:0x20000000u+64*(PRECOUNT+ITERATIONS)))result[8]=0;
#endif
}

