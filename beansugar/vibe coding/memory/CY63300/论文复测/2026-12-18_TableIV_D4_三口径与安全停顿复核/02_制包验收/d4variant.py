from pathlib import Path as P
def variant(i,kind):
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
 if i==0:
  swap('i < ITERATIONS; ++i) sink += q[0];','i < ITERATIONS; ++i) (void)q[0];')
  return s
 # fixed register operands; no modulo, sink or pointer array load in the measured inner loop
 b=9 if i in (1,3,7) else 1
 if i==1:old='for (uint32_t i = 0; i < ITERATIONS; ++i)\n        sink += ((volatile uint32_t *)obj[i % (MC_ENTRIES + 1u)])[0];'
 elif i in (2,3):old='for (uint32_t i = 0; i < ITERATIONS; ++i) sink ^= sehtag_ldmeta(obj[i % n]);'
 else:old='for(unsigned i=0;i<ITERATIONS;i++) *(volatile unsigned*)obj[i%n]=i;'
 op='lw zero,0(%s)' if i==1 else ('.insn r 0x0b,3,0,zero,%s,zero' if i in (2,3) else 'sw zero,0(%s)')
 op=op.replace('lw zero','lw t3').replace(',zero,%s',',t3,%s')
 def ins(j):return op%('%'+str(j+1))
 ops='\\n'.join(ins(j) for j in range(b))
 tail='' if b==1 else '\\n'+ins(0)
 code='''{unsigned count=ITERATIONS/COUNT;
 asm volatile("1: OPS\\naddi %0,%0,-1\\nbnez %0,1bTAIL":"+&r"(count):INPUT:"t3","memory");}'''
 code=code.replace('COUNT',str(b)).replace('OPS',ops).replace('TAIL',tail).replace('INPUT',','.join('"r"(obj[%d])'%j for j in range(b)))
 swap(old,code)
 ix=s.index(code)
 k=s.rfind('empty_loop_cost(ITERATIONS)',0,ix)
 assert k>=0
 s=s[:k]+s[k:].replace('empty_loop_cost(ITERATIONS)','empty_loop_cost(ITERATIONS/'+str(b)+')',1)
 if i in (6,7):swap('ITERATIONS-1-(ITERATIONS-1-i)%n','0')
 return s

