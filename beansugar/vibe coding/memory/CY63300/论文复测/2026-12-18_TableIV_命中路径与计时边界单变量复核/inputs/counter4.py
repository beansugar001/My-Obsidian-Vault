from pathlib import Path as P
import shutil,re,os,sys,zipfile,tempfile,hashlib,subprocess as sp
# work in a new temp folder; do not touch the live Vivado project
a=P(__file__).resolve().parent
t=P(tempfile.mkdtemp(prefix='iv_cost_'))
(a/('cost_path_'+sys.argv[1])).write_text(str(t))
with zipfile.ZipFile(a/'TIV_D3.zip') as f:f.extractall(t)
d=t/'TIV_D3/engine'
sys.path.insert(0,str(d));os.chdir(d)
from build import *
c=P('bench.c').read_text()
orig='for (uint32_t i = 0; i < ITERATIONS; ++i) sink += q[0];'
assert c.count(orig)==1
p=P('tb.v')
tb=p.read_text()
p.write_text(tb.replace('integer heap_ops',r'''
reg [31:0] e0,e1,mstart,mend;
integer ef=0,el=0,mf=0,ml=0,ec=0,mc=0,loads=0,stores=0,alu=0;
initial begin
 if(!$value$plusargs("E0=%h",e0) || !$value$plusargs("E1=%h",e1) ||
 !$value$plusargs("M0=%h",mstart) || !$value$plusargs("M1=%h",mend))$fatal(1,"PC");
end
integer heap_ops''').replace(' c=c+1;',r''' c=c+1;
 if(dut.ie_inst_o!=32'h00000001)begin
 if(dut.ie_inst_addr_o==e0)begin if(!ec) ef=c;ec=ec+1;end
 if(dut.ie_inst_addr_o==e1)el=c;
 if(dut.ie_inst_addr_o==mstart)begin if(!mc) mf=c;mc=mc+1;end
 if(dut.ie_inst_addr_o==mend)ml=c;
 if(dut.ie_inst_addr_o>=mstart && dut.ie_inst_addr_o<=mend)begin
 if(dut.ie_inst_o[6:0]==7'h03)loads=loads+1;
 if(dut.ie_inst_o[6:0]==7'h23)stores=stores+1;
 if(dut.ie_inst_o[6:0]==7'h33)alu=alu+1;
 end
 end''').replace(' $display("CHECK',r''' $display("PC ef=%0d el=%0d mf=%0d ml=%0d ec=%0d mc=%0d loads=%0d stores=%0d alu=%0d",ef,el,mf,ml,ec,mc,loads,stores,alu);
 $display("CHECK'''))
isx=sys.argv[1]=='xsim'
design('SEHTAG',isx)
for n in ([100000] if isx else [100,1000]):
 for name,stmt in [('read','(void)q[0];'),('control','sink += 1u;'),('store','sink += q[0];'),('orig','sink += q[0];'),('assign','sink = q[0];')]:
  if isx and name=='assign':continue
  label=name+str(n);out=t/label;out.mkdir()
  P('bench.c').write_text(c.replace(orig,orig.replace('sink += q[0];',stmt)))
  k=compile_c(False,6 if name=='store' else 0,n,1000)
  for suffix in ['.hex','.elf','.bin','.dis']:shutil.move(k+suffix,str(out/(k+suffix)))
  shutil.copy('bench.c',out)
  if isx and name in ('orig','store'):
   assert (out/(k+'.hex')).read_bytes()==(d.parent/'ROM_100k'/(k+'.hex')).read_bytes()
  dis=(out/(k+'.dis')).read_text()
  loops=[(b,a) for a,b in re.findall(r'^\s*([0-9a-f]+):\s+[a-f0-9]+\s+bne[z]?\s+\S+?,([a-f0-9]+) <main\+',dis,re.M) if int(b,16)<int(a,16)]
  loops=[(b,a) for b,a in loops if 'mcycleh' not in re.search(r'^\s*'+b+r':.*$',dis,re.M).group()]
  print(label,loops,flush=True)
  assert len(loops)==3,loops
  (out/'pc.txt').write_text(str(loops))
  args=['ROM=../../'+label+'/'+k+'.hex','LIMIT=3000000']+[x+'='+y for x,y in zip(['E0','E1','M0','M1'],loops[1]+loops[2])]
  if isx:
   f=label+'.f';P(f).write_text('SEHTAG '+' '.join('-testplusarg '+x for x in args)+' -runall\n')
   run([shutil.which('xsim.bat'),'-f',f],out/'sim.log')
  else:run(['vvp','-n','SEHTAG.sim',*['+'+x for x in args]],out/'sim.log')
  print([l for l in (out/'sim.log').read_text().splitlines() if l.startswith(('D3 ','PC '))],flush=True)
P('bench.c').write_text(c)

