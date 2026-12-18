from pathlib import Path as P
import csv,hashlib,zipfile,sys,json,shutil
a=P('TIV_D5');e=a/'engine'
def read(p):return p.read_text(encoding='utf8')
def put(p,s):p.write_text(s,encoding='utf8')
s=zipfile.ZipFile('TIV_D5.zip').read('TIV_D5/engine/dispatch.py').decode().replace('\r\n','\n').replace('else (0x20000000 if n%2 else 0)),q)','else ((0x20000000+(245*64 if orig==9 else 0)) if n%2 else 0)),q)')
s=s.replace("if stage=='selftest' and not x:run", "if stage=='selftest' and not x:run")
s=s.replace("else:sim(m,k,log,x)", """elif x and i==8 and kind=='C' and r==1 and m=='SEHTAG':
       opts=m+'_'+k+'_wave.f'
       P(opts).write_text(m+' -testplusarg ROM='+k+'.hex -testplusarg LIMIT=300000000 -tclbatch wave.tcl\\n')
       run([shutil.which('xsim.bat'),'-f',opts],log)
       check(P('allocation.vcd').stat().st_size>500,'missing VCD')
      else:sim(m,k,log,x)""")
s=s.replace(" save(root/'stall_windows.csv',windows)", """ save(root/'stall_windows.csv',windows)
 events=[]
 for t in entries:
  if t['mode']=='BASE':continue
  for line in (root/t['log']).read_text(errors='replace').splitlines():
   if line.startswith(('A5 ','F5 ','M5 ')):
    events.append(dict(mode=t['mode'],scenario=t['scenario'],kind=t['kind'],trial=t['trial'],source=t['log'],event=line[:2],fields=line[3:]))
 save(root/'events.csv',events)""")
s=s.replace("if stage=='full':check","if stage=='full':check")
s=s.replace("if stage=='selftest':return","if stage=='selftest':return")
s=s.replace("check(sha(a/path)==h,path)","check(sha(a/path)==h,path)")
s=s.replace("  for p in [a/'seal.json',a/'00_README.md']", "  for p in [a/'seal.json',a/'00_README.md',a/'manifest.csv']")
s=s.replace("if action=='recover':", "if action=='recover':")
s=s.replace("and not set(p.parts)", "and not set(p.parts)")
s=s.replace("if stage=='selftest' or not audit:raise","if stage=='selftest' or not audit:raise")
put(e/'dispatch.py',s)
put(e/'wave.tcl',"""open_vcd allocation.vcd
log_vcd [get_objects /d3/clk /d3/rst /d3/dut/start /d3/dut/hat_enable /d3/dut/finish_op /d3/dut/freeze /d3/dut/hat_valid /d3/dut/sec_stall_cnt /d3/dut/u_hat/u_hat_par/state /d3/dut/u_hat/u_hat_par/free_index /d3/dut/u_hat/u_hat_par/pool_idx_comb /d3/dut/u_hat/u_hat_par/pool_found_comb]
run 5 us
close_vcd
run all
quit
""".replace('get_objects /','get_objects {/').replace('pool_found_comb]','pool_found_comb}]'))
sys.path.insert(0,str(e.resolve()))
from build import cases,modes
with (a/'manifest.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['mode','scenario','kind','hex','warm','targets','rounds','sha256'])
 for m in modes:
  for i,name in cases.items():
   if m=='BASE' and i in [2,3,11] or m=='W8' and i not in [4,8,9]:continue
   for kind in ['C','ctrl','solo']:
    k=('BASE' if m=='BASE' else 'SEHTAG')+name+'_'+kind+'.hex'
    w.writerow([m,name,kind,k,0 if i==4 else 9000 if i in (1,3,7) else 1000,100000,20,hashlib.sha256((a/'ROM_100k'/k).read_bytes()).hexdigest()])
if P('docs5.py').exists():exec(read(P('docs5.py')))
put(a/'seal.json',json.dumps({p.relative_to(a).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in a.rglob('*') if p.is_file() and p.name!='seal.json'}))
with zipfile.ZipFile('TIV_D5_release.zip','w',8) as z:
 for p in a.rglob('*'):
  if p.is_file():z.write(p,p)


