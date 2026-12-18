from pathlib import Path as P
import shutil,json,hashlib,zipfile,os,csv,re
o=P('2026-12-18_TableIV_D3_C源码与双计数全量复测')
z=o/'01_发给同学';ev=o/'02_制包验收';long=o/'03_XSim十万次单轮';doc=o/'04_分析与记录'
for p in (z,ev,long,doc,o/'05_正式回传'):p.mkdir(exist_ok=True,parents=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
t=P(os.environ['TEMP'])
a=P(P('finalX3').read_text().strip())
b=t/'iv3_ic_finalb/TIV_D3'
with zipfile.ZipFile('TIV_D3.zip') as f:
 assert not f.testzip()
 assert f.read('TIV_D3/control/TIV_D2.zip')==P('TIV_D2.zip').read_bytes()
 for file in f.namelist():
  for root in (a,b):assert (root.parent/file).read_bytes()==f.read(file)
shutil.copy('TIV_D3.zip',z)
hashes=[]
for engine,root in [('xsim',a),('icarus',b)]:
 p=root/'results'/engine/'AUDIT/audit'
 f=next((root/'RETURN').glob('*AUDIT_ONLY*.zip'))
 with zipfile.ZipFile(f) as q:
  assert not q.testzip()
  assert q.read('results/'+engine+'/AUDIT/audit/rounds.csv')==(p/'rounds.csv').read_bytes()
 assert len(list(csv.DictReader((p/'rounds.csv').open(encoding='utf-8-sig'))))==13
 hashes.append(sha(p/'rounds.csv'))
 shutil.copy(f,ev)
 for n in ('summary.csv','rounds.csv','table_IV.csv','coverage.csv'):shutil.copy(p/n,ev/(engine+'_'+n))
assert hashes[0]==hashes[1]
(ev/'两个仿真器逐行一致.txt').write_text(hashes[0]+'  rounds.csv  N=37 R=1\n')
shutil.copytree('d3_evidence',ev/'拒错补收',dirs_exist_ok=True)
s=t/'iv3_step_finalb/TIV_D3'
assert 'full BASE BASELWhit_01/20' in (s/'step.log').read_text(errors='replace')
shutil.copy(s/'step.log',ev/'一次管道输入EOF.log')
inter=P(P('where_step').read_text().strip())
assert 'RuntimeError: operator paused' in (inter/'interactive.log').read_text()
shutil.copy(inter/'interactive.log',ev/'手动入口主动暂停.log')
shutil.copy(t/'d3test11/xs.log',ev/'开发阶段19次LW命中.log')
for p in (inter/'RETURN').glob('*FAILED*.zip'):shutil.copy(p,ev)
for p in (s/'RETURN').glob('*FAILED*.zip'):shutil.copy(p,ev)
for n in ('contrast.log','rtl/tinyriscv.v','SEHTAGLWmiss.hex'):
 shutil.copy(t/'iv3_no_shadow_B'/n,ev/('no_restore_'+P(n).name))
assert sha(ev/'no_restore_SEHTAGLWmiss.hex')==sha(b/'results/icarus/AUDIT/audit/SEHTAG/SEHTAGLWmiss.hex')
for n in ('long.log','base_long.log','commands.txt','SEHTAG.build.log','BASE.build.log','tb.v'):
 shutil.copy(t/'iv3_longB'/n,long)
for name in ['BASE','SEHTAG']:
 for suffix in ('hex','elf','dis','bin'):
  p=a/'ROM_100k'/(name+'LWhit.'+suffix);shutil.copy(p,long)
 assert sha(t/'iv3_longB'/(name+'LWhit.hex'))==sha(a/'ROM_100k'/(name+'LWhit.hex'))
for file in ['long.log','base_long.log']:
 st=(long/file).read_text()
 assert 'D3 n=100000 empty=400004 net=600076' in st and 'sink=101000 ok=1 faults=0' in st and 'gross=1000080' in st
for p in (a/'docs').glob('*.md'):shutil.copy(p,doc)
for p in ['checks3.py','prep3.py','buttons3.py','formal3.py','store3.py']:shutil.copy(p,doc)
(o/'回收登记.csv').write_text('包名,SHA256,执行人,平台,计划轮数,状态,回传哈希\nTIV_D3.zip,'+sha(z/'TIV_D3.zip')+',待登记,XSim,260,正式待回传,\n',encoding='utf-8-sig')
shutil.copy('D3notes.md',o/'00_制包记录与验收结论.md')
(o/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(o).as_posix()+'\n' for p in sorted(o.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt'),encoding='utf8')
print(sha(z/'TIV_D3.zip'))

