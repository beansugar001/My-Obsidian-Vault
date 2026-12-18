import shutil,sys,tempfile,os,hashlib,json,subprocess as sp,zipfile
from pathlib import Path as P
r=P('IV9');d=P(sys.argv[1]);d.mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
files={p.relative_to(r).as_posix():sha(p) for p in sorted(r.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}
rid='IV9_'+hashlib.sha256(json.dumps(files).encode()).hexdigest()[:10]
z=d/(rid+'.zip')
with zipfile.ZipFile(z,'w',8) as a:
 for n in files:a.write(r/n,n)
 a.writestr('release_id',rid);a.writestr('role','IV')
 files.update({k:hashlib.sha256(v.encode()).hexdigest() for k,v in [('release_id',rid),('role','IV')]})
 a.writestr('manifest.json',json.dumps(files,indent=2))
t=P(tempfile.mkdtemp(prefix='iv9_'));(d/'tmp.txt').write_text(str(t))
with zipfile.ZipFile(z) as a:
 assert not a.testzip();a.extractall(t)
os.environ['PATH']=r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin;D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin;'+os.environ['PATH']
with (d/'accept.log').open('w') as f:
 print(sha(z),z,file=f,flush=True)
 for j in ['CHECK','SMOKE','COLLECT']:
  code=sp.call(['cmd','/c',j+'.cmd'],cwd=t,stdout=f,stderr=sp.STDOUT)
  print(j,code,file=f,flush=True)
for p in t.glob('RETURN*'):
 shutil.copy(p,d)
 with zipfile.ZipFile(p) as a:
  assert not a.testzip()
  for n in a.namelist():
   if n.endswith(('.csv','.txt','.log')):a.extract(n,d/'logs')

