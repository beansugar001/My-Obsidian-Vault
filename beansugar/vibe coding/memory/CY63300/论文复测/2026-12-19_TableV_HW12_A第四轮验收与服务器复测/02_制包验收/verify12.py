import zipfile,hashlib,pathlib,collections,csv,io,re,statistics,json,math,gzip
from pathlib import Path as P
p=P(r'D:/xwechat_files/wxid_q9ug39l0kz9n22_1d46/msg/file/2026-12/RETURN_A_OFFLINE_20261218_113432.zip');z=zipfile.ZipFile(p);N=z.namelist();read=lambda x:z.read(x).decode('utf-8-sig','replace').replace('\r','')

import subprocess as sp,tempfile
here=P.cwd()
a=here/'Test12B/TV12/engine/main.py'
exec(a.read_text().split('act=sys.argv')[0].replace('P(__file__)','a'))
with zipfile.ZipFile(here/'TV12.zip') as f:
 assert not f.testzip()
 assert all(n.startswith('TV12/') and '/work/' not in n for n in f.namelist())
 assert len(jobs)==11
 for l in read(E/'SHA256.txt').splitlines():
  h,n=l.split('  ',1);assert sha(R/n)==h==hashlib.sha256(f.read('TV12/'+n)).hexdigest()
 for j in jobs:
  src,id=j.split('.')
  for n in read(E/src/(id+'.lst')).split():assert 'TV12/engine/'+src+'/'+n in f.namelist()
 f.extractall(here/'Fail12')
print('ZIP and all 11 manifests OK',sha(here/'TV12.zip'))
with zipfile.ZipFile(next((R/'RETURN').glob('*smoke_DONE*'))) as t:
 assert t.testzip()==None
 for k,b,num in [('cpu.log',b'PASS SIX DEVICES',7),('test.log',b'SHADOW_OK',2),('test.log',b'BRAM_HAT_OK',1),('depth.log',b'DEPTH_OK',1),('elab.log',b'exit=0',4)]:
  assert sum(b in t.read(x) for x in t.namelist() if x.endswith('/'+k))==num
 for w in ['hat_sehtag','mc_sehtag','crc32','aes128']:
  line=next(x for x in z.read('01_V3/out/G01/reg/'+w+'.log').decode().splitlines() if 'REG_SUMMARY' in x).split(' wl=')[1]
  assert any(line.encode() in t.read(n) for n in t.namelist() if n.endswith('/'+w+'.log'))
 print('Smoke, BRAM, RAM, differential, 4 workloads and 4 core checks OK')
with tempfile.TemporaryDirectory(dir=here) as temp:
 W=P(temp);d=W/'unit';d.mkdir()
 for n in [n for n in N if n.endswith(('util_impl.rpt','/util.rpt')) and '/out/' in n]:
  (d/'synth.rpt').write_bytes(z.read(n));parse(d)
 print('2025.1 reports parsed',len([n for n in N if n.endswith(('util_impl.rpt','/util.rpt')) and '/out/' in n]))
 for n in ['synth.dcp','synth_h.rpt','console.log','loops.rpt','check_timing.rpt','timing_synth.rpt']:write(d/n,'unit only')
 mark=W/'m.json';write(mark,json.dumps(dict(dir='unit',sig='a',hash=key(d))))
 assert valid(mark,'a')==d and valid(mark,'b')==None
 write(d/'synth.dcp','altered');assert valid(mark,'a')==None
 write(mark,'{');assert valid(mark,'a')==None
 print('resume unit OK')
b=here/'Fail12/TV12'
write(b/'engine/full/config.txt','INTENTIONAL_OMISSION')
for cmd,rc in [('01_START.cmd',1),('02_RESUME.cmd',1),('03_COLLECT.cmd',0)]:
 res=sp.run(['cmd.exe','/c',cmd],cwd=b,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT)
 print(cmd,res.returncode)
 assert res.returncode==rc
with zipfile.ZipFile(next((b/'RETURN').glob('*INCOMPLETE*'))) as t:
 assert not t.testzip() and any(b'altered engine/full/config.txt' in t.read(n) for n in t.namelist() if n.endswith('.err'))
print('negative input rejected, manual return verified')

