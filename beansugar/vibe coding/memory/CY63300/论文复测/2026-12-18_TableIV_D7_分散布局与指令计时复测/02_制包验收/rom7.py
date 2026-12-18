from pathlib import Path as P
import os,zipfile,tempfile,sys,csv,hashlib,json,subprocess as sp
base=P.cwd()
a=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D7_release.zip') as z:z.extractall(a)
p=a/'TIV_D7'
os.chdir(p/'engine');sys.path.insert(0,str(P.cwd()))
from build import *
manifest=list(csv.DictReader((p/'manifest.csv').open()))
assert len(manifest)==len(set((r['mode'],r['scenario'],r['kind']) for r in manifest))==93
checked={}
with (base/'rom7check.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['mode','scenario','kind','warmup','n','rebuild_sha','same_as_D6','head'])
 for r in manifest:
  k=r['hex'][:-4]
  if k not in checked:
   i=next(i for i in cases if cases[i]==r['scenario'])
   assert compile_c(r['mode']=='BASE',i,100000,1000,r['kind'])==k
   data=P(k+'.hex').read_bytes()
   old=base/'TIV_D6/ROM_100k'/(k+'.hex')
   head=[l.split()[0] for l in sp.check_output(['riscv-none-embed-objdump','-t',k+'.elf'],text=True).splitlines() if l.endswith(' head')]
   checked[k]=(hashlib.sha256(data).hexdigest(),old.read_bytes()==data if old.exists() else 'new',','.join(head))
  assert checked[k][0]==r['sha256'] and P(k+'.hex').read_bytes()==(p/'ROM_100k'/(k+'.hex')).read_bytes()
  w.writerow([r['mode'],r['scenario'],r['kind'],r['warm'],r['targets'],*checked[k]])
print('recompiled',len(checked),flush=True)
os.chdir(p)
P('engine/bench.c').write_text('tamper')
ret=sp.run(['cmd','/c','01_START.cmd'],env=dict(os.environ,CY_BATCH='1'),capture_output=True)
assert ret.returncode and b'bench.c' in ret.stdout,ret.stdout[-500:]
z=next(P('RETURN').glob('*FAILED*.zip'))
with zipfile.ZipFile(z) as x:assert not x.testzip()
shutil.copy(z,base)
print('tamper rejection OK')
