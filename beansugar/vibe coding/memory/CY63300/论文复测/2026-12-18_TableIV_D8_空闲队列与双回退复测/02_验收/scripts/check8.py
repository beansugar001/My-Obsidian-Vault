from pathlib import Path as P
import os,zipfile,tempfile,sys,csv,hashlib,subprocess,shutil
cwd=P.cwd()
p=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D8.zip') as z:
 assert not z.testzip()
 z.extractall(p)
a=p/'TIV_D8';e=a/'engine'
out=cwd/'check8';out.mkdir(exist_ok=True)
sys.path.insert(0,str(e))
from build import *
os.chdir(e)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows=list(csv.DictReader((a/'manifest.csv').open()))
assert set((m,v,k) for m in modes for i,v in cases.items() if i!=13 and not(m=='BASE' and i in (2,3,11)) and not(m in ('W4','W8') and i not in (4,8,9,14)) for k in ['C','ctrl','solo'])==set((v['mode'],v['scenario'],v['kind']) for v in rows)
seen=set()
with (out/'formal_hash.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['mode','file','sha256'])
 for r in rows:
  assert r['targets']=='100000' and r['rounds']=='20'
  k=r['hex']
  if k not in seen:
   i=next(i for i,s in cases.items() if s==r['scenario'])
   assert compile_c(r['mode']=='BASE',i,100000,1000,r['kind'])+'.hex'==k
   seen.add(k)
  assert sha(P(k))==r['sha256']==sha(a/'ROM_100k'/k)
  w.writerow([r['mode'],k,sha(P(k))])
print('formal',len(seen),len(rows),flush=True)
os.chdir(a)
(e/'bench.c').write_text('intentional test')
r=subprocess.run(['cmd','/c','01_START.cmd'],env=dict(os.environ,CY_BATCH='1'),capture_output=True)
(out/'tamper.txt').write_bytes(r.stdout+r.stderr)
assert r.returncode and b'bench.c' in r.stdout
z=next((a/'RETURN').glob('*FAILED*.zip'))
with zipfile.ZipFile(z) as f:assert not f.testzip()
shutil.copy(z,out)
print('negative test PASS')
