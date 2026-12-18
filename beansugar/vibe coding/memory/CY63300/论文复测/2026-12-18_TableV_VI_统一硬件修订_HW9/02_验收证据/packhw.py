from pathlib import Path as P
import tempfile,hashlib,zipfile,shutil,sys,json,subprocess as sp,os
r=P('HW9');d=P(sys.argv[1]);d.mkdir()
os.environ['PATH']=r'D:\Xilinx\Vivado\2022.2\bin;'+os.environ['PATH']
sha=lambda x:hashlib.sha256(x).hexdigest()
src={p.relative_to(r).as_posix():p.read_bytes() for p in sorted(r.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}
rid='HW9_'+sha(b''.join(n.encode()+v for n,v in src.items()))[:10]
for role in sys.argv[2:]:
 a=d/role;a.mkdir()
 b=dict(src,role=role.encode(),release_id=rid.encode())
 b['TASK.md']=next(P('Prompts').glob(role+'_*.md')).read_bytes()
 b['manifest.json']=json.dumps({n:sha(v) for n,v in b.items()},indent=2).encode()
 z=a/f'Table{role}_{rid}.zip'
 with zipfile.ZipFile(z,'w',8) as f:
  for n,v in b.items():f.writestr(n,v)
 t=P(tempfile.mkdtemp(prefix='h9'))
 with zipfile.ZipFile(z) as f:
  assert not f.testzip();f.extractall(t)
 with (a/'accept.log').open('w') as f:
  print(t,sha(z.read_bytes()),file=f,flush=True)
  for c in ['CHECK','SMOKE','COLLECT']:
   code=sp.call(['cmd','/c',c+'.cmd'],cwd=t,stdout=f,stderr=sp.STDOUT)
   print(c,code,file=f,flush=True)
 for u in t.glob('RETURN*.zip'):
  shutil.copy(u,a)
  with zipfile.ZipFile(u) as f:
   assert not f.testzip()
   for n in f.namelist():
    if n.endswith(('.log','.csv','status.txt','rejected.txt','commands.txt')):f.extract(n,a/'logs')

