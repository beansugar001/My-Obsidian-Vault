import sys,os,hashlib,zipfile,time,json,shutil,subprocess as sp,traceback,ctypes,csv
from pathlib import Path as P
from batch import jobs
from go import run,S
from audit import audit,rows,require
from extra import extra
from ws import make
from fifo import prepare
ROOT=S.parent
RET=ROOT/'RETURN'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def identity():
 files=sorted(p for p in S.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
 return {p.relative_to(S).as_posix():sha(p) for p in files}
def verify(d):
 name=d.name
 if name.startswith('WS_'):
  a=list(rows(d,'ws.csv'));x=a[-1];n=int(x['loads']);h=int(x['hits']);m=int(x['misses'])
  require('PASS loads' in (d/'console.log').read_text(errors='replace') and h+m==n and h+4*m==int(x['service']),'load count')
  return dict(n=n,hit=h*100/n,service=int(x['service'])/n,window=(int(x['end_ex'])-int(x['start']))/n,checksum=x['checksum'])
 if name.endswith('_burst'):
  a=list(rows(d));require(len(a)==280 and all(int(x['addr'],16)==0x20000000+16*(240+i) for i,x in enumerate(a[-8:])),'burst')
  return [int(x['delta']) for x in a[-8:]]
 if name=='probeLong':
  a=(d/'console.log').read_text(errors='replace');require('PASS pairs=' in a,'probe');return 'PASS'
 return audit(d)
def planned(stage):
 for arg in jobs(stage):yield arg[0],run,arg
 if stage=='smoke':
  yield 'probeLong',extra,('probeLong',100)
  yield 'MC_8_4',extra,('MC_8_4',1000,8,4)
  yield 'WS_8_4',make,(1000,8,4,'WS_8_4')
 else:
  yield 'X_long',extra,('X_long',1000000)
  for c in [8,4,16]:
   for pol in (4,3):
    yield f'MC_{c}_{pol}',extra,(f'MC_{c}_{pol}',1000000,c,pol)
    yield f'WS_{c}_{pol}',make,(1000000,c,pol,f'WS_{c}_{pol}')
 for use in (0,1):
  for label,k,n in [('burst',5,1),('ring',1,20 if stage=='smoke' else 1000)]:
   name=f'F{use}_{label}'
   yield name,lambda u,*args:prepare(u).run(*args),(use,name,k,n)
def pack(folder,mode,status):
 RET.mkdir(exist_ok=True)
 z=RET/('RETURN_TX3_'+mode+'_'+status+'_'+str(time.time_ns())+'.zip')
 with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED,compresslevel=3) as out:
  manifest={}
  for p in folder.rglob('*'):
   if not p.is_file() or any(x in p.parts for x in ('_cache','xsim.dir','__pycache__')):continue
   if p.suffix not in ('.json','.log','.txt','.csv','.dis','.S','.hex','.v','.vh','.tcl','.elf','.bin','.sha256','') and not (p.suffix=='.wdb' and p.parent.name in ('X_fixed','X_ring','XII_random_256','XIV_b_8_16','WS_8_4')):continue
   rel=p.relative_to(folder).as_posix();out.write(p,rel);manifest[rel]=sha(p)
  out.writestr('RETURN_SHA256.json',json.dumps(manifest,indent=2))
 with zipfile.ZipFile(z) as chk:require(chk.testzip()==None,'bad ZIP')
 print('Return this ZIP:',z,flush=True)
def main():
 os.chdir(ROOT);action=sys.argv[1]
 if action=='recover':
  for folder in (ROOT/'runs').glob('*'):
   if folder.is_dir():pack(folder,'recover','INCOMPLETE')
  return
 if action=='resume':folder=ROOT/'runs'/(ROOT/'last.txt').read_text().strip()
 else:
  folder=ROOT/'runs'/str(time.time_ns());folder.mkdir(parents=True);(ROOT/'last.txt').write_text(folder.name)
 try:
  check=identity();ref=json.loads((ROOT/'engine_sha256.json').read_text())
  require(check==ref,'engine changed')
  (folder/'inputs.json').write_text(json.dumps(check,indent=2))
  env=dict(python=sys.version,os=sys.platform,free=shutil.disk_usage(ROOT).free)
  for t in ['xvlog.bat','xelab.bat','xsim.bat']:
   env[t]=shutil.which(t);require(env[t],t)
  gcc=next(x for x in ['riscv-none-embed-','riscv64-unknown-elf-','riscv-none-elf-'] if shutil.which(x+'gcc'))
  for tool in ['gcc','objcopy','objdump']:require(shutil.which(gcc+tool),tool)
  env['compiler']=sp.check_output([gcc+'gcc','--version']).decode(errors='replace')
  (folder/'env.json').write_text(json.dumps(env,indent=2))
  if action=='env':return
  ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
  for stage in (['smoke'] if action=='smoke' else ['smoke','run']):
   work=folder/stage;work.mkdir(exist_ok=True);os.chdir(work)
   result={}
   for name,func,args in planned(stage):
    print(stage,name,time.ctime(),flush=True);p=work/name
    if (p/'seal.json').exists():
     require(all((p/f).is_file() and sha(p/f)==v for f,v in json.loads((p/'seal.json').read_text()).items()),'resume mismatch '+name)
    else:
     if p.exists():p.rename(work/('incomplete_'+name+'_'+str(time.time_ns())))
     require(shutil.disk_usage(work).free>5e9 and shutil.disk_usage('C:/').free>90e6,'disk')
     func(*args)
    require((p/'DONE').exists(),'no DONE')
    result[name]=verify(p)
    (p/'seal.json').write_text(json.dumps({f.name:sha(f) for f in p.iterdir() if f.is_file() and f.name!='seal.json'}))
    (work/'summary.json').write_text(json.dumps(result,indent=2))
   pack(work,stage,'DONE')
 except BaseException:
  (folder/'failure.log').write_text(traceback.format_exc(),encoding='utf8')
  pack(folder,action,'FAILED');raise
if __name__=='__main__':main()

