import zipfile,subprocess as sp,tempfile,shutil,os
from pathlib import Path as P
for k in ['TVII','TIV']:
 a=P(tempfile.mkdtemp(prefix='neg2'))/k
 with zipfile.ZipFile(k+'_D2.zip') as z:
  assert not z.testzip()
  z.extractall(a.parent)
 dst=P('evidence2')/k;dst.mkdir(parents=True,exist_ok=True)
 def test(label,cmd,expected):
  with (dst/(label+'.log')).open('wb') as f:
   rc=sp.call(['cmd','/c',cmd],cwd=a,stdout=f,stderr=sp.STDOUT)
  assert rc==expected
  p=max((a/'RETURN').glob('*.zip'),key=lambda p:p.stat().st_mtime_ns)
  with zipfile.ZipFile(p) as z:
   assert not z.testzip()
   assert ('FAILED' if expected else 'RECOVER') in z.read('state.txt').decode()
  shutil.copyfile(p,dst/(label+'.zip'))
 role=a/'docs/role.txt'
 old=role.read_bytes()
 role.write_text('IV' if k=='TVII' else 'VII')
 test('wrong_role','01_START.cmd',1)
 role.write_bytes(old)
 (a/'engine'/('iv.py' if k=='TIV' else 'normal.S')).write_text('changed')
 test('damaged','01_START.cmd',1)
 test('recover','03_RECOVER.cmd',0)
 print(k,'negative + recovery OK')

