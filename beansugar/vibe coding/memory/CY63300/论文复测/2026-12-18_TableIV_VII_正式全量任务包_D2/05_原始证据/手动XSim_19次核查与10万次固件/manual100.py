from pathlib import Path as P
import os,sys,subprocess as sp,hashlib,struct,shutil,textwrap,json
dst=P('D:/TIV_hex/D2_100k')
src=P('D:/vivado Project/TIV/engine')
dst.mkdir(exist_ok=False)
os.chdir(dst)
for k in ('iv.py','gen.py','stream.py','config.txt','manual_tb.v'):
 assert hashlib.sha256((src/k).read_bytes()).hexdigest()==json.loads((src/'manifest.json').read_text())[k]
 shutil.copy(src/k,dst/k)
sys.path.insert(0,str(dst))
from iv import *
def run(*a,log='tools.txt'):
 with open('commands.txt','a') as f:print(sp.list2cmdline(a),file=f)
 with open(log,'ab') as f:sp.run(a,check=True,stdout=f,stderr=sp.STDOUT)
s=P('iv.py').read_text(encoding='utf8')
code=textwrap.dedent(s[s.index('  for op in '):s.index('    for i in range(R):')])
mode='SEHTAG';base=False
for n,w in [(19,10),(100000,1000)]:
 exec(code)
 if n==19:
  assert P('SEHTAGLWhit.hex').read_bytes()==P('../SEHTAGLWhit.hex').read_bytes()
  P('demo_check.txt').write_text('19/10 byte match')
  for p in P('.').glob('*.dis'):p.rename(p.with_suffix('.demo.dis'))
for p in P('.').glob('*.hex'):
 assert bytes().join(struct.pack('<I',int(x,16)) for x in p.read_text().splitlines())==p.with_suffix('.bin').read_bytes()
 assert '100000' in p.with_suffix('.S').read_text()
 print(p.name,len(p.read_text().splitlines()))
assert len(list(P('.').glob('*.hex')))==6
P('sha256.txt').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+' '+p.name+'\n' for p in P('.').glob('*.hex')))

