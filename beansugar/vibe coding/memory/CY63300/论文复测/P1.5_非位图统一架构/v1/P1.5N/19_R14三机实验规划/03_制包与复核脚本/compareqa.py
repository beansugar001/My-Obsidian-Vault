from pathlib import Path
import json, subprocess,sys,os,shutil,zipfile
here=Path(__file__).resolve().parent
q=Path('D:/sim/R14check/release1')
out=q/'compare'
out.mkdir(exist_ok=False)
env=dict(os.environ,TEMP=str(out),TMP=str(out),PYTHONUTF8='1',R6_BATCH='1')
for g in 'ABC':
    d=q/'qa2'/('R14'+g)
    code="""from pathlib import Path
import sys
sys.path.insert(0,'engine/common')
import dispatch as r
for t in r.TASKS:
    if 'formal' not in t:continue
    dest=Path(sys.argv[1])/r.PACK/t['id']
    dest.mkdir(exist_ok=False,parents=True)
    r.prepare(t,'formal',dest)
    for f in ['x.f','e.f','go.f',t['formal']['img']+'.hex']:
        assert (dest/f).read_bytes()==(r.WORK/'manual/formal'/t['id']/f).read_bytes()
    print(r.PACK,t['id'],t['formal']['rounds'],'MATCH')"""
    with (out/'equivalence.txt').open('ab') as f:subprocess.run([sys.executable,'-B','-c',code,str(out)],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
print('formal configuration equivalence OK',flush=True)
p=out/'repair'
with zipfile.ZipFile(here/'release1/R14B_Unified.zip') as z:z.extractall(p)
d=p/'R14B'
orig=q/'R14B/work/smoke/runs'
for run in orig.iterdir():
    to=d/'work/smoke/runs'/run.name
    to.mkdir(parents=True)
    for f in run.iterdir():
        if f.is_file():shutil.copyfile(f,to/f.name)
(to.parent/'DECODE_DUAL'/'run.txt').write_bytes(b'')
with (out/'repair.log').open('wb') as f:subprocess.run(['cmd.exe','/d','/c','02_SMOKE.cmd'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
res=(out/'repair.log').read_text()
assert res.count('validated, skipping')==9 and 'DECODE_DUAL PASS' in res
z,=(d/'RETURN').glob('*SMOKE_ONLY*zip')
with (out/'repair.log').open('ab') as f:subprocess.run([sys.executable,'-B','review.py',str(z),'--smoke'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
print('repaired, 9 skipped and verified')
