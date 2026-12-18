from pathlib import Path as P
import sys,os,shutil,subprocess,concurrent.futures
a=P(__file__).resolve().parent
os.environ['PATH']=r'D:\Xilinx\Vivado\2022.2\bin;D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin;'+os.environ['PATH']
if len(sys.argv)==1:
 with concurrent.futures.ThreadPoolExecutor(4) as ex:print(list(ex.map(lambda m:subprocess.call([sys.executable,__file__,m]),['W8','SEHTAG','F8'])))
 sys.exit()
sys.path.insert(0,str(a/'engine'))
from build import *
m=sys.argv[1];d=a/'repeat'/m
shutil.copytree(a/'engine',d);os.chdir(d)
design(m,True)
orig=P('bench.c').read_text()
for name,i in [('burst',4),('pair',4),('near245',9),('scatter',14),('warmPair',8)]:
 s=orig
 if name=='burst':
  j=s.index('        if (!p)',s.index('static void bench_alloc_free_pair'))
  s=s[:j]+'        asm volatile("" :: "r"(p) : "memory");\n'+s[s.index('    }\n    log_measured',j):]
 P('bench.c').write_text(s)
 k=compile_c(m=='BASE',i,8 if i==4 else 37,12,'C')
 for p in list(P('.').glob(k+'.*')):shutil.copy(p,name+p.suffix)
 if m!='BASE':
  t=P('wave.tcl').read_text().split('run 8 us')[0].replace('allocation.vcd',name+'.vcd')
  t=t.split(' /d3/dut/u_hat/u_hat_par/fcount8')[0]+'}]\nrun all\nclose_vcd\nquit\n'
  P(name+'.tcl').write_text(t)
  P(name+'.f').write_text(m+' -testplusarg ROM='+name+'.hex -testplusarg LIMIT=3000000 -tclbatch '+name+'.tcl\n')
  run([shutil.which('xsim.bat'),'-f',name+'.f'],name+'.log')
 else:sim(m,k,name+'.log',True)
 print(m,name,[l for l in P(name+'.log').read_text(errors='ignore').splitlines() if l.startswith('D3 ')],flush=True)
