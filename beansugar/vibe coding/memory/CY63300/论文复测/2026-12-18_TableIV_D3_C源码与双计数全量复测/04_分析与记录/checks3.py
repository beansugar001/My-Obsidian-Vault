from pathlib import Path as P
import zipfile,shutil,hashlib,subprocess as sp,os,sys,json,tempfile
t=P('d3_evidence');t.mkdir(exist_ok=True)
a=P(tempfile.mkdtemp(prefix='neg_iv3'))/'TIV_D3'
with zipfile.ZipFile('TIV_D3.zip') as f:
 assert not f.testzip()
 f.extractall(a.parent)
assert (a/'control/TIV_D2.zip').read_bytes()==P('TIV_D2.zip').read_bytes()
for m in ('BASE','SEHTAG','W8'):
 p=a/'docs'/(m+'.f')
 assert all((a/'engine'/x).exists() for x in p.read_text().split() if x.endswith('.v'))
for f in (a/'ROM_100k').glob('*.hex'):
 assert f.read_bytes()==(P(os.environ['TEMP'])/'iv3_longB'/f.name).read_bytes()
for f in ['engine/bench.c','engine/start.S','engine/port.h','engine/tb.v','engine/rtl/tinyriscv.v','engine/base/tinyriscv.v']:
 assert (a/f).read_bytes()==(P(os.environ['TEMP'])/'iv3_longB'/f[7:]).read_bytes()
(a/'engine/bench.c').write_text('tamper')
for cmd,rc in [('01_START.cmd',1),('03_RECOVER.cmd',0)]:
 with (t/(cmd+'.log')).open('wb') as f:
  x=sp.call(['cmd','/c',cmd],cwd=a,stdout=f,stderr=sp.STDOUT)
 assert rc==x
for f in (a/'RETURN').glob('*.zip'):
 with zipfile.ZipFile(f) as z:assert not z.testzip()
 shutil.copy(f,t)
print('Integrity and return OK')

