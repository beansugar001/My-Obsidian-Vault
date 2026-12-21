from pathlib import Path as P
def variant(i,kind):
 if i==14:
  s=variant(9,kind)
  start=s.index("for(unsigned h=0;h<245")
  end=s.index("for(unsigned h=0;h<WARMUP",start)
  return s[:start]+"""volatile uintptr_t keep7[254];
    for(unsigned h=0;h<254;h++){keep7[h]=sehtag_halloc_const(32,15);if(!keep7[h])return;}
    sehtag_hfree(keep7[98]);sehtag_hfree(keep7[3]);sehtag_hfree(keep7[217]);sehtag_hfree(keep7[147]);sehtag_hfree(keep7[68]);sehtag_hfree(keep7[71]);sehtag_hfree(keep7[8]);sehtag_hfree(keep7[201]);sehtag_hfree(keep7[73]);
    """+s[end:]
 if i==13:
  return variant(9,kind).replace("h<245","h<253").replace("h<WARMUP","h<0")
 j={8:4,9:4,10:1,11:3,12:7}.get(i,i)
 s=original(j,kind)
 if i==j:return s
 s=s.replace("switch(BENCH_SCENARIO)","switch("+str(j)+")")
 if j==4:
  setup="""for(unsigned h=0;h<HELD;h++){uintptr_t keep=sehtag_halloc_const(32,15);if(!keep)return;}
    for(unsigned h=0;h<WARMUP;h++){uintptr_t x=sehtag_halloc_const(32,15);if(!x)return;sehtag_hfree(x);}
    """
  pos=s.index("uint64_t base",s.index("static void bench_alloc_free_pair"))
  return s[:pos]+setup.replace("HELD","245" if i==9 else "0")+s[pos:]
 # keep the next object at index zero after exactly WARMUP accesses
 if i==10:s=s.replace("WARMUP * (MC_ENTRIES + 1u)", "WARMUP").replace("obj[i % (MC_ENTRIES + 1u)]","obj[(i+9-WARMUP%9)%9]",1)
 if i==11:s=s.replace("WARMUP * n","WARMUP").replace("sehtag_ldmeta(obj[i % n])","sehtag_ldmeta(obj[(i+9-WARMUP%9)%9])",1)
 if i==12:s=s.replace("i<WARMUP*n;i++) *(volatile unsigned*)obj[i%n]=i;","i<WARMUP;i++) *(volatile unsigned*)obj[(i+9-WARMUP%9)%9]=i;").replace("WARMUP*n-1-(WARMUP*n-1-i)%n","WARMUP-9+i")
 return s
def original(i,kind):
 s=P('bench.c').read_text()
 if kind=='C':return s
 if kind=='cold':
  # LDMeta cold has no initializing store
  assert i==2
  return s.replace('i < WARMUP * n','i < 0')
 def swap(a,b):
  nonlocal s
  assert a in s,a
  s=s.replace(a,b,1)
 if kind=='ctrl':
  if i==0:swap('i < ITERATIONS; ++i) sink += q[0];','i < ITERATIONS; ++i) sink += 1u;')
  if i==1:swap('i < ITERATIONS; ++i)\n        sink += ((volatile uint32_t *)obj[i % (MC_ENTRIES + 1u)])[0];','i < ITERATIONS; ++i){unsigned j=i%9;asm volatile(""::"r"(obj[j]):"memory");sink += j;}')
  if i in (2,3):swap('i < ITERATIONS; ++i) sink ^= sehtag_ldmeta(obj[i % n]);','i < ITERATIONS; ++i) {uintptr_t p=obj[i%n]; asm volatile(""::"r"(p):"memory");sink ^= p;}')
  if i==4:
   swap('uintptr_t p = sehtag_halloc_const(32, 0xF);\n        if','uintptr_t p = 0x20000000;asm volatile("":"+r"(p)::"memory");\n        if')
   swap('sink ^= (uint32_t)p;\n        sehtag_hfree(p);','sink ^= (uint32_t)p;\n        asm volatile(""::"r"(p):"memory");')
  if i in (6,7):
   swap('i<ITERATIONS;i++) *(volatile unsigned*)obj[i%n]=i;', 'i<ITERATIONS;i++) asm volatile(""::"r"(obj[i%n]),"r"(i):"memory");')
   swap('ITERATIONS-1-(ITERATIONS-1-i)%n','WARMUP*n-1-(WARMUP*n-1-i)%n')
  return s
 assert kind=='solo'
 if i==4:
  swap('sink ^= (uint32_t)p;', 'asm volatile(""::"r"(p):"memory");')
  return s

 # fixed register operands; no modulo, sink or pointer array load in the measured inner loop
 b=9 if i in (1,3,7) else 1
 if i==0:old='for (uint32_t i = 0; i < ITERATIONS; ++i) sink += q[0];'
 elif i==1:old='for (uint32_t i = 0; i < ITERATIONS; ++i)\n        sink += ((volatile uint32_t *)obj[i % (MC_ENTRIES + 1u)])[0];'
 elif i in (2,3):old='for (uint32_t i = 0; i < ITERATIONS; ++i) sink ^= sehtag_ldmeta(obj[i % n]);'
 else:old='for(unsigned i=0;i<ITERATIONS;i++) *(volatile unsigned*)obj[i%n]=i;'
 op='lw zero,0(%s)' if i in (0,1) else ('.insn r 0x0b,3,0,zero,%s,zero' if i in (2,3) else 'sw zero,0(%s)')
 op=op.replace('lw zero','lw t3').replace(',zero,%s',',t3,%s')
 def ins(j):return op%('%'+str(j%b+1))
 ops='\\n'.join(ins(j) for j in range(9))
 tail='\\n'+ins(0)
 code='''{unsigned count=ITERATIONS/COUNT;
 asm volatile("1: OPS\\naddi %0,%0,-1\\nbnez %0,1bTAIL":"+&r"(count):INPUT:"t3","memory");}'''
 code=code.replace('COUNT','9').replace('OPS',ops).replace('TAIL',tail).replace('INPUT',','.join(('"r"(q)' if i==0 else '"r"(obj[%d])'%j) for j in range(b)))
 swap(old,code)
 ix=s.index(code)
 k=s.rfind('empty_loop_cost(ITERATIONS)',0,ix)
 assert k>=0
 s=s[:k]+s[k:].replace('empty_loop_cost(ITERATIONS)','empty_loop_cost(ITERATIONS/'+'9'+')',1)
 if i in (6,7):swap('ITERATIONS-1-(ITERATIONS-1-i)%n','0')
 return s

