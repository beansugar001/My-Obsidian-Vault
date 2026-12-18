from pathlib import Path as P
import shutil,json,zipfile,sys,os,tempfile,hashlib
a=P('TIV_D4').resolve()
b=P(tempfile.mkdtemp())/'TIV_D4'
shutil.copytree(a,b,ignore=lambda src,n:['engine','ROM_100k','seal.json'] if P(src)==a else [])
e=b/'engine'
shutil.copytree('d4src/TIV_D3/engine',e)
for f in ['dispatch.py','variant.py','tb.v','build.py']:shutil.copy(a/'engine'/f,e)
sys.path.insert(0,str(e))
from build import *
o=P.cwd()
t=P(tempfile.mkdtemp())/'tmp';shutil.copytree(e,t);os.chdir(t)
r=b/'ROM_100k';r.mkdir()
for base in (True,False):
 for i in cases:
  if base and i in (2,3):continue
  for v in ('C','solo','ctrl'):
   k=compile_c(base,i,100000,1000,v)
   if v=='C':assert P(k+'.hex').read_bytes()==(a/'ROM_100k'/(k[:-2]+'.hex')).read_bytes()
   for p in t.glob(k+'.*'):shutil.copy(p,r)
os.chdir(o)
(b/'seal.json').write_text(json.dumps({p.relative_to(b).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in b.rglob('*') if p.is_file()}))
with zipfile.ZipFile('TIV_D4.zip','w',8) as z:
 for p in b.rglob('*'):
  if p.is_file():z.write(p,p.relative_to(b.parent))
for mode in sys.argv[1:]:
 dest=P(tempfile.mkdtemp())
 with zipfile.ZipFile('TIV_D4.zip') as z:z.extractall(dest)
 path=dest/'TIV_D4'
 P('d4path_'+mode).write_text(str(path))
 print(path,flush=True)
 with open('test4_'+mode+'.txt','w') as f:
  proc=sp.Popen([sys.executable,'-X','utf8','-B','engine/dispatch.py','audit',mode],cwd=path,stdout=f,stderr=sp.STDOUT)
  if mode=='icarus':p1=proc
if len(sys.argv)>1:print(proc.wait(),p1.wait())

