import tempfile,zipfile,os,sys,hashlib,json,subprocess
from pathlib import Path as P
p=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D8.zip') as z:
 assert not z.testzip()
 z.extractall(p)
a=p/'TIV_D8'
P('access8').write_text(str(a))
os.chdir(a)
for f,h in json.loads(P('seal.json').read_text()).items():assert hashlib.sha256(P(f).read_bytes()).hexdigest()==h
os.environ['CY_BATCH']='1'
subprocess.run(['cmd','/c','03_RECOVER.cmd'],check=True)
e=a/'engine';sys.path.insert(0,str(e))
sys.argv=['dispatch.py','audit','xsim']
__file__=str(e/'dispatch.py')
exec((e/'dispatch.py').read_text(encoding='utf8').split('try:main()')[0])

seal=json.loads((a/'seal.json').read_text())
for k,h in seal.items():check(sha(a/k)==h,k)

for m in ['BASE','F8','F1']:
 d=work/m;shutil.copytree(e,d);os.chdir(d)
 design(m,True)
 for i in (0,6,10,12):
  k=compile_c(m=='BASE',i,100000,1000,'solo')
  check(sha(k+'.hex')==sha(a/'ROM_100k'/(k+'.hex')),k)
  log=P('long_'+k+'.log')
  sim(m,k,log,True)
  q=parse(log,m,i,100000,1000,'solo')
  print(m,k,q['net'],q['hits'],q['misses'],q['stalls'],flush=True)
pack('AUDIT_ONLY')
