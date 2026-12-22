from pathlib import Path as P
from collections import Counter
import re,csv,json,hashlib,zipfile
w=P('D:/CY_SIM/P15k')
a=P('D:/obsidianvaults/笔记/beansugar/vibe coding/memory/CY63300/论文复测/P1.5_非位图统一架构/v1/P1.5k')
out=P(__file__).resolve().parent
def read(f):
 with f.open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def fields(l):return dict((k,int(n))for k,n in re.findall(r'(\w+)=(\d+)',l))
def net(d):return (d['mbox0']-d['mbox1'])/d['mbox2']
def write(fn,rows):
 with (out/fn).open('w',encoding='utf-8-sig',newline='') as fd:
  z=csv.DictWriter(fd,fieldnames=rows[0]);z.writeheader();z.writerows(rows)
logs=[];regions={};extra=[];totals={};details={}
for f in sorted(w.glob('0[2-6]_*/**/run*.txt')):
 text=f.read_text(errors='replace')
 reg=[fields(l) for l in text.splitlines() if l.startswith('REGION_END ')]
 passed=[fields(l) for l in text.splitlines() if l.startswith('SIM_PASS ')]
 codes=Counter(re.findall(r'TRAP_EVENT .*?code=(\d+)',text))
 name=str(f.relative_to(w))
 logs.append(dict(file=name,sha256=sha(f),pass_lines=len(passed),fail='SIM_FAIL' in text,regions=len(reg),trap_codes=dict(codes)))
 assert len(passed)==1 and 'SIM_FAIL' not in text and 'Vivado Simulator' in text or (len(passed)==1 and 'SIM_FAIL' not in text and 'xsim' in text.lower())
 regions[name]=reg
 if 'run_calib' in name:
  r=reg[0];extra.append(dict(config=f.parent.name,net=net(r),loop=net(reg[1]),ex=r['d_alloc_ex']/r['d_alloc'],first=r['d_alloc_first']/r['d_alloc'],stall=r['d_alloc_sec']/r['d_alloc'],free_ex=r['d_free_ex']/r['d_free'],hex_sha=sha(f.parent/'fw.hex')))
 if 'run_t10' in name:
  v=reg
  with (f.parent/'ops_t10.csv').open() as fp:
   ops=[r for r in csv.DictReader(fp) if r['in_region']=='1']
  details[f.parent.name]=dict(ex=[int(o['ex_lat'])for o in ops[:10]],sw=[v[2]['mbox2']/8,v[2]['mbox3'],v[4]['mbox2']],trap_counts=[r['d_trap'] for r in v],codes=dict(codes),reuse_ok=v[2]['mbox0']==v[2]['mbox1']==0x20000000,gen=ops[9]['gen'],long_ops=len(ops[10:]),long_pair=v[4]['mbox0']/v[4]['mbox1'])
assert len(logs)==55
write('audit55.csv',logs);write('bridge.csv',extra)
print('bridge',[(u['config'],u['net'],u['first'],u['hex_sha'][:8])for u in extra]);print('tableX',details)
ref=[11.2,9.3,18.5,9.8,7.5,2,5.2,2.1,5.1,9.6]
r4=[]
for i,target in enumerate(ref,1):
 vals=[]
 for mode in ('s','b'):
  key=f'run_{mode}_r{i}.txt';rs=next((r for f,r in regions.items() if f.endswith(key)),[])
  if rs:
   n=sum(r['mbox2'] for r in rs);avg=sum(r['mbox0']-r['mbox1'] for r in rs)/n
   vals.append(avg)
   if mode=='s': count=n
 x=vals[0];pct=100*(x/target-1)
 r4.append(dict(row=i,paper=target,base=vals[1] if len(vals)>1 else '',measured=x,extra=x-vals[1] if len(vals)>1 else '',err=pct,n=count))
write('TableIV_net.csv',r4);print('IV',[(round(r['measured'],5),round(r['err'],2))for r in r4],sum(abs(r['err'])<=10 for r in r4))
x12=[]; k11=read(a/'03_结果/k11_results.csv')
for f,rr in regions.items():
 if '05_k05' in f and 'occ' in f:
  cap,occ=map(int,re.search('run_c(\\d+)_occ(\\d+)',f).groups())
  refval=float(next(x['paper'] for x in k11 if x['item']==f'CAP{cap}_Alloc_{occ}pct'))
  d,b=rr
  x12.append(dict(cap=cap,occupancy=occ,paper=refval,snapshot_live=d['mbox3'],snap_n=d['mbox2'],snap_cycles=net(d),snapshot_pct=100*(net(d)/refval-1),steady_live_before_inferred=b['mbox3']-1,steady_n=b['mbox2'],steady_cycles=net(b),steady_pct=100*(net(b)/refval-1),limited=d['mbox3']!=b['mbox3']))
x12.sort(key=lambda r:(r['cap'],r['occupancy']));write('TableXII_windows.csv',x12)
print('XII',len(x12),sum(r['limited'] for r in x12),sum(abs(r['snapshot_pct'])<=5 for r in x12),sum(abs(r['steady_pct'])<=5 for r in x12))
x14=[]
for f,rr in regions.items():
 if '06_k06' not in f:continue
 m,s=map(int,re.search('mc(\\d+)_s(\\d+)',f).groups());r=rr[0];n=r['mbox2']
 refv={4:(5.1,3.15),8:(5.1,2.58),16:(2.1,2.1)}[m][s]
 x14.append(dict(MC=m,scenario='ab'[s],n=n,paper=refv,raw=r['mbox0']/n,empty=r['mbox1']/n,net=net(r),net_pct=100*(net(r)/refv-1),hits=r['d_mc_hit'],misses=r['d_mc_miss']))
write('TableXIV_windows.csv',x14)
print('XIV',[(v['MC'],v['scenario'],v['raw'],v['net'],round(v['net_pct'],2))for v in x14])
h=[t.split('  ',1) for t in (a/'01_证据索引/SHA256.txt').read_text(encoding='utf-8-sig').splitlines() if t]
print('SHA',sum(sha(a/p)==digest for digest,p in h),len(h))
with zipfile.ZipFile(next((a/'06_复现包').glob('*.zip')))as z:
 print('zip',z.testzip(),len(z.namelist()),[p for p in z.namelist() if p.endswith('.py')])
(out/'review.json').write_text(json.dumps(dict(regions=regions,tableX=details),indent=2),encoding='utf8')
