from pathlib import Path as P
import tempfile,os,sys,zipfile,shutil
dst=P('base6trace').resolve();dst.mkdir(exist_ok=True)
t=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D6.zip') as z:z.extractall(t)
os.chdir(t/'TIV_D6/engine');sys.path.insert(0,os.getcwd())
from build import *
p=P('tb.v')
s=p.read_text().replace(' prev=dut.d3_addr;',""" prev=dut.d3_addr;
 if(k==1 && (beg6 || m0_req) && bn<1)$display("TRACE6 t=%0d pc=%h inst=%h req=%b addr=%h we=%b",c,dut.ie_inst_addr_o,dut.ie_inst_o,m0_req,m0_addr,m0_we);""")
p.write_text(s)
design('BASE')
for i,n in [(4,37),(9,37),(13,1)]:
 k=compile_c(True,i,n,12 if i!=13 else 0,'C')
 sim('BASE',k,k+'.log')
 print(k)
 for l in P(k+'.log').read_text().splitlines():
  if l.startswith('TRACE6'):print(l)
 for ext in ['.log','.dis','.hex']:shutil.copy(k+ext,dst)
for f in ['commands.txt','tb.v']:shutil.copy(f,dst)

