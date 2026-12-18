import tempfile,zipfile,os,subprocess as sp,hashlib,shutil
from pathlib import Path as P
a=P('checksD6').resolve();a.mkdir(exist_ok=True)
def unzip():
 p=P(tempfile.mkdtemp())
 with zipfile.ZipFile('TIV_D6.zip') as z:z.extractall(p)
 return p/'TIV_D6'
def check(p,cmd,tag,expect):
 with (a/(tag+'.txt')).open('wb') as f:
  r=sp.run(['cmd.exe','/d','/c',cmd],env=dict(os.environ,CY_BATCH='1'),cwd=p,stdout=f,stderr=sp.STDOUT)
 assert r.returncode==expect
 q=max((p/'RETURN').glob('*.zip'),key=lambda x:x.stat().st_mtime_ns)
 with zipfile.ZipFile(q) as f:
  assert not f.testzip()
  print(tag,f.read('status.txt'))
 shutil.copy(q,a)
p=unzip()
check(p,'03_RECOVER.cmd','no_data',0)
with zipfile.ZipFile('TIV_D5_release.zip') as z:(p/'seal.json').write_bytes(z.read('TIV_D5/seal.json'))
check(p,'01_START.cmd','wrong_version',1)
assert 'not D6' in (a/'wrong_version.txt').read_text()
p=P(P('where_step6').read_text())
check(p,'03_RECOVER.cmd','recover',0)
v=p/'results/xsim/FORMAL/selftest/SEHTAG/allocation.vcd'
log=v.with_name('SEHTAGwarmPair_C_01.log')
shutil.copy(v,a);shutil.copy(log,a);shutil.copy(p/'interactive.log',a)
names={};val={};c=0
with (a/'edges.csv').open('w') as out:
 print('tick,start,enable,state,pool_found,freeze,valid,finish',file=out)
 for line in v.read_text().splitlines():
  if line.startswith('$var'):
   s=line.split();names[s[3]]=s[4]
  if line.startswith('b'):
   x,s=line.split();val[names[s]]=x[1:]
  if line and line[0] in '01xz':
   s=names[line[1:]]
   if s=='clk' and line[0]=='1' and val.get('rst')=='1':
    c+=1
    print(c,*[val[k] for k in ['start','hat_enable','state','pool_found_comb','freeze','hat_valid','finish_op']],sep=',',file=out)
   val[s]=line[0]
import csv,re
rows={int(v['tick']):v for v in csv.DictReader((a/'edges.csv').open())}
count=0
for l in log.read_text().splitlines():
 if l.startswith('A5 '):
  q={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',l)}
  if q['finish'] not in rows:continue
  assert rows[q['tick']]['start']=='1' and rows[q['accept']]['enable']=='1' and int(rows[q['pool_tick']]['state'],2)==3 and rows[q['pool_tick']]['pool_found']=='1' and rows[q['finish']]['finish']=='1'
  count+=1
assert count>0
print(count,'verified')


