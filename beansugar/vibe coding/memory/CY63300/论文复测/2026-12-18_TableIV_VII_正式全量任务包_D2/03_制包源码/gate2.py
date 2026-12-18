import os,subprocess as sp,sys,time,hashlib,json,csv,zipfile,traceback,platform,shutil,msvcrt
from pathlib import Path as P
a=P(__file__).resolve().parents[1]; e=a/'engine'; r=a/'RETURN';r.mkdir(exist_ok=True)
lock=open(r/'lock','ab')
msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
role='ROLE2'
action=sys.argv[1]
uid=str(time.time_ns())
d=r/uid;d.mkdir()
env=dict(os.environ,PYTHONUTF8='1')
env.pop('CY_RESUME',None);env['CY_NEW_RUN']='1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def note(s):
 print(s,flush=True)
 with (d/'trace.txt').open('a',encoding='utf8') as f:print(time.strftime('%Y-%m-%d %H:%M:%S'),s,file=f)
def pack(state):
 z=r/f'RETURN_{role}_D2_{state}_{uid}.zip'
 t=z.with_suffix('.tmp')
 with zipfile.ZipFile(t,'w',8) as w:
  for p in [*d.glob('*'),*a.glob('*.json'),*a.glob('00*'),*a.glob('*.cmd'),*a.glob('docs/*'),*e.rglob('*')]:
   if p.is_file() and p.name!='sim' and p.suffix!='.sim' and (action=='recover' or 'out' not in p.relative_to(a).parts or any(x in p.parents for x in dirs)):
    w.write(p,p.relative_to(a))
  w.writestr('state.txt',role+' D2 '+state+' | review required')
  w.writestr('hashes.json',json.dumps({x.filename:x.CRC for x in w.infolist()}))
 with zipfile.ZipFile(t) as w:
  if w.testzip():raise ValueError('CRC')
 t.rename(z);print('SEND:',z)
def rows(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
dirs=[]
def launch(job):
 note(job)
 before=set((e/'out').glob('*'))
 with (d/(job+'.log')).open('wb') as f:
  rc=sp.call([sys.executable,'-B','main.py' if role=='TIV' else 'run.py',job],cwd=e,env=env,stdout=f,stderr=sp.STDOUT)
 dirs.extend(set((e/'out').glob('*'))-before)
 if rc:raise ValueError((job,rc))
 b=dirs[-1]
 if not b.name.startswith(job+'_') or not (b/'status.txt').read_text().startswith(job+' completed'):raise ValueError(b)
 if job=='check':return
 if role=='TIV':
  n,R={'audit':(37,2),'run':(100000,20),'smoke':(19,1)}[job]
  x=rows(b/'rounds.csv');y=rows(b/'continuous.csv')
  if len(x)!=22*R or len(y)!=6*R or sum(int(t['N'])==n for t in x)!=10*R or any(int(t['N'])!=n for t in y) or any(len(rows(b/('table_IV'+m+'.csv')))!=10 for m in ('','_W8','_serial')):raise ValueError('IV coverage')
 else:
  x=rows(b/'all_IRQ.csv')
  target=env.get('D2_SCENE') if job=='run' else None
  names=[target] if target else 'BASE SEHTAG BND UAF DF PROV ILLOP FLOW GEN'.split()
  if [v['name'] for v in x]!=names or any(int(t['N'])!={'run':100000,'smoke':10,'audit':14}[job] for t in x) or len(list(b.glob('*_fault.json')))!=sum(v not in ('BASE','SEHTAG') for v in names):raise ValueError('VII coverage')
 note('validated '+job+' '+str(b))
 (d/(job+'.json')).write_text(json.dumps({str(p.relative_to(b)):sha(p) for p in b.rglob('*') if p.is_file() and p.suffix!='.sim'}))
try:
 note(role+' '+platform.platform()+' '+sys.version)
 if action=='recover':pack('RECOVER_NOT_VERIFIED')
 else:
  if action not in ('start','resume','split') or (a/'docs/role.txt').read_text().strip()!=role[1:]:raise ValueError('role')
  for p,h in json.loads((a/'seal.json').read_text()).items():
   if sha(a/p)!=h:raise ValueError(p)
  env.pop('D2_SCENE',None);env.pop('D2_CONT',None)
  if action=='split':
   if role!='TVII' or sys.argv[2] not in 'BASE SEHTAG BND UAF DF PROV ILLOP FLOW GEN'.split():raise ValueError('scene')
   env['D2_SCENE']=sys.argv[2]
  if action in ('resume','split'):env['D2_CONT']='1'
  launch('check');launch('smoke')
  audit=sys.argv[2:]==['--audit']
  launch('audit' if audit else 'run')
  pack('AUDIT_ONLY' if audit else ('PART_'+sys.argv[2] if action=='split' else 'FULL_REVIEW'))
except Exception:
 note(traceback.format_exc());pack('FAILED');sys.exit(1)

