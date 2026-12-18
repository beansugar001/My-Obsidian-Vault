import zipfile,tempfile,os,sys,hashlib,json,csv
from pathlib import Path as P
p=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D8.zip') as z,zipfile.ZipFile('D8pre.zip') as prev:
 assert not z.testzip()
 changed=[k for k in z.namelist() if z.read(k)!=prev.read(k)]
 print('changed',changed,flush=True)
 assert all('/docs/' in k or k.endswith('/seal.json') for k in changed)
 z.extractall(p)
a=p/'TIV_D8'
P('ready8').write_text(str(a))
e=a/'engine';sys.path.insert(0,str(e))
sys.argv=['dispatch.py','audit','icarus']
__file__=str(e/'dispatch.py')
exec((e/'dispatch.py').read_text(encoding='utf8').split('try:main()')[0])
for k,h in json.loads((a/'seal.json').read_text()).items():check(sha(a/k)==h,k)
matrix=list(csv.DictReader((a/'manifest.csv').open()))
assert len(matrix)==171
for v in matrix:check(sha(a/'ROM_100k'/v['hex'])==v['sha256'],v)
for m in ['F8','F1','BASE']:
 d=work/m;shutil.copytree(e,d);os.chdir(d)
 design(m)
 for i in [4,8,9,14,13]:
  n,w=(1,0) if i==13 else (37,12)
  k=compile_c(m=='BASE',i,n,w,'C')
  log=P(k+'.log');sim(m,k,log)
  q=parse(log,m,i,n,w,'C')
  print(m,k,q['done5'],q['hit8'],q['miss8'],flush=True)
pack('AUDIT_ONLY')
