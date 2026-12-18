from pathlib import Path as P
import subprocess as sp,sys,struct,os,shutil
modes=['BASE','SEHTAG','W8']
cases={0:'LWhit',1:'LWmiss',2:'LDMetahit',3:'LDMetamiss',4:'pair',6:'SWhit',7:'SWmiss'}
def run(cmd,log='tools.log',cwd=None):
 with open('commands.txt','a') as f:print(sp.list2cmdline(cmd),file=f)
 with open(log,'ab') as f:sp.run(cmd,cwd=cwd,check=True,stdout=f,stderr=sp.STDOUT)
def compile_c(base,i,n,w):
 k=('BASE' if base else 'SEHTAG')+cases[i]
 pre='riscv-none-embed-'
 run([pre+'gcc','-O2','-march=rv32im','-mabi=ilp32','-nostdlib','-fno-builtin','-msmall-data-limit=0','-Wl,-T,link.ld,--no-relax','-DBENCH_SCENARIO='+str(i),'-DITERATIONS='+str(n),'-DWARMUP='+str(w),*(['-DBASE_MODE'] if base else []),'start.S','bench.c','-o',k+'.elf'])
 run([pre+'objdump','-d',k+'.elf'],k+'.dis')
 run([pre+'objcopy','-O','binary',k+'.elf',k+'.bin'])
 data=P(k+'.bin').read_bytes()
 if len(data)>16384:raise ValueError(k)
 P(k+'.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',data)))
 return k
def design(m,x=False):
 base=m=='BASE'; folder='base' if base else 'rtl'
 cfg=P('config.txt').read_text().split()
 if base:cfg+=['BASE_MODE']
 if m=='W8':cfg[cfg.index('HAT_ALLOC_MODE=0')]='HAT_ALLOC_MODE=1'
 files=P(('BASE' if base else 'SEHTAG')+'_CORE.lst').read_text().split()+[folder+'/rib.v','tb.v']
 if x:
  for t,args in [('xvlog',['-i',folder]+sum([['-d',z] for z in cfg],[])+['tb.v']+files[:-1]),('xelab',['d3','-relax','-debug','typical','-s',m])]:
   opts=m+'_'+t+'.f'
   P(opts).write_text(' '.join(args)+'\n')
   run([shutil.which(t+'.bat'),'-f',opts],m+'.build.log')
 else:run(['iverilog','-g2012','-I'+folder,*['-D'+z for z in cfg],'-s','d3','-o',m+'.sim',*files])
def sim(m,k,log,x=False):
 args=['+ROM='+k+'.hex','+LIMIT=300000000']
 if x:
  opts=m+'_'+k+'_xsim.f'
  P(opts).write_text(m+' -testplusarg '+args[0][1:]+' -testplusarg '+args[1][1:]+' -runall\n')
  run([shutil.which('xsim.bat'),'-f',opts],log)
 else:run(['vvp','-n',m+'.sim',*args],log)


