from pathlib import Path as P
import shutil,json,hashlib,zipfile,sys,tempfile
t=P('TIV_D3')
a=P('release3final')/'TIV_D3'
a.mkdir(parents=True,exist_ok=True)
for p in t.iterdir():
 if p.is_file():shutil.copy(p,a)
for name in ['ROM_100k','docs']:
 if (t/name).exists():shutil.copytree(t/name,a/name,dirs_exist_ok=True)
(a/'control').mkdir(exist_ok=True)
shutil.copy(t/'control/TIV_D2.zip',a/'control')
e=a/'engine';e.mkdir(exist_ok=True)
for p in (t/'engine').iterdir():
 if p.name in ['rtl','base','reference']:shutil.copytree(p,e/p.name,dirs_exist_ok=True)
 if p.is_file() and (p.suffix in ('.lst','.py','.c','.h','.S','.ld','.v') or p.name in ('config.txt','LICENSE-tinyriscv')):shutil.copy(p,e)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
(a/'seal.json').write_text(json.dumps({p.relative_to(a).as_posix():sha(p) for p in a.rglob('*') if p.is_file() and p!=a/'seal.json'},indent=1))
with zipfile.ZipFile('TIV_D3.zip','w',8) as z:
 for p in a.rglob('*'):
  if p.is_file():z.write(p,p.relative_to(a.parent))
d=P(tempfile.mkdtemp(prefix='iv3_'))
with zipfile.ZipFile('TIV_D3.zip') as z:
 assert not z.testzip()
 z.extractall(d)
P('where3').write_text(str(d/'TIV_D3'))
print(d)

