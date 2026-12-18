from pathlib import Path as P
import sys,os,tempfile,zipfile,json,shutil,csv
home=P.cwd()
d=home/'hwtest'/'historical_replay';d.mkdir(exist_ok=True)
tmp=P(tempfile.mkdtemp(prefix='hwproof'))
os.environ['PATH']=r'D:\Xilinx\Vivado\2022.2\bin;'+os.environ['PATH']
with zipfile.ZipFile(next((home/'hwtest/VI').glob('Table*.zip'))) as z:z.extractall(tmp/'code')
sys.path.insert(0,str(tmp/'code'));import fp
with zipfile.ZipFile(next((home/'V7/dist').glob('CY_TableVI_R*.zip'))) as z:z.extractall(tmp/'src')
os.chdir(tmp/'src')
ids=['BASE_CORE','SEHTAG_CORE']
with zipfile.ZipFile(home/'V7/handoff/core_handoff.zip') as z:
 m=json.loads(z.read('handoff.json'));key=m['key'];key.update(part='xc7z020clg400-1',top='tinyriscv')
 files=[n.split('/',1)[1] for n in m['hash'] if n.startswith('BASE_CORE/')]
 for n,h in m['hash'].items():
  z.extract(n)
  assert fp.sha(n)==h
rows=[]
for i in ids:
 for stage,f in [('synth','synth.rpt'),('route','routed.rpt')]:
  rows.append(dict(id=i,stage=stage,**fp.util(i+'/'+f)))
fp.export(ids,files,key,rows)
def run(*args,log):
 assert args[-1]=='probe'
 shutil.copy(next((home/'V7/evidence').glob('CY_TableVI*/out/smoke*/probe.log')),log)
def save(n,rows):
 with (d/(n+'.csv')).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
fp.test(run,save,'VI','run',P.cwd())
print('R7 historical export/import OK')
os.chdir(tmp/'code')
try:fp.test(run,save if False else lambda *x:None,'VI','run',tmp/'src')
except ValueError as e:
 assert str(e)=='implementation key mismatch';print('HW9 rejects R7 OK')
else:raise ValueError('cross-version accepted')

