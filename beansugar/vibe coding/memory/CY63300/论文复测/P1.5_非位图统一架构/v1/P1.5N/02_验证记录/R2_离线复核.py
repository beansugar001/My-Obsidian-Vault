"""P15N R2 offline inspection only. No simulator. Fixtures do not constitute experiment results."""
import sys, json, csv, hashlib, zipfile, re, collections, ast
from pathlib import Path
from unittest.mock import patch
root,arch,archive=map(Path,sys.argv[1:4])
sys.path.insert(0,str(root/'engine/common'))
import runner as rr, collector, env_check
tasks=json.loads((root/'config/tasks.json').read_text())['tasks']
print('R2',hashlib.sha256(archive.read_bytes()).hexdigest(),env_check.verify_sha256sums())
print('task count',len(tasks),'unique',len(set(t['id'] for t in tasks)),'smoke',sum(bool(t.get('smoke')) for t in tasks))
print('modes',dict(collections.Counter(t['mode'] for t in tasks)))
raw=list(csv.DictReader((arch/'03_输入核验.csv').open(encoding='utf-8-sig')))
img=root/'engine/table08/images'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
issues=[]
for p in (root/'engine').rglob('*.hex'):
 b=b''.join(int(w,16).to_bytes(4,'little') for w in p.read_text().split())
 x=p.with_suffix('.bin').read_bytes()
 if x!=b[:len(x)] or not p.with_suffix('.elf').exists():issues.append(p.name)
print('hex/bin pairs',len(list((root/'engine').rglob('*.hex'))),'diff',issues)
print('archive checks',sum(sha(row[key])==row[val] for row in raw for key,val in [('入口源码','入口SHA256'),('匹配BIN','固件SHA256'),('历史采样JSON','采样SHA256')]),'/54')
bad=[]; count=0
for t in tasks:
 if t['mode']!='bench':continue
 fn=t['img'];p=img/(fn+'.bin');w=[x for x in raw if x['镜像任务']==fn]
 assert sha(p)==w[0]['固件SHA256']
 assert int.from_bytes(p.read_bytes()[t['park']:t['park']+4],'little')==0x6f
 j=json.loads(Path(w[0]['历史采样JSON']).read_text(encoding='utf-8-sig'))
 mb=j.get('raw_mb_words_hex',j.get('raw_words_hex',[]))
 ex=j.get('raw_ex_words_u32',[])
 obs={**{'M'+str(k):int(v,16) for k,v in enumerate(mb[:16])},**{'E'+str(k):v for k,v in enumerate(ex[:16])}}
 for k,v in t['check'].items():
  count+=1
  if obs.get(k)!=v:bad.append((fn,k,obs.get(k),v))
 for idx,f,u,target,_ in t['items']:
  row=raw[idx-1]
  if (obs.get(f),u,target)!=(int(row['历史样片总周期']),int(row['单位数']),float(row['论文参考单位周期'])):bad.append((fn,f,obs.get(f),row['历史样片总周期'],u,row['单位数'],target,row['论文参考单位周期']))
print('14 images equal archived binaries; 14 park instructions OK; check fields',count,'and 18 item mappings; deviations',bad)
# Isolated harness. No calls to any external tool. No writes inside the delivered package.
out=Path(__file__).parent/'UNIT_ONLY';out.mkdir(exist_ok=True)
def test(t,log,sm=False):
 with patch.object(rr,'ensure_snapshot',return_value=out),patch.object(rr,'run_cmd',return_value=(0,log,0)),patch.object(rr.subprocess,'run',side_effect=RuntimeError('subprocess blocked')):
  return rr.execute_task(t,{'xsim':'DISABLED'},out,sm,{'min_free_gb':0})
def first(mode):return next(t for t in tasks if t['mode']==mode)
print('PARSER UNIT ONLY - NO SIMULATION, NO EXPERIMENTAL DATA')
for t in tasks:
 if t['mode'] in ('offline_t9','hw_synth'):continue
 for sm in ([True,False] if t.get('smoke') else [False]):
  res=test(t,'',sm);gf=out/'runs'/t['id']/'go.f'
  rom=Path(re.search(r'ROM=(.*?) -testplusarg',gf.read_text()).group(1))
  assert rom.is_file(),rom
print('Generated all formal and smoke ROM references: OK')
print('no optional tool ->',test(first('offline_t9'),'')['status'], 'smoke required?',first('offline_t9')['smoke'])
for mode in ['iv','fifo','alloc','lookup','mc']:
 res=test(first(mode),'SIM_PASS \n')
 print('truncated log',mode,'without REGION_END or N_DONE ->',res['status'],'measured',repr(res.get('measured')))
t=first('irq')
s='T7_SUMMARY fw_pass=1 req=1 resp=1 complete=1 lost=0 dup=0 timeout=0 deadline_miss=0 faults=0 xz=0'
v=test(t,s)
print('IRQ 1/100000, 0 latency records ->',v['status'],v['note'])

from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO
import shutil, validators as v,model_mc
def pack(label,data,smoke=True):
 with TemporaryDirectory(dir=out) as u:
  u=Path(u)
  for sub in ('config','manifests'):shutil.copytree(root/sub,u/sub)
  stage='SMOKE' if smoke else 'FULL'
  folder='smoke' if smoke else 'formal'
  f=u/'work'/folder;f.mkdir(parents=True)
  (f/'state.json').write_text(json.dumps({'tasks':data}))
  with patch.object(collector,'ROOT',u),redirect_stdout(StringIO()):
   try: fn=collector.build_return_zip(stage=stage,work_subdir=folder)
   except Exception as ex:
    fn=next((u/'RETURN').glob('*.zip'))
    with zipfile.ZipFile(fn) as z:
     fail=str(ex);files=[i.split('/')[-1] for i in z.namelist()]
    return f'{label} ERROR {fail} left {fn.name} containing {files}'
  with zipfile.ZipFile(fn) as z:
   assert z.testzip()==None
   rv=json.loads(z.read(next(x for x in z.namelist() if x.endswith('/summary.json'))))
   mn=next(x for x in z.namelist() if x.endswith('SHA256SUMS.txt'))
   for line in z.read(mn).decode().splitlines():
    h,rel=line.split('  ',1); assert hashlib.sha256(z.read(mn.split('/')[0]+'/'+rel)).hexdigest()==h
   tabs={i.split('/')[-1]:len(z.read(i).splitlines())-1 for i in z.namelist() if '/tables/' in i}
   return f"{label} {rv['overall_status']} {rv['counts']} rows {tabs}"
print('P99 N=100000 data 1..100000: ',v.p99_exact(list(range(1,100001))))
print('off hw',test(first('hw_synth'),'')['status'])
print('historical logs replay only; NOT A NEW SIMULATION')
hist=Path('D:/CY_SIM/P15M')
h12=hist/'06_m4_cross'
hist4=hist/'04_m3_cand/sim_M3_HAT_G0'
for i in (1,2,3,4,6,7,8,9):
 txt=(hist4/f'run_m4_seh_r{i}.txt').read_text(errors='replace')
 ans=v.validate_iv(txt,i,False,1)
 print('R'+str(i),'M trace',ans['status'],ans.get('details'), 'raw counters',[(a['d_alloc_sec'],a['d_free_sec'],a['d_csr_7c3']) for a in v.parse_regions(txt)])
for p in h12.glob('sim_mc*/run_t14*.txt'):
 cap,pol=map(int,re.match(r'sim_mc(\d+)_p(\d+)',p.parent.name).groups())
 ans=v.validate_mc(p.read_text(errors='replace'),cap,pol,int(pol==4),16,512,None,next(p.parent.glob('mc_*.csv')),model_mc.py_metacache_sim)
 print('M XIV',p.name,ans['status'],ans['note'])
for p in h12.glob('sim_cap*/run_t12*.txt'):
 cap,occ=map(int,re.search(r't12_(\d+)_occ(\d+)',p.name).groups())
 t=next(t for t in tasks if t['mode']=='alloc' and t['hat']==cap and t['occ']==occ)
 ans=v.validate_t12(p.read_text(errors='replace'),'alloc',cap,t['live'],1,t['paper'],p.parent/p.name.replace('run_','ops_').replace('.txt','.csv'))
 print('M XII',t['id'],ans['status'],ans.get('details'))
print('PARSER AND PACKER FIXTURES ONLY. NO SIMULATOR OUTPUT CREATED.')
sm={t['id']:{'status':'PASS'} for t in tasks if t.get('smoke')}
print(pack('status only',sm))
# synthetic counters chosen solely to check serialization of heterogeneous records, not measurements
lk=next(t for t in tasks if t['mode']=='lookup' and t.get('smoke'))
al=next(t for t in tasks if t['mode']=='alloc' and t.get('smoke'))
for smoke in [True,False]:
 n=256 if smoke else 100000
 f=out/'runs'/al['id']; f.mkdir(exist_ok=True,parents=True)
 (f/'ops.csv').write_text('in_region,live_before,q_before,failed,ex_lat_incl,groups\n1,230,0,0,111,15\n')
 x=test(lk,f'REGION_END mbox0={n*5} mbox1={n} mbox2={n} mbox3=256 mbox4=64\nSIM_PASS cyc=1\nN_DONE\n',smoke)
 y=test(al,'REGION_END mbox0=112 mbox1=536870912 mbox2=230 mbox3=256 mbox4=0\nSIM_PASS cyc=1\nN_DONE\n',smoke)
 print('XII validated',lk['id'],x['status'],al['id'],y['status'])
 flags=sm.copy() if smoke else {t['id']:{'status':'PASS' if t['mode']!='hw_synth' else 'SKIPPED'} for t in tasks}
 flags[lk['id']]=x;flags[al['id']]=y
 print(pack('mixed XII '+str(smoke),flags,smoke))
 # diagnostic in memory only, no changes to R2
 def union_csv(rows):
  stream=StringIO()
  w=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for a in rows for k in a)))
  w.writeheader();w.writerows(rows);return stream.getvalue().encode('utf-8-sig')
 with patch.object(collector,'_csv_bytes',union_csv):
  print(pack('same inputs, diagnostic union of columns '+str(smoke),flags,smoke))
s='T7_SUMMARY fw_pass=1 target=5 req=5 resp=5 complete=5 lost=0 dup=0 timeout=0 deadline_miss=0 faults=0 xz=0 bg_chk=0xabc'
print('IRQ five identical event IDs for 5 required',v.validate_irq('N7_READ id=1 delta=1\n'*5+s,5)['status'])
print('IV invalid mbox1=x, mbox4=x',v.validate_iv('REGION_END mbox0=200000 mbox1=x mbox2=100000 mbox4=x\nSIM_PASS cyc=1\nN_DONE\n',1,True,100000)['status'])
print('MC mandatory trace path missing:',v.validate_mc('REGION_END d_mc_hit=256 d_mc_miss=0 mbox0=512 mbox1=256\nSIM_PASS cyc=1\nN_DONE\n',8,4,1,16,256,None,out/'absent.csv',model_mc.py_metacache_sim))
bdata={}
for t in tasks:
 if t['mode']!='bench':continue
 row=next(x for x in raw if x['镜像任务']==t['img'])
 j=json.loads(Path(row['历史采样JSON']).read_text(encoding='utf-8-sig'))
 m=[int(x,16) for x in j.get('raw_mb_words_hex',j.get('raw_words_hex',[]))]
 ex=j.get('raw_ex_words_u32',[])
 pairs=''.join(f"M{i}={m[i]:08x} E{i}={(ex[i] if i<len(ex) else 0):08x}\n" for i in range(16))
 result=v.validate_bench('BENCH_END \n'+pairs,t,False)
 bdata[t['id']]=result
 if t['img']=='FW01':print('FW01 zero cycles',v.validate_bench('BENCH_END \n'+re.sub(r'M8=\w+','M8=00000000',pairs),t,False)['status'])
print('14 real historical board mailboxes (unused words padded for parser only)',[k for k,vv in bdata.items() if vv['status']!='PASS'])
print(pack('bench isolated historical data only',bdata,False))
print('units',[(ix,v.convert_16mhz_perf(ix,cy)) for ix,cy in [(1,8),(9,6400000),(17,950000)]])
print('Boundary test -- pure arithmetic using test records; no measured latency')
z=v.validate_t12('REGION_END mbox0=520010 mbox1=100000 mbox2=100000\nSIM_PASS cyc=1\nN_DONE\n','lookup',128,0,100000,4.0)
print('lookup exact deviation=5.0025%, parser result',z)
print('server.json hash pinned', 'config/server.json' in (root/'SHA256SUMS.txt').read_text())
print('FIFO episodes',first('fifo')['episodes'])
print('bench smoke count',sum(t.get('smoke',False) and t['mode']=='bench' for t in tasks))
print('No Vivado or XSim launched. Unit test ZIPs are temporary and not for use as evidence of measured performance.')

