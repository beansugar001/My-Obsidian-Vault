import tempfile,zipfile,os,sys,hashlib,json,subprocess
from pathlib import Path as P
p=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D8.zip') as z:
 assert not z.testzip()
 z.extractall(p)
a=p/'TIV_D8'
P('final8x').write_text(str(a))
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
execute('selftest',19,10,1,['XSim validation only'])
for m in ('F8','F1'):
 os.chdir(work/'selftest'/m)
 for i in [13,14,9,4]:
  n,w=(1,0) if i==13 else (37,12)
  k=compile_c(False,i,n,w,'C')
  log=P('verify_'+k+'.log')
  sim(m,k,log,True)
  q=parse(log,m,i,n,w,'C')
  print(m,k,q['done5'],q['hit8'],q['miss8'],flush=True)
pack('AUDIT_ONLY')
print('SMOKE PASS',flush=True)
for m in ('F8','BASE','F1'):
 os.chdir(work/'selftest'/m)
 k=compile_c(m=='BASE',8,100000,1000,'C')
 check(sha(k+'.hex')==sha(a/'ROM_100k'/(k+'.hex')),k)
 log=P('large_'+k+'.log')
 sim(m,k,log,True)
 q=parse(log,m,8,100000,1000,'C')
 print('100k',m,k,q['done5'],q['hit8'],q['miss8'],q['net'],flush=True)
