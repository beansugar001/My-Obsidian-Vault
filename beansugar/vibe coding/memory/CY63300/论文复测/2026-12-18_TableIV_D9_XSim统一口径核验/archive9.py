import csv,re,hashlib,shutil,time,sys
from pathlib import Path as P
a=P(__file__).resolve().parent
dest=P(sys.argv[1])
dest.mkdir(exist_ok=True)
def sync(p):
 q=dest/p.relative_to(a);q.parent.mkdir(parents=True,exist_ok=True)
 if not q.exists() or q.stat().st_size!=p.stat().st_size:shutil.copy2(p,q)
for p in a.iterdir():
 if p.is_file():sync(p)
for name in ['engine','repeat','probe','ROM_100k']:
 for p in (a/name).rglob('*'):
  if p.is_file() and not set(p.parts).intersection({'xsim.dir','.Xil','__pycache__'}) and p.suffix not in ['.wdb','.pb','.jou']:sync(p)
def update():
 rows=[]
 for m in ['BASE','W8']:
  d=a/'audit9'/m
  for p in d.glob('*'):
   if p.is_file() and p.suffix in ['.f','.tcl','.txt','.vcd','.log','.dis','.hex','.elf','.c']:sync(p)
  for s in ['LWhit','LWpaper','SWhit','SWpaper','LDMetahit','LDpaper','warmPair','pair','scatter','near245']:
   if s.startswith('LD') and m=='BASE':continue
   p=d/(s+'.log')
   if not p.exists():continue
   t=p.read_text(errors='replace')
   if '$finish called' not in t:continue
   completed=t.split('$finish called')[:-1]
   sig=[re.findall('^D3 .*',block,re.M) for block in completed]
   assert all(x==sig[0] for x in sig)
   t=completed[0]
   v={k:int(x) for l in t.splitlines() if l.startswith(('D3 ','TB ','WIN ')) for k,x in re.findall(r'(\w+)=(\d+)',l)}
   ok=v.get('ok')==1 and v['faults']==0 and v['n']==100000 and v['empty']==v['empty_tb'] and v['net']==v['gross']-v['empty'] and v['delta']==v['stalls']==v['frozen']
   if m=='W8':
    if s in ['pair','warmPair','scatter','near245']:ok &= v['req5']==v['free5']==100000
    else:ok &= v['hits']+v['misses']==100000
   rows.append([m,s,'pair' if s in ['pair','warmPair','scatter','near245'] else 'C iteration',ok,v['net']/100000,v['stalls']/100000,*[v.get(k,'') for k in 'hits misses checked meta req5 free5'.split()],p.relative_to(a)])
 with (dest/'C100k.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow('mode scene unit count_check net CSR hits misses checked meta alloc free log'.split());w.writerows(rows)
 sync(a/'audit.txt');sync(a/'resume.txt')
 print(len(rows),flush=True)
 return len(rows)
for j in range(800):
 count=update()
 if count==18 or len(sys.argv)<3:break
 time.sleep(30)
