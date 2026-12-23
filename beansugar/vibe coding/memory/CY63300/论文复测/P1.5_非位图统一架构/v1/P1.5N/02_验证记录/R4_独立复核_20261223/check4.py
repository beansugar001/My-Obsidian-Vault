"""P15N R4 offline inspection only. No simulator. Fixtures do not constitute experiment results."""
import sys, json, csv, hashlib, zipfile, re, collections, ast
from pathlib import Path
from unittest.mock import patch
root,arch,archive=map(Path,sys.argv[1:4])
sys.path.insert(0,str(root/'engine/common'))
import runner as rr, collector, env_check
tasks=json.loads((root/'config/tasks.json').read_text())['tasks']
print('R4',hashlib.sha256(archive.read_bytes()).hexdigest(),env_check.verify_sha256sums())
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
   if 'table12_summary.csv' in tabs:
    l=next(i for i in z.namelist() if i.endswith('/table12_summary.csv'))
    lines=list(csv.DictReader(StringIO(z.read(l).decode('utf-8-sig'))))
    assert set(i['mode'] for i in lines)=={'lookup','alloc'}
    for i in lines:
     assert all(i[k] for k in (('n','sw_net') if i['mode']=='lookup' else ('live_before','q_before','groups','ex_lat','sw_cyc')))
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

s='T7_SUMMARY fw_pass=1 target=5 req=5 resp=5 complete=5 lost=0 dup=0 timeout=0 deadline_miss=0 faults=0 xz=0 bg_chk=0xabc'
print('IRQ five identical event IDs for 5 required',v.validate_irq('N7_READ id=1 delta=1\n'*5+s,5)['status'])
print('IV invalid mbox1=x, mbox4=x',v.validate_iv('REGION_END mbox0=200000 mbox1=x mbox2=100000 mbox4=x\nSIM_PASS cyc=1\nN_DONE\n',1,True,100000)['status'])
print('MC mandatory trace path missing:',v.validate_mc('REGION_END d_mc_hit=256 d_mc_miss=0 mbox0=512 mbox1=256\nSIM_PASS cyc=1\nN_DONE\n',8,4,1,16,256,None,out/'absent.csv',model_mc.py_metacache_sim,require_model=True))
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

print('Additional isolated checks on R4, no XSim')
import subprocess, importlib.util
tools=env_check.detect_tools()
def loadmod(p):
 spec=importlib.util.spec_from_file_location(p.stem,p)
 mod=importlib.util.module_from_spec(spec)
 spec.loader.exec_module(mod)
 return mod
fig=loadmod(root/'engine/figures/run_fig6_fig7_byos.py')
if tools['objdump'] and Path(tools['objdump']).exists():
 for idx in range(1,15):
  elf=img/f'FW{idx:02}.elf'
  result=fig.t9.analyze_elf(elf,tools['objdump'],tools['size'])
  dis=subprocess.check_output([tools['objdump'],'-d','-j','.text',str(elf)],text=True,errors='replace')
  sz=subprocess.check_output([tools['size'],'-A',str(elf)],text=True,errors='replace')
  section=int(re.search(r'(?m)^\.text\s+(\d+)',sz)[1])
  dropped=[]; n=0; data=False
  for line in dis.splitlines():
   mm=re.match(r'^[0-9a-f]+\s+<([^>]+)>:',line)
   if mm:data=bool(fig.t9.DATA_SYM_PAT.search(mm.group(1)))
   if data:continue
   m=re.match(r'^\s+([0-9a-f]+):\s+([0-9a-f]{8})\s+(\S+)',line)
   if not m or m[3].startswith('0x') or m[3] in fig.t9.DATA_MNEM or m[2]=='00000000':continue
   n+=1
   mm=re.match(r'^\s+[0-9a-f]+:\s+([0-9a-f]+(?:\s+[0-9a-f]+)*)\s+(\S+)',line)
   if mm and len(mm[1].replace(' ',''))!=8:dropped.append(m[1]+' '+m[3])
  print(elf.name,'R4 text, size -A .text:',result['text_bytes'],section,'R4 count, fixed width parser with same exclusions:',result['static_insns_rv32im'],n,'old regex dropped:',dropped)
 with TemporaryDirectory(dir=out) as u:
  f=Path(u);(f/'work/spec_byos').mkdir(parents=True);(f/'engine/figures').mkdir(parents=True)
  (f/'engine/figures/fig6_fig7_manifest.json').write_text(json.dumps({'benchmarks_9':['unit_test_only']}))
  for suffix in ['base','sehtag']:shutil.copyfile(img/'FW01.elf',f/f'work/spec_byos/unit_test_only_{suffix}.elf')
  with patch.object(fig,'ROOT',f),patch.object(sys,'argv',['unit',tools['objdump'],tools['size']]):
   try:fig.main()
   except Exception as ex:print('Fig7 input interface only',type(ex).__name__,str(ex))
for a,b in [(4.2,4),(3.8,4),(4.2001,4),(3.7999,4),(10.5,10),(9.5,10)]:
 print('exact boundary test',a,b,v.calc_diff(a,b))
with TemporaryDirectory(dir=out) as u:
 f=Path(u)
 for sub in ('config','manifests'):shutil.copytree(root/sub,f/sub)
 with patch.object(collector,'ROOT',f),patch.object(zipfile.ZipFile,'writestr',side_effect=OSError('unit test only')):
  try:collector.build_return_zip()
  except OSError:print('forced write error, remaining files',list((f/'RETURN').iterdir()))
 with patch.object(env_check,'ROOT',f):
  shutil.copyfile(root/'SHA256SUMS.txt',f/'SHA256SUMS.txt')
  p=f/'config/server.json';p.write_text(p.read_text().replace('"max_workers": 4','"max_workers": 2'))
  print('Changing workers alone, config hash mismatch:',[s for s in env_check.verify_sha256sums()['mismatches'] if 'config/server.json' in s])
print('Joint CSV serialization test with archived records & explicit test-only status and counts')
mock=dict(flags)
mock.update(bdata)
for t in tasks:
 if t['mode']=='mc' and t['ws']==16:
  folder=h12/('sim_mc%d_p%d'%(t['mc'],t['pol']))
  mock[t['id']]=v.validate_mc(next(folder.glob('run_t14*.txt')).read_text(errors='replace'),t['mc'],t['pol'],t['hot'],16,512,t.get('paper'),next(folder.glob('mc_*.csv')),model_mc.py_metacache_sim,require_model=True)
 if t['mode']=='iv' and not t['base'] and t['row'] in [1,2,3,4,6,7,8,9]:
  mock[t['id']]=v.validate_iv((hist4/f"run_m4_seh_r{t['row']}.txt").read_text(errors='replace'),t['row'],False,1)
 if t['mode']=='lookup':mock[t['id']]=test(t,f"REGION_END mbox0=500000 mbox1=100000 mbox2=100000 mbox3={t['hat']} mbox4=64\nSIM_PASS cyc=1\nN_DONE\n")
 if t['mode']=='alloc':
  f=out/'runs'/t['id']
  (f/'ops.csv').write_text('in_region,live_before,q_before,failed,ex_lat_incl,groups\n1,%d,0,0,111,15\n'%t['live'])
  mock[t['id']]=test(t,f"REGION_END mbox0=112 mbox1=536870912 mbox2={t['live']} mbox3={t['hat']} mbox4=0\nSIM_PASS cyc=1\nN_DONE\n")
 if t['mode']=='fifo':
  one='REGION_END mbox0=800 mbox1=8\nREGION_END mbox0=111 mbox1=1\nREGION_END mbox0=112 mbox1=1 mbox2=1 mbox3=1\nSIM_PASS cyc=1\n'
  mock[t['id']]=v.validate_fifo(one*t['episodes']+'N_DONE\n',t['episodes'])
print(pack('mixed test-only, not actual results',mock,False))

for t in tasks:
 if t['mode']=='mc' and t['ws']!=16:
  mock[t['id']]=v.validate_mc('REGION_END mbox0=444444 mbox1=100000 d_mc_hit=12345 d_mc_miss=87655\nSIM_PASS cyc=1\nN_DONE\n',t['mc'],t['pol'],t['hot'],t['ws'],100000,t.get('paper'))
print(pack('all table shapes (status and CSV test ONLY)',mock,False))
print('All status-only and artificial fixtures were confined to isolated tests; no values should be interpreted as R4 measurements.')

print('Table IV embedded batch lengths. Test via actual packaged ELFs and validation only')
for elf in sorted((root/'engine/table04/prebuilt').rglob('*.elf')):
 if '_sm.' in elf.name: continue
 dis=subprocess.check_output([tools['objdump'],'-d',str(elf)],text=True,errors='replace')
 print(elf.name,[ln.strip() for ln in dis.splitlines() if re.search(r'186[0-9a-f]{2}\b',ln)])
for i in (3,4,7,9):
 txt=(hist4/f'run_m4_seh_r{i}.txt').read_text(errors='replace')
 print('P15M replay with R4 actual formal threshold',i,v.validate_iv(txt,i,False,100000))
for a,b in [('x','0'),('0','x'),('0','1')]:
 print('IV BASE mandatory fields',a,b,v.validate_iv(f'REGION_END mbox0=200000 mbox1={a} mbox2=100000 mbox4={b}\nSIM_PASS cyc=1\nN_DONE\n',1,True,100000)['status'])


print('R4 EXTENDED TESTS, log mutations are isolated in memory and are not measurements.')
import os
cfg=json.loads((root/'config/server.json').read_text())
for i in (1,5,6,10):
 t=next(t for t in tasks if t['mode']=='iv' and not t['base'] and t['row']==i)
 real=(hist4/f'run_m4_seh_r{i}.txt').read_text(errors='replace')
 counters={1:['d_alloc','d_alloc_hit','d_alloc_first_ex','d_alloc_ex'],5:['d_free_err','d_fault','free_err','faults'],6:['d_mc_hit','d_mc_miss'],10:['d_fault','d_trap','faults','traps','trap_rets']}[i]
 print('Original P15M counts',i,[{k:r.get(k) for k in counters+['mbox2']} for r in v.parse_regions(real)])
 for variant,txt in [('unaltered',real),('counter_zero',re.sub(r'\b('+'|'.join(counters)+r')=\d+',r'\g<1>=0',real)),('no_end',real.replace('N_DONE',''))]:
  res=test(t,txt)
  print('IV replay',i,variant,res['status'],res.get('note','')[:115])
  if variant=='unaltered': assert res['status']=='PASS'
for i in range(1,11):
 for base in ([False,True] if i in [1,2,3,4,8,9] else [False]):
  real=(hist4/f'run_m4_seh_r{i}.txt').read_text(errors='replace')
  # use historical lines as parsing fixtures only (including BASE field tests)
  assert v.validate_iv(real,i,base,1)['status']=='PASS'
  if base or i>=5:assert v.validate_iv(real,i,base,1)['details']['ex_lat'] is None
  for key in ('mbox0','mbox1','mbox2','mbox4'):
   for val in ['x','X','z','Z','3x7','bad','',None]:
    j=real.rfind('REGION_END')
    txt=real[:j]+re.sub(key+r'=\S+',key+'='+val if val!=None else '',real[j:],count=1)
    ans=v.validate_iv(txt,i,base,1,task_id='TEST')
    assert ans['status']=='FAIL' and ans.get('measured') is None and ans['error_detail']['field']==key,(i,base,key,val)
print('IV malformed-value tests: 16 modes x 4 fields x 8 invalid forms = 512 rejected; unavailable ex_lat null OK')
for a,b in [(420000,True),(380000,True),(420010,False),(379990,False),(419990,True),(380010,True)]:
 assert v.calc_diff(None,4,num=a,den=100000)[2] is b
print('Exact raw denominator tests OK')
for src,w,exp in [({},None,4),({'CY63300_MAX_WORKERS':'2'},None,2),({'CY63300_MAX_WORKERS':'3'},'2',2)]:
 ans=rr.resolve_max_workers(cfg,w,src,16,64)
 print('concurrency',ans)
 assert ans['effective_max_workers']==exp
for w in ['0','-1','999','abc','2.5']:
 try: rr.resolve_max_workers(cfg,w,{},16,64)
 except ValueError:continue
 raise AssertionError(w)
print('Invalid worker settings 5/5 rejected; limited:',rr.resolve_max_workers(cfg,8,{},8,4))
assert env_check.verify_sha256sums()['ok']
assert all((root/'engine/rtl'/p).is_file() for p in rr.RTL_FILES)
real_off=rr.execute_task(first('offline_t9'),tools,out,True,{'min_free_gb':0})
print('Real offline IX runner on included 3 ELF',real_off)
if real_off['status']=='PASS':
 ix=json.loads((out/'runs'/first('offline_t9')['id']/'t9_static.json').read_text())
 assert [x['static_insns_rv32im'] for x in ix['analyzed_open_elves']]==[239,257,252]
for side in (1,2):
 with TemporaryDirectory(dir=out) as u:
  u=Path(u)
  for x,k in [('base',1),('sehtag',side)]:shutil.copyfile(img/f'FW{k:02}.elf',u/f'unit_{x}.elf')
  ans=fig.run_byos(u,['unit']+list('abcdefgh'),tools['objdump'],tools['size'])
  print('Fig7 test',ans['benchmarks'][0],ans['official_9_complete'])
  assert ans['benchmarks'][0]['static_expansion_pct']==(0 if side==1 else 7.5314) and not ans['official_9_complete']
print('Fig7 zero SEH count test:',fig.evaluate_pair('isolated',{'static_insns_rv32im':239,'isa':'RV32IM'},{'static_insns_rv32im':0,'isa':'RV32IM'}))
with TemporaryDirectory(dir=out) as u:
 op=Path(u)/'ops.csv'
 op.write_text('in_region,is_alloc,live_before,q_before,failed,ex_lat_incl,groups\n1,0,230,0,0,0,0\n')
 print('Table XII non-alloc zero cycles',v.validate_t12('REGION_END mbox0=20 mbox4=0\nSIM_PASS cyc=1\nN_DONE\n','alloc',256,230,1,14,op))
with TemporaryDirectory(dir=out) as u:
 u=Path(u)
 for sub in ('config','manifests'):shutil.copytree(root/sub,u/sub)
 f=u/'work/formal';f.mkdir(parents=True)
 (f/'state.json').write_text(json.dumps({'tasks':flags}))
 with patch.object(collector,'ROOT',u),patch.object(rr,'ROOT',u),patch.object(rr,'execute_task',return_value={'status':'SKIPPED'}) as ex,patch.object(rr.subprocess,'run',side_effect=RuntimeError('external commands blocked')),redirect_stdout(StringIO()):
  rr.run_queue('recover',cfg,{'tasks':tasks},{},set(),cli_max_workers=2)
  fn=next((u/'RETURN').glob('*.zip'))
 with zipfile.ZipFile(fn) as z:
  data=json.loads(z.read(next(p for p in z.namelist() if p.endswith('/summary.json'))))
  print('Synthetic statuses only, NO original logs: recover called execute',ex.call_count,'of',len(tasks),'summary',data['overall_status'],data['counts'],'workers',data['env']['concurrency'],'run.txt files',sum(p.endswith('/run.txt') for p in z.namelist()))
print('END: test-only, no Vivado, no XSim.')

print('XII smoke task exact settings: single-variable sanity from archived XV12 case')
t=next(t for t in tasks if t['id']=='XII_H256_O90')
d=hist4
print(d,[x.name for x in d.glob('*occ90*')])
print('Offline-only path constraint, fixed TB length=128 bytes for common tb_core.')
for parent in ['D:/CY/N','/data/p15n_run/'+root.name]:
 for kind in ('formal','smoke'):
  names=[parent+'/work/'+kind+'/runs/'+t['id']+'/ops.csv' for t in tasks if t['mode'] in ('alloc','fifo')]
  names+=[parent+'/'+p.relative_to(root).as_posix() for p in (root/'engine').glob('*/prebuilt/*.hex')]
  print(parent,kind,'max(ROM,ops.csv) bytes',max(len(s.encode()) for s in names))
with TemporaryDirectory(dir=out) as u:
 op=Path(u)/'ops.csv'
 txt=(d/'run_t12_256_occ90.txt').read_text(errors='replace')
 for k,val in [('original',''),('is_alloc','0'),('ex_lat_incl','0'),('groups','-1')]:
  rows=list(csv.DictReader((d/'ops_t12_256_occ90.csv').open()))
  row=next(x for x in rows if x['in_region']=='1')
  if k!='original':row[k]=val
  with op.open('w',newline='') as fh:
   writer=csv.DictWriter(fh,fieldnames=list(row));writer.writeheader();writer.writerows(rows)
  res=v.validate_t12(txt,'alloc',t['hat'],t['live'],256,t['paper'],op)
  print('Table XII isolated replay',k,val,res['status'],res['note'])
print('All extra tests are offline only.')
