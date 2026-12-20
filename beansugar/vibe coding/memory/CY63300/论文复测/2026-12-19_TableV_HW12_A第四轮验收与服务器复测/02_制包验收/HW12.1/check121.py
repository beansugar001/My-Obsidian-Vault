import zipfile,hashlib,pathlib,collections,csv,io,re,statistics,json,math,gzip
from pathlib import Path as P
p=P(r'D:/xwechat_files/wxid_q9ug39l0kz9n22_1d46/msg/file/2026-12/RETURN_A_OFFLINE_20261218_113432.zip');z=zipfile.ZipFile(p);N=z.namelist();read=lambda x:z.read(x).decode('utf-8-sig','replace').replace('\r','')

import subprocess as sp,tempfile
here=P.cwd()
a=here/'T121/TV12/engine/main.py'
exec(a.read_text().split('act=sys.argv')[0].replace('P(__file__)','a'))
with zipfile.ZipFile(here/'TV12_1.zip') as f:
 assert not f.testzip()
 assert all(n.startswith('TV12/') and '/work/' not in n for n in f.namelist())
 assert len(jobs)==11
 for l in read(E/'SHA256.txt').splitlines():
  h,n=l.split('  ',1);assert sha(R/n)==h==hashlib.sha256(f.read('TV12/'+n)).hexdigest()
 for j in jobs:
  src,id=j.split('.')
  for n in read(E/src/(id+'.lst')).split():assert 'TV12/engine/'+src+'/'+n in f.namelist()
 f.extractall(here/'Bad121')
print('ZIP and all 11 manifests OK',sha(here/'TV12_1.zip'))
with zipfile.ZipFile(next((R/'RETURN').glob('*smoke_DONE*'))) as t:
 assert t.testzip()==None
 for l in t.read('evidence.sha256').decode().splitlines():
  h,n=l.split('  ',1);assert hashlib.sha256(t.read(n)).hexdigest()==h
 for k,b,num in [('cpu.log',b'PASS SIX DEVICES',7),('test.log',b'SHADOW_OK',2),('test.log',b'BRAM_HAT_OK',1),('depth.log',b'DEPTH_OK',1),('elab.log',b'exit=0',4)]:
  assert sum(b in t.read(x) for x in t.namelist() if x.endswith('/'+k))==num
 for w in ['hat_sehtag','mc_sehtag','crc32','aes128']:
  line=next(x for x in z.read('01_V3/out/G01/reg/'+w+'.log').decode().splitlines() if 'REG_SUMMARY' in x).split(' wl=')[1]
  assert any(line.encode() in t.read(n) for n in t.namelist() if n.endswith('/'+w+'.log'))
 print('Smoke, BRAM, RAM, differential, 4 workloads and 4 core checks OK')
with tempfile.TemporaryDirectory(dir=here) as temp:
 W=P(temp);d=W/'m_1';d.mkdir()
 for n in [n for n in N if n.endswith(('util_impl.rpt','/util.rpt')) and '/out/' in n]:
  (d/'synth.rpt').write_bytes(z.read(n));parse(d)
 print('2025.1 reports parsed',len([n for n in N if n.endswith(('util_impl.rpt','/util.rpt')) and '/out/' in n]))
 for n in ['synth.dcp','synth_h.rpt','console.log','loops.rpt','check_timing.rpt','timing_synth.rpt']:write(d/n,'unit only')
 mark=W/'m.json';write(mark,json.dumps(dict(job='m',dir='m_1',sig='a',hash=key(d))))
 cross=W/'other.json';write(cross,read(mark));assert valid(cross,'a') is None
 assert valid(mark,'a')==d and valid(mark,'b')==None
 write(d/'synth.dcp','altered');assert valid(mark,'a')==None
 write(mark,'{');assert valid(mark,'a')==None
 print('cross-job, damaged checkpoint, corrupt JSON, tool change OK')
 for n,x in [('01_V3/out/G15/impl/util_impl_hier.rpt',1),('02_SOC_Bench/out/protected_full/hier.rpt',1)]:
  (d/'synth_h.rpt').write_bytes(z.read(n));assert hat_resources(d)==x
 (d/'synth_h.rpt').write_bytes(P('D:/CYV19/original_SEHTAG_SOC/synth_h.rpt').read_bytes())
 (d/'synth.rpt').write_bytes(P('D:/CYV19/original_SEHTAG_SOC/synth.rpt').read_bytes())
 assert parse(d)[3]==20 and hat_resources(d)==0
 assert 'check_u_hat_BRAM' in review('both.SEHTAG_SOC',d,parse(d))[0]
 done={'both.SEHTAG_SOC':d.name};bad=set();assert not summary()
 row=next(x for x in csv.DictReader((W/'results.csv').open()) if x['job']=='both.SEHTAG_SOC')
 assert row['status']=='REVIEW' and row['LUT']=='26233' and 'check_u_hat_BRAM' in row['review_notes']
 print('Real HW10 20/0 BRAM mismatch retained and flagged. A G15 and protected_full 1 BRAM HAT read OK')
 import tkinter
 assert tkinter.Tcl().call('info','complete',read(E/'build.tcl'))
 print('Tcl complete only, no Vivado run')
 with zipfile.ZipFile(P(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\2026-12-19_TableV_HW12_A第四轮验收与服务器复测\01_发包\TV12.zip')) as old:
  for j in jobs:
   branch,id=j.split('.')
   for n in [id+'.lst','config.txt','core.xdc']+read(E/branch/(id+'.lst')).split()+['rtl/defines.v' if 'SEHTAG' in id else 'base/defines.v']:
    assert old.read('TV12/engine/'+branch+'/'+n)==(E/branch/n).read_bytes(),n
 print('all original design sources, defines, constraints, job files equal')
b=here/'Bad121/TV12'
write(b/'engine/full/config.txt','INTENTIONAL_OMISSION')
for cmd,rc in [('01_START.cmd',1),('02_RESUME.cmd',1),('03_COLLECT.cmd',0)]:
 res=sp.run(['cmd.exe','/c',cmd],cwd=b,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT)
 print(cmd,res.returncode)
 assert res.returncode==rc
with zipfile.ZipFile(next((b/'RETURN').glob('*INCOMPLETE*'))) as t:
 assert not t.testzip() and any(b'altered engine/full/config.txt' in t.read(n) for n in t.namelist() if n.endswith('.err'))
print('negative input rejected, manual return verified')

