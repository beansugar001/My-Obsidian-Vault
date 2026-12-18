from pathlib import Path as P
import zipfile,os,sys,shutil,re,csv,hashlib
a=P('waveD4').resolve();a.mkdir(exist_ok=True)
with zipfile.ZipFile('TIV_D4.zip') as f:f.extractall(a)
os.chdir(a/'TIV_D4/engine');sys.path.insert(0,os.getcwd())
from build import *
p=P('tb.v')
p.write_text(p.read_text().replace('dut.d3_data);\\n   end','dut.d3_data);\\n   end').replace('m0_req,s2_we,dut.d3_addr,dut.d3_data);','m0_req,s2_we,dut.d3_addr,dut.d3_data,dut.freeze,dut.mc_stall,dut.sec_stall_cnt,dut.lifecycle);').replace('always @(posedge clk) if(rst) begin','''integer allwait=0;
always @(posedge clk) if(rst) begin
 if(dut.sec_stall_cnt !== allwait)$fatal(1,"cumulative mismatch");
 if(dut.freeze)allwait=allwait+1;
''').replace(' $display("ATTR',' $display("ENDCOUNT cumulative=%0d",dut.sec_stall_cnt);\n $display("ATTR'))
design('SEHTAG')
rows=[]
for i,n in [(0,100),(2,100),(6,100),(1,100),(3,100),(7,100),(4,100),(0,1000),(2,1000)]:
 k=compile_c(False,i,n,10)
 log=a/(cases[i]+str(n)+'.log')
 log.write_text('')
 run(['vvp','-n','SEHTAG.sim','+ROM='+k+'.hex','+LIMIT=2000000','+TRACE'],log)
 with zipfile.ZipFile(log.with_suffix('.zip'),'w',8) as z:
  for f in ['micro.vcd',k+'.hex',k+'.dis',k+'.c']:z.write(f)
 q={u:int(v) for u,v in re.findall(r'(\w+)=(\d+)',log.read_text())}
 assert q['pre']==q['sec0']==q['init_warm'] and q['empty_wait']==0 and q['frozen']==q['delta']==q['stalls'] and q['ok']==1 and q['faults']==0
 b=q['pre'];c=q['stalls'];d=q['cumulative']
 print(cases[i],n,b,c,d,flush=True)
 rows.append(dict(case=cases[i],N=n,pre=b,loop=c,tail=d-b-c,formal=c/n,reset_to_end_snapshot=(b+c)/n,reset_to_done=d/n))
 with (a/'windows.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)

