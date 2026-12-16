from pathlib import Path as P
import sys,os,struct,subprocess as sp,json,re,hashlib
os.chdir(P(__file__).resolve().parent)
import common_rv32im_tools as T
T.WORK=P.cwd()
P('start.S').write_text('''.section .init,"ax"
.global _start
_start:
 auipc s1,0
 li sp,0x2000e000
 li t0,0x2000f000
 sw zero,0(t0)
 sw zero,60(t0)
 la t0,initdata
 li t1,0x20001000
 li t2,dsz
 add t2,t2,t1
1: bgeu t1,t2,2f
 lw t3,0(t0)
 sw t3,0(t1)
 addi t0,t0,4
 addi t1,t1,4
 j 1b
2: li t2,0x20003000
3: bgeu t1,t2,4f
 sw zero,0(t1)
 addi t1,t1,4
 j 3b
4: mv a0,s1
 call bench
 j guard
.section .end,"ax"
guard:
 jal ra,park
.global park
park:
 .word 0x6f,0x6f,0x6f
'''.replace('li t2,dsz','lui t2,%hi(dsz)\n addi t2,t2,%lo(dsz)'))
P('bench.c').write_text('''#include <stdint.h>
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
}''')
cc=T.PREFIX+'gcc'
flags=['-march=rv32im','-mabi=ilp32','-Os','-fno-section-anchors','-fwrapv','-fno-strict-aliasing','-ffreestanding','-nostdlib','-ffunction-sections','-fdata-sections','-msmall-data-limit=0','-mcmodel=medany','-DSASR','-DNeedFunctionPrototypes=1','-DNDEBUG','-Ilibgsm_port/inc','-I.']+['-ffixed-t'+str(i) for i in range(3,7)]
def run(c):
 print(' '.join(c),file=log,flush=True)
 return sp.check_output(c)
log=open('commands.txt','w')
def asm(p,name,defs):
 run([cc,*flags,*defs,'-S',str(p),'-o',name+'.s'])
 s=P(name+'.s').read_text()
 assert not re.search(r'\bt[3456]\b',s)
 def absaddr(m):
  reg,x=m.groups()
  if x.startswith(('gsm_','e.','s.','pcm','frame')) or x=='s':
   return f'lui {reg},%hi({x})\n addi {reg},{reg},%lo({x})'
  return m[0]
 s=re.sub(r'\blla\s+(\w+),([^\s]+)',absaddr,s)
 def replace(m):
  op,reg,off,base=m.groups()
  bits=8 if 'b' in op else 16
  if op.startswith('l'):return m[0]
  ops=[f'addi t3,{base},{off or 0}','andi t4,t3,3','slli t4,t4,3','andi t3,t3,-4','lw t5,0(t3)']
  if op.startswith('s'):
   ops += [f'slli t6,{reg},{32-bits}',f'srli t6,t6,{32-bits}','sll t6,t6,t4','xor t6,t6,t5','srl t6,t6,t4',f'slli t6,t6,{32-bits}',f'srli t6,t6,{32-bits}','sll t6,t6,t4','xor t5,t5,t6','sw t5,0(t3)']
  else:
   sh='srli' if op.endswith('u') else 'srai'
   ops+=['srl t5,t5,t4',f'slli t5,t5,{32-bits}',f'{sh} {reg},t5,{32-bits}']
  return '\n'.join(ops)
 s=re.sub(r'^\s*(lb|lbu|lh|lhu|sb|sh)\s+(\w+),(-?\d*)\((\w+)\)\s*$',replace,s,flags=re.M)
 P(name+'.word.S').write_text(s)
 run([cc,*flags,'-c',name+'.word.S','-o',name+'.o'])
 return name+'.o'
objs=[asm(p,p.stem,[]) for p in sorted(P('libgsm_port/src').glob('*.c'))]
for name,F,R in [('short',1,1),('full',50,8)]:
 obj=asm('bench.c',name,['-DF='+str(F),'-DR='+str(R)])
 for size in [61440,0]:
  if not size:
   size=((len(P(name+'.bin').read_bytes()[:off].rstrip(b'\0'))+16+511)//512)*512
  off=size-16
  P(name+'.ld').write_text('''ENTRY(_start)
SECTIONS {
 . = 0; .text : { *(.init) *(.text*) }
 .rodata : { *(.rodata*) . = ALIGN(4); }
 initdata = .;
 .data 0x20001000 : AT(initdata) { *(.data*) *(.sdata*) . = ALIGN(4); }
 dsz = SIZEOF(.data);
 .bss (NOLOAD) : { *(.bss*) *(.sbss*) *(COMMON) }
 ASSERT(. <= 0x20003000,"RAM")
 .end '''+str(off)+' : AT('+str(off)+''') { KEEP(*(.end)) }
}''')
  run([cc,*flags,'-Wl,--gc-sections,--no-relax,-Map='+name+'.map','-T'+name+'.ld','start.S',obj,*objs,'-lgcc','-o',name+'.elf'])
  run([T.PREFIX+'objcopy','-O','binary',name+'.elf',name+'.bin'])
 P(name+'.dis').write_bytes(run([T.PREFIX+'objdump','-d',name+'.elf']))
 a=T.static_audit_revc(P(name+'.bin'),P(name+'.dis'),size)
 print(a,flush=True)
 assert a['tail_ok']
 P(name+'.json').write_text(json.dumps(a))
 T.write_hex_words(P(name+'.bin').read_bytes(),P(name+'.hex'),16384)
 for base in [0]:
  dump=P(name+str(base)+'.out')
  rr=T.run_iss(P(name+'.bin').resolve(),base,size-12,0x20004000,0x7000,dump.resolve())
  print(str(rr)[:265],flush=True)
  P(name+str(base)+'.iss').write_text(json.dumps(rr))
  assert rr['err']==0 and rr['mb'][5]==1 and rr['mb'][4]==R
  for i,(fil,b) in enumerate([('enc_gsm',33),('dec_pcm',320)]):
   assert dump.read_bytes()[4096*i:4096*i+b*F]==P('lib22_50f_'+fil+'.bin').read_bytes()[:b*F]

