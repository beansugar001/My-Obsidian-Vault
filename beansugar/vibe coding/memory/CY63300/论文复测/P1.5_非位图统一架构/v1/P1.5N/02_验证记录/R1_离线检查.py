"""P15N R1 offline inspection only. No simulator. Fixtures do not constitute experiment results."""
import sys, json, csv, hashlib, zipfile, re, collections, ast
from pathlib import Path
from unittest.mock import patch
root,arch,archive=map(Path,sys.argv[1:4])
sys.path.insert(0,str(root/'engine/common'))
import runner as rr, collector, env_check
tasks=json.loads((root/'config/tasks.json').read_text())['tasks']
print('R1',hashlib.sha256(archive.read_bytes()).hexdigest(),env_check.verify_sha256sums())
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
 j=json.loads(Path(w[0]['历史采样JSON']).read_text(encoding='utf8-sig' if False else 'utf-8-sig'))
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
 if t['mode']=='offline_t9':continue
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
print('P99 index, 1-based at n=100000: runner',1+int(0.99*100000),'expected',99000)
t=first('bench')
print('MiBench only check fields, no cycle field ->',test(t,'BENCH_END \n'+''.join(f"M{i}={t['check'].get('M'+str(i),0):08x} E{i}={t['check'].get('E'+str(i),0):08x}\n" for i in range(16) if i!=8))['status'])
print('smoke selected', [t['img'] for t in tasks if t.get('smoke') and t['mode']=='bench'])
print('X episodes',first('fifo')['episodes'])
print('XIV with target',sum(t.get('paper')!=None for t in tasks if t['mode']=='mc'))
print('mc model calls',len(re.findall(r'model_mc\.',(root/'engine/common/runner.py').read_text(encoding='utf8'))))
for p in (root/'RETURN').glob('*NO_DATA*.zip'):
 z=zipfile.ZipFile(p);assert z.testzip()==None
 name=next(i for i in z.namelist() if i.endswith('/SHA256SUMS.txt'));rows=z.read(name).decode().splitlines()
 for line in rows:
  h,x=line.split('  ',1);assert hashlib.sha256(z.read(name.rsplit('/',1)[0]+'/'+x)).hexdigest()==h
 print('empty return: all',len(rows),'checks OK')


# Validate return logic with disposable empty status records, never alter actual results.
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO
import shutil
with TemporaryDirectory(dir=out) as u:
 u=Path(u)
 for sub in ('config','manifests'):shutil.copytree(root/sub,u/sub)
 (u/'work/smoke').mkdir(parents=True)
 selected=[t for t in tasks if t.get('smoke')]
 (u/'work/smoke/state.json').write_text(json.dumps({'tasks':{t['id']:{'status':'PASS'} for t in selected}}))
 with patch.object(collector,'ROOT',u),redirect_stdout(StringIO()):
  fn=collector.build_return_zip(stage='SMOKE',work_subdir='smoke')
  with zipfile.ZipFile(fn) as z:
   rv=json.loads(z.read(next(x for x in z.namelist() if x.endswith('/summary.json'))))
 print('Unit test with 16 smoke status flags (no metrics) ->',rv['overall_status'],rv['counts'])
# Verify .text measurements against GNU section size, using local offline tools only.
import subprocess
tools=env_check.detect_tools()
if tools['size'] and Path(tools['size']).is_file():
 for rel in first('offline_t9')['elves']:
  p=root/rel
  grouped=subprocess.check_output([tools['size'],str(p)],text=True,errors='replace').splitlines()[1].split()[0]
  rows=subprocess.check_output([tools['size'],'-A',str(p)],text=True,errors='replace').splitlines()
  print(p.name,'GNU size grouped text',grouped,'sections:',[k.split()[:2] for k in rows if k.startswith(('.text ','.park ','.end '))])
for p in sorted((root/'engine/table07/prebuilt').glob('*.json')):
 d=json.loads(p.read_text()); diff=int(d['ISR_BODY'],16)-int(d['ISR_ENTRY'],16)
 print(p.name,'ISR_ENTRY',d['ISR_ENTRY'],'ISR_BODY',d['ISR_BODY'],'bytes to rdcycle',diff)
for p in (root/'engine/table08/sources').rglob('*.S'):
 for dep in re.findall(r'\.incbin\s+"([^"]+)"',p.read_text(errors='replace')):
  if not (p.parent/dep).exists():print('unresolved .incbin',p.parent.name,dep)
print('No Vivado or XSim invoked. No data from unit tests is admissible as performance results.')

