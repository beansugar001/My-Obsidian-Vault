from pathlib import Path as P
import os,sys,shutil,re,concurrent.futures
a=P(__file__).resolve().parent
os.environ['PATH']=r'D:\Xilinx\Vivado\2022.2\bin;'+os.environ['PATH']
if len(sys.argv)==1:
 import subprocess
 with concurrent.futures.ThreadPoolExecutor(2) as ex:
  print(list(ex.map(lambda m:subprocess.call([sys.executable,__file__,m]),['W8','BASE'])))
 sys.exit()
sys.path.insert(0,str(a/'engine'))
from build import *
m=sys.argv[1];d=a/'audit9'/m
os.chdir(d)
assert m=="BASE"
for s in ['LWhit','LWpaper','SWhit','SWpaper','LDMetahit','LDpaper','warmPair','pair','scatter','near245']:
 if m=='BASE' and s.startswith('LD'):continue
 k=('BASE' if m=='BASE' else 'SEHTAG')+s+'_C'
 for p in (a/'ROM_100k').glob(k+'.*'):shutil.copy(p,'.')
 args=[m,'-testplusarg','ROM='+k+'.hex','-testplusarg','LIMIT=300000000']
 if m=='BASE' and s in ['warmPair','pair','scatter','near245']:
  h,=[int(x.split()[0],16) for x in sp.check_output([r'D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objdump.exe','-t',k+'.elf'],text=True).splitlines() if x.endswith(' head')]
  assert h in (0x20008000,0x20008004)
  args+=['-testplusarg','HEAD=%x'%h]
 if m=='W8':
  t=P('wave.tcl').read_text().replace('allocation.vcd',s+'.vcd')
  t=re.sub(r' /d3/dut/u_hat/u_hat_par/f\w+8','',t)
  P(s+'.tcl').write_text(t);args+=['-tclbatch',s+'.tcl']
 else:args+=['-runall']
 P(s+'.f').write_text(' '.join(args)+'\n')
 print(m,k,flush=True)
 run([shutil.which('xsim.bat'),'-f',s+'.f'],s+'.log')
