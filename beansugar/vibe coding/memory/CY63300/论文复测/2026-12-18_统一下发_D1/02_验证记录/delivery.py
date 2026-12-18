from pathlib import Path as P
import os,sys,subprocess as sp,zipfile,shutil,time,traceback,platform
root=P(__file__).resolve().parent.parent
e=root/'engine'; ret=root/'RETURN'; bridge=root/'TRANSFER'
ret.mkdir(exist_ok=True)
role=(root/'docs/role.txt').read_text().strip()
stage=sys.argv[1]
stamp=time.strftime('%Y%m%d_%H%M%S')+'_'+str(time.time_ns())[-6:]
log=ret/('console_'+stage+'_'+stamp+'.txt')
def say(msg):
 print(msg,flush=True)
 with log.open('a',encoding='utf8') as f:print(msg,file=f)
def sendcore(d):
 p=d/'core_handoff.zip'
 if role=='V' and p.is_file():
  with zipfile.ZipFile(p) as f:
   if f.testzip():raise ValueError('damaged handoff')
  bridge.mkdir(exist_ok=True)
  dest=bridge/'core_handoff.zip'
  if not dest.exists():shutil.copyfile(p,dest)
  say('SEND TO TABLE VI: TRANSFER/core_handoff.zip')
def pack(state,d=None):
 z=ret/f'RETURN_Table{role}_{stage}_{state}_{stamp}.zip'
 tmp=z.with_suffix('.tmp')
 with zipfile.ZipFile(tmp,'w',8,allowZip64=True) as f:
  f.write(log,'console.txt')
  f.write(root/'docs/role.txt','delivery_role.txt')
  f.writestr('delivery.txt',f'Table {role} | delivery D1 | {stage} | {state} | {stamp}\nTask completed does not imply paper targets met.\n')
  if d is not None:
   for p in d.rglob('*'):
    if p.is_file() and p.suffix!='.sim' and p.name not in ['sim','placed.dcp','phys.dcp','synth.dcp'] and '.old' not in p.name:
     f.write(p,p.relative_to(d))
 with zipfile.ZipFile(tmp) as f:
  if f.testzip():raise ValueError('return archive CRC failed')
 tmp.rename(z)
 say('SEND THIS ZIP TO OWNER: '+str(z))
def launch(job):
 say('Running '+job)
 with log.open('ab') as f:
  rc=sp.call([sys.executable,'-B','run.py' if role=='VII' else 'main.py',job],cwd=e,stdout=f,stderr=sp.STDOUT)
 say(job+' exit='+str(rc))
 return rc
def main():
 global stage
 say('Table '+role+' D1 | '+platform.system()+' '+platform.release()+' | Python '+platform.python_version())
 out=e/'out'
 if stage=='recover':
  for d in sorted(out.glob('run_*')):
   sendcore(d)
  for d in sorted(out.glob('*_*')):
   if not d.is_dir():continue
   stage=d.name
   s=(d/'status.txt').read_text(errors='replace') if (d/'status.txt').exists() else ''
   pack('DONE' if s.startswith(stage.split('_')[0]+' completed') else 'INCOMPLETE',d)
  if not list(out.glob('*_*')):pack('NO_DATA')
  return 0
 d=None
 try:
  if stage=='smoke':
   (root/'docs/ready').unlink(missing_ok=True)
  elif not (root/'docs/ready').exists():raise ValueError('Run 01 first')
  if stage=='run' and role=='VI':
   p=bridge/'core_handoff.zip'
   if not p.is_file() and os.getenv('CY_VI_LOCAL')!='1':raise ValueError('Missing TRANSFER/core_handoff.zip. Wait for Table V.')
   if p.is_file():shutil.copyfile(p,e/'core_handoff.zip')
   elif (e/'core_handoff.zip').exists():raise ValueError('Use fresh folder for local build')
  if list(out.glob(stage+'_*')) and stage!='smoke':raise ValueError('Run exists. Use 03 or unpack into a fresh folder.')
  for job in (['check','smoke'] if stage=='smoke' else [stage]):
   before=set(out.glob(job+'_*'))
   rc=launch(job)
   new=set(out.glob(job+'_*'))-before
   d=next(iter(new)) if len(new)==1 else None
   if rc or not d or not (d/'status.txt').read_text().startswith(job+' completed'):raise ValueError(job+' failed or needs review')
   if job=='check':check=d
  if stage=='smoke':
   shutil.copytree(check,d/'precheck',ignore=shutil.ignore_patterns('rtl','soc','base','history','author'))
   (root/'docs/ready').write_text(stamp)
  if stage=='run':sendcore(d)
  pack('DONE',d)
  return 0
 except Exception:
  say(traceback.format_exc())
  pack('FAILED',d)
  return 1
sys.exit(main())
