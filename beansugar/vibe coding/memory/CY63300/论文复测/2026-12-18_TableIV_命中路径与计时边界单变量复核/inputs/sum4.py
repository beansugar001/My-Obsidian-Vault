from pathlib import Path as P
import shutil,re,hashlib,subprocess as sp,sys,csv,json
e=P('cost4_evidence')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def cp(p,d):d.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(p,d)
def table(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if not (e/'inputs').exists():
 for n in ('counter4.py','window4.py','extra4.py','policy4.py','sum4.py','TIV_D3.zip','IVpage9.txt','IVpage10.txt'):
  cp(P(n),e/'inputs'/n)
 for label,marker in [('XSim','cost_path_xsim'),('Icarus','cost_path_icarus'),('flags','cost_path_flags'),('window','cost_path_window'),('policy','cost_path_pol')]:
  s=P(P(marker).read_text().strip())
  for n in s.glob('*/sim.log'):
   shutil.copytree(n.parent,e/label/n.parent.name,dirs_exist_ok=True)
  for p in (s/'TIV_D3/engine').iterdir():
   if p.suffix in ('.f','.txt','.log','.v','.lst','.py'):cp(p,e/label/'engine'/p.name)
 for n,p in [('hex_encoding','flag_fail4'),('truncated','interrupted4')]:
  for log in P(P(p).read_text().strip()).glob('*/sim.log'):cp(log,e/'excluded'/n/'sim.log')
 cp(P('extra4_failed.py'),e/'excluded/hex_encoding/extra4_failed.py')
 (e/'inputs/pdf.sha256').write_text(sha(P(r'D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf'))+' TDSC-2026-05-2160_Main_Manuscript.pdf')
 for p in ('microbench/instruction_latency.c','common/perf_counter.h'):
  assert (e/'author'/p).read_text()==(P('TIV_D3/engine/reference')/p).read_text()
rows=[];author=[]
for label,total in [('XSim',4),('Icarus',10),('flags',3),('window',2),('policy',2)]:
 logs=sorted((e/label).glob('*/sim.log'));assert len(logs)==total,(label,len(logs))
 for p in logs:
  s=p.read_text(errors='replace');case=p.parent.name.rstrip('0123456789');n=int(p.parent.name[len(case):])
  v={}
  for k in ('PC','D3','TB','CHECK'):
   l=re.findall('^'+k+' (.*)$',s,re.M);assert len(l)==1,p
   v.update({k:int(t) for k,t in re.findall(r'(\w+)=(\S+)',l[0])})
  assert v['n']==v['ec']==v['mc']==n and v['ok']==1 and v['faults']==v['delta']==v['stalls']==v['frozen']==0 and v['gross']-v['empty']==v['net'] and v['empty_tb']==v['empty'],p
  assert v['checked']==v['heap']==(0 if case=='control' else n),p
  if label!='window':assert v['hits']==v['checked'] and v['misses']==0
  assert v['sink']==dict(orig=n+1000,control=n+1000,read=1000,assign=1,store=0)[case]
  pc=(v['ml']-v['mf'])-(v['el']-v['ef'])
  rows.append(dict(group=label,case=case,net_per_iter=v['net']/n,pc_per_iter=pc/n,window_delta=v['net']-pc,log=p.relative_to(e).as_posix(),**v))
  author.append(dict(test=case,config=label,seed=n,iterations=n,cycles=v['net'],mc_hit=v['hits'],mc_miss=v['misses'],stall=v['stalls'],**{'pass':1}))
table(e/'cycles.csv',rows)
for p in ('microbench/instruction_latency.c','common/perf_counter.h'):
 assert (e/'author'/p).read_bytes().replace(b'\r\n',b'\n')==(P('TIV_D3/engine/reference')/p).read_bytes().replace(b'\r\n',b'\n')
with (e/'author_input.csv').open('w',encoding='utf8',newline='') as h:
 a=csv.DictWriter(h,fieldnames=author[0]);a.writeheader();a.writerows(author)
sp.run([sys.executable,str(e/'author/scripts/parse_results.py'),str(e/'author_input.csv'),'--out',str(e/'author_output.csv')],check=True)
out=list(csv.DictReader((e/'author_output.csv').open()))
assert len(out)==len(rows)==21
for r in out:
 v=next(x for x in rows if (x['case'],x['group'],x['n'])==(r['test'],r['config'],int(r['seed'])))
 assert float(r['cycles_per_op'])==v['net_per_iter']
print([(v['case'],v['net_per_iter'],v['pc_per_iter'],v['window_delta']) for v in rows[:4]])
for v in rows[:4]:
 assert v['pc_per_iter']==next(r['pc_per_iter'] for r in rows if r['group']=='Icarus' and r['case']==v['case'] and r['n']==1000)

