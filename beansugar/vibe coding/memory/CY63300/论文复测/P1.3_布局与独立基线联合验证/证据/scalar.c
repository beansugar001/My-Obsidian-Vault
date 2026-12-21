static void bench_alloc_free_pair(void){
 for(unsigned i=0;i<PRECOUNT;i++){
  uintptr_t v=sehtag_halloc_const(32,15);
  if(v!=0x20000000u+64*i)return;
 }
 unsigned expected=0,check=0;
 for(unsigned i=0;i<ITERATIONS;i++)expected^=0x20000000u+64*(PRECOUNT+i);
 uint64_t empty=empty_loop_cost(ITERATIONS);
 perf_snapshot_t start=perf_snapshot();
 for(unsigned i=0;i<ITERATIONS;i++){
  uintptr_t ptr=sehtag_halloc_const(32,15);
  check^=ptr;
 }
 log_measured("scalar",0,ITERATIONS,start,empty,check==expected);
 sink=check;
#ifdef BASE_MODE
 if(head!=(PRECOUNT+ITERATIONS==256?0:0x20000000u+64*(PRECOUNT+ITERATIONS)))result[8]=0;
#endif
}

