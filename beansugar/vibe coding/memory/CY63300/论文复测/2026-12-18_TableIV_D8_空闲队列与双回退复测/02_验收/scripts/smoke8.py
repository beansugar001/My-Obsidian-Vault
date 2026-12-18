import tempfile,zipfile,os,sys,hashlib,json,subprocess
from pathlib import Path as P
p=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D8.zip') as z:
 assert not z.testzip()
 z.extractall(p)
a=p/'TIV_D8'
P('tested8').write_text(str(a))
os.chdir(a)
for f,h in json.loads(P('seal.json').read_text()).items():assert hashlib.sha256(P(f).read_bytes()).hexdigest()==h
os.environ['CY_BATCH']='1'
subprocess.run(['cmd','/c','03_RECOVER.cmd'],check=True)
e=a/'engine';sys.path.insert(0,str(e))
sys.argv=['dispatch.py','audit','xsim']
__file__=str(e/'dispatch.py')
exec((e/'dispatch.py').read_text(encoding='utf8').split('try:main()')[0])
os.chdir(e)
import csv
output=[]
for m in ['F8','F1','BASE','SEHTAG','W8','W4']:
 design(m,True)
 for i in ([8,14,9,4,13,11,0,6,10,12,2] if m in ('F8','F1') else [8,14,9,4,13,0,6,10,12] if m=='BASE' else [8,14,9,4]):
  for kind in (['C','solo'] if i in (0,6,10,12,11,2) else ['C']):
   n,w=(1,0) if i==13 else (37,12)
   k=compile_c(m=='BASE',i,n,w,kind)
   log=P(m+k+'.log')
   sim(m,k,log,True)
   q=parse(log,m,i,n,w,kind)
   print(m,k,'PASS',q['net'],q['done5'],q['pool5'],q['hit8'],q['miss8'],flush=True)
   if i!=13:
    output.append(dict(mode=m,scenario=cases[i],trial=1,kind=kind,log=log.name,**q))
    save(a/'xcheck.csv',output)
print('DONE',flush=True)
