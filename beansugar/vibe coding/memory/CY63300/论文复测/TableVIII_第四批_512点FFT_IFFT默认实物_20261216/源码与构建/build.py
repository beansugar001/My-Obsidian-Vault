from pathlib import Path as P
import os,sys,struct,re,json,shutil,subprocess as sp
os.chdir(P(__file__).resolve().parent)
import common_rv32im_tools as T
T.WORK=P.cwd()
f=P('D:/project/RISCV-63300/_analysis/table8_fft_ifft_512')
for x in ['fft512_twiddle_q31.h','fft512_v3_opt.h','fft512_vectors.h']:shutil.copy(f/'src'/x,x)
s=P('fft512_vectors.h').read_text()
vals=[]
for x in ['RE_IN','IM_IN','IFFT_IN_RE','IFFT_IN_IM']:
 v=list(map(int,re.findall(r'-?\d+',s.split('FFT_C4_'+x+'[512] = {')[1].split('}')[0])))
 assert len(v)==512
 vals+=v
 print(x,len(set(v)),min(v),max(v))
assert not any(vals[512:1024])
# pack real input in signed halves; inverse in signed bytes and exception records
z=vals[:512];y=vals[1024:]
assert max(map(abs,z))<32768
def table(n,v):
 return 'static const unsigned '+n+'[]={'+','.join(hex(i&0xffffffff)+'u' for i in v)+'};\n'
ex=[j for i,v in enumerate(y) if v<-128 or v>127 for j in [i,v]]
P('packed.h').write_text(table('fw',list(struct.unpack('<256I',struct.pack('<512h',*z))))+table('iv',list(struct.unpack('<256I',bytes(x&255 for x in y))))+table('exceptions',ex))
P('ref.c').write_text('''#include <stdio.h>
#define FFT_ONLY_CASE 4
#include "fft512_vectors.h"
#include "fft512_v3_opt.h"
int main(){int32_t a[512],b[512];for(int j=0;j<2;j++){for(int i=0;i<512;i++){a[i]=j?FFT_C4_IFFT_IN_RE[i]:FFT_C4_RE_IN[i];b[i]=j?FFT_C4_IFFT_IN_IM[i]:FFT_C4_IM_IN[i];}
fft512_v3_opt(a,b,j);fwrite(a,4,512,stdout);fwrite(b,4,512,stdout);}}'''.replace('int main(){','''#include <fcntl.h>
#include <io.h>
int main(){_setmode(_fileno(stdout),_O_BINARY);'''))
sp.run(['gcc','-O2','-fwrapv','ref.c','-o','ref.exe'],check=True)
ref=sp.check_output(['./ref.exe']);assert len(ref)==8192
P('reference.bin').write_bytes(ref)
P('start.S').write_text('''.section .init,"ax"
.global _start
_start:
 auipc s1,0
 li sp,0x2000e000
 li t0,0x2000f000
 sw zero,0(t0)
 sw zero,60(t0)
 mv a0,s1
 call bench
 j guard
.section .end,"ax"
guard:
 jal ra,park
.global park
park:
 .word 0x6f,0x6f,0x6f
''')
P('bench.c').write_text('''#include "fft512_v3_opt.h"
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
}''')
for n in [250,1]:
 k='full' if n==250 else 'short'
 for size in range(6656,8193,512):
  P(k+'.ld').write_text('ENTRY(_start)\nSECTIONS { . = 0; .text : { *(.init) *(.text*) } .rodata : { *(.rodata*) } . = '+str(size-16)+'; .end : { *(.end) } }')
  cmd=[T.PREFIX+'gcc','-march=rv32im','-mabi=ilp32','-O2','-fwrapv','-ffreestanding','-nostdlib','-msmall-data-limit=0','-mcmodel=medany','-Wl,--no-relax','-DN='+str(n),'-T'+k+'.ld','start.S','bench.c','-o',k+'.elf']
  a=sp.run(cmd,capture_output=True)
  if not a.returncode:break
 else:raise Exception(a.stderr)
 P(k+'.cmd').write_text(str(cmd))
 sp.run([T.PREFIX+'objcopy','-O','binary',k+'.elf',k+'.bin'],check=True)
 P(k+'.dis').write_bytes(sp.check_output([T.PREFIX+'objdump','-d',k+'.elf']))
 audit=T.static_audit_revc(P(k+'.bin'),P(k+'.dis'),size)
 print(audit,flush=True);assert audit['all_ok']
 P(k+'.json').write_text(json.dumps(audit))
 T.write_hex_words(P(k+'.bin').read_bytes(),P(k+'.hex'),16384)
 for base in [0,0x80000,0x100000]:
  out=P(k+str(base)+'.dump')
  rr=T.run_iss(P(k+'.bin').resolve(),base,size-12,0x20001000,0x7000,out.resolve())
  P(k+str(base)+'.iss').write_text(str(rr))
  print(str(rr)[:175],flush=True)
  assert rr['mb'][5]==1 and rr['err']==0 and out.read_bytes()[:8192]==struct.pack('<2048i',*vals) and out.read_bytes()[12288:20480]==ref

