from pathlib import Path
import sys,os,subprocess,json,csv,shutil,difflib,hashlib,time
root=Path(__file__).resolve().parents[1]
D=[root]+[next(root.glob('%02d_*'%i)) for i in range(1,14)]
sys.path.insert(0,str(D[4]))
from model import *
binpath=Path(os.getenv('IV_BIN',r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin'))
os.environ['PATH']=str(binpath)+os.pathsep+os.environ['PATH']
core=D[3]/'core';hist=D[2];rev=hist/'revised_rtl'
hat='mcu_memory_security.v';handler='memory_security_instruction_handler.v';system='mcu_security_system.v'
h3=next(rev.glob('rev3*/*.v'));h4=next(rev.glob('rev4*/*.v'))
def put(p,s):p.write_text(s,encoding='utf8')
def js(p,v):put(p,json.dumps(v,ensure_ascii=False,indent=1))
def run(folder,cmd,name):
 cmd=list(map(str,cmd))
 with (folder/'commands.txt').open('a',encoding='utf8') as f:print(subprocess.list2cmdline(cmd),file=f)
 with (folder/(name+'.log')).open('wb') as o,(folder/(name+'.err')).open('wb') as e:
  subprocess.run(cmd,cwd=folder,stdout=o,stderr=e,check=True,timeout=600)
def simulate(folder,src,top,args=[]):
 run(folder,['iverilog','-g2012','-I',core,'-s',top,'-o','sim.vvp',*src],'compile')
 run(folder,['vvp','sim.vvp',*args],'raw')
def prepare(folder):
 folder.mkdir(parents=True,exist_ok=True)
 prefix=(hist/'latency/tb_table_x_latency_sys.v').read_text().split('    task hard_reset')[0].replace(".ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)",".ptr_query_addr_i(addr), .ptr_query_en_i(req)")
 body=(D[5]/'body.sv').read_text().replace("snap=oldref?", "snap=op==0?0:oldref?")
 decl,body=body.split('guard g(')
 put(folder/'bench.sv',prefix.replace('    mcu_security_system dut',decl+'    mcu_security_system dut')+'guard g('+body)
def test(mode,out):
 folder=out/mode;prepare(folder)
 seq=generate(mode)
 put(folder/'ops.txt',''.join(t[0]+'\n' for t in seq))
 with (folder/'expected.jsonl').open('w') as f:
  for _,group,stage,e in seq:print(json.dumps([group,stage,e],separators=(',',':')),file=f)
 sources=[core/hat,core/handler] if mode=='orig' else [h3,h4]
 simulate(folder,[*sources,core/system,D[5]/'guard.sv','bench.sv'],'tb_table_x_latency_sys')
 diffs=[];n=0
 with (folder/'raw.log').open() as f,(folder/'actual.csv').open('w',newline='') as o,(folder/'edges.csv').open('w') as z:
  print('n,clock,lat,handler,hat,index,enable,valid,error,result,qc,bitmap',file=z)
  w=csv.writer(o);w.writerow(['group','stage','T1','T2','match',*fields])
  for line in f:
   if line.startswith('EDGE,'):z.write(line[5:])
   if not line.startswith('ROW,'):continue
   parts=line.strip().split(',')[1:];assert len(parts)==len(fields)
   obs=dict(zip(fields,map(int,parts)))
   _,group,stage,e=seq[n];n+=1
   diff=check(obs,e)
   if diff:diffs.append([n,group,stage,diff])
   w.writerow([group,stage,obs['he']-obs['hs']+1 if obs['hs'] and obs['he'] else '',obs['end']-obs['start']+1,int(not diff),*parts])
 assert n==len(seq)
 js(folder/'diff.json',diffs)
 print(mode,n,len(diffs),str(diffs[:1])[:280],flush=True)
def historical(out):
 for i,h in enumerate([core/hat]+[next(rev.glob('rev%d*/*.v'%k)) for k in range(1,4)]):
  f=out/('v'+str(i));f.mkdir(exist_ok=True,parents=True)
  simulate(f,[h,hist/'tb/tb_table_x_suite.v'],'tb_table_x_suite',['+VCD=trace.vcd'])
  print(i,[s for s in (f/'raw.log').read_text().splitlines() if 'SUMMARY' in s])
if __name__=='__main__':
 out=Path(sys.argv[1]).resolve();out.mkdir(exist_ok=True,parents=True)
 put(out/'python.txt',sys.version)
 run(out,['iverilog','-V'],'iv');run(out,['vvp','-V'],'vvp')
 for m in sys.argv[2:] or ['hist','func','orig','control','stress','perf']:
  if m=='hist':historical(out)
  else:test(m,out)

