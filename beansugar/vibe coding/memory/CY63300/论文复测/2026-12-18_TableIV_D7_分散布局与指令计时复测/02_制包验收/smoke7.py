import tempfile,zipfile,os,sys,hashlib,json,subprocess
from pathlib import Path as P
p=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D7_release.zip') as z:
 assert not z.testzip()
 z.extractall(p)
a=p/'TIV_D7'
P('tested7').write_text(str(a))
os.chdir(a)
for f,h in json.loads(P('seal.json').read_text()).items():assert hashlib.sha256(P(f).read_bytes()).hexdigest()==h
os.environ['CY_BATCH']='1'
subprocess.run(['cmd','/c','03_RECOVER.cmd'],check=True)
e=a/'engine';sys.path.insert(0,str(e))
sys.argv=['dispatch.py','audit','xsim']
__file__=str(e/'dispatch.py')
exec((e/'dispatch.py').read_text(encoding='utf8').split('try:main()')[0])
os.chdir(e)
for m in ['BASE','W8','SEHTAG','W4']:
 design(m,True)
 for i,kind in ([(14,'C'),(14,'ctrl'),(14,'solo'),(8,'C')] if m=='BASE' else [(14,'C'),(9,'C')] if m!='SEHTAG' else [(11,'C'),(11,'ctrl'),(11,'solo'),(6,'solo'),(14,'C'),(9,'C')]):
  k=compile_c(m=='BASE',i,37,12,kind)
  log=P(m+k+'.log')
  sim(m,k,log,True)
  q=parse(log,m,i,37,12,kind)
  print(m,k,'PASS',q['net'],q['done5'],q['pool5'],flush=True)
print('DONE',flush=True)

