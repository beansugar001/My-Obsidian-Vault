from pathlib import Path as P
from statistics import mean
from collections import Counter
import json,csv,math,sys,random,hashlib
def rows(p,name='ops.csv'):
 with (p/name).open() as f:yield from csv.DictReader(f)
def require(flag,msg):
 if not flag:raise ValueError(msg)
def stats(a):
 return dict(n=len(a),avg=mean(a),p99=sorted(a)[math.ceil(.99*len(a))-1],maximum=max(a),hist=dict(Counter(a)))
def audit(p):
 name=p.name
 log=(p/'console.log').read_text(errors='replace')
 require('PASS ' in log and 'FAIL ' not in log and 'ERROR:' not in log,'status')
 if name.startswith('MC_'):
  d={}
  for x in rows(p,'mc.csv'):
   n=int(x['n']);h=int(x['hits']);m=int(x['misses'])
   require(n==h+m and h+4*m==int(x['active_cycles']),'MC')
   d[x['ws']]=dict(n=n,hit=100*h/n,active=(h+4*m)/n)
  require(len(d)==7,'missing WS')
  return d
 if name=='X_long':
  a=list(rows(p,'long.csv'));require(len(a)==101 and int(a[-1]['pair'])==1000000,'pairs')
  return dict(pairs=int(a[-1]['pair']),cyclesPerPair=(int(a[-1]['tick'])-int(a[0]['tick']))/1000000,rolls=int(a[-1]['rollovers']))
 k,n,ops,aux=map(int,(p/'config.txt').read_text().split())
 if k==3:
  mc,pol=[int(x.split()[-1]) for x in (p/'all.v').read_text().splitlines() if x.startswith(('`define CAP ','`define POL '))]
  rng=random.Random(63300);rand=[rng.randrange(aux) for j in range(1024)]
  trace='random' if 'lookup' in name else name.split('_')[1]
  age=list(range(mc));obj=[-1]*mc
  warm=1260 if name.startswith('XIV_') and ops>=102060 else 0
  end=warm+100800 if warm else ops
  hits=0;total=0;first=0;last=0;hot=0;hh=0;cd=Counter();cum=0
  for i,x in enumerate(rows(p)):
   want=rand[i%1024] if trace=='random' else i%aux if trace=='a' or aux==1 else (i//2)%2 if i%2==0 else 2+(i//2)%(aux-2)
   h=int(x['hit']);delta=int(x['delta'])
   require(i==int(x['id']) and int(x['addr'],16)==0x20000000+16*want and h==(want in obj) and delta==4-3*h and int(x['live'])==aux,'query '+str(i))
   cum+=h
   require(int(x['hits'])+h==cum and int(x['misses'])==i+1-cum,'counter')
   v=obj.index(want) if h else obj.index(-1) if -1 in obj else max(range(mc),key=lambda j:age[j]-(3 if pol==4 and obj[j]<2 else 0))
   if not h:require(v==int(x['victim']),'victim')
   obj[v]=want;old=age[v];age=[0 if j==v else a+(a<old) for j,a in enumerate(age)]
   if i==warm:first=int(x['start'])
   if warm<=i<end:
    last=int(x['end_ex']);hits+=h;total+=delta;cd[delta]+=1;hot+=want<2;hh+=h*(want<2)
  require(i+1==ops,'rows')
  count=end-warm
  return dict(n=count,warm=warm,hit=100*hits/count,coldInclusive=100*cum/ops,service=total/count,window=(last-first)/count,hist=dict(cd),firstTwo=hot,firstTwoHits=hh,trace_sha256=hashlib.sha256((p/'trace.hex').read_bytes()).hexdigest())
 a=list(rows(p));require(len(a)==n*ops,'samples')
 for i,x in enumerate(a):
  require(int(x['round'])==i//ops and int(x['id'])==i%ops and int(x['start'])<=int(x['request'])<=int(x['hat'])<=int(x['finish']) and int(x['delta'])==int(x['end_ex'])-int(x['start']),'stamp')
 if k<2:
  b=list(rows(p,'checks.csv'));require(len(b)==n*(9+(ops-8)//2),'faults')
  for i,x in enumerate(b):
   j=i%(9+(ops-8)//2)
   require(int(x['round'])==i//(9+(ops-8)//2) and int(x['id'])==j and int(x['reason'])==(9 if j<9 else 12) and int(x['addr'],16)==0x20000000+16*(j%9) and x['write']=='0' and x['before']==x['after'],'fault')
  d={};g=list(rows(p,'boundary.csv'))
  if k==0:
   require(len(g)==len(a),'markers')
   d['markerDifference']=dict(Counter(int(y['marker_visible'])-int(x['end_ex']) for x,y in zip(a,g)))
  for stage in 'ABC':
   d[stage]=stats([int(x['delta']) for x in a if ('A' if int(x['id'])<8 else 'B' if int(x['id'])%2==0 else 'C')==stage])
  d['faults']=len(b);return d
 if k==4:
  require(all(int(x['live'])==i and int(x['addr'],16)==0x20000000+i*16 for i,x in enumerate(a)),'fill')
  return [int(x['delta']) for x in a]
 cap=int(name.split('_')[-1]);masks=(p/'masks.hex').read_text().splitlines();q=ops//4
 require(len(masks)==ops,'layouts')
 d={}
 for j,pct in enumerate([50,75,90,99]):
  arr=[];pos=[]
  for ii in range(q*j,q*(j+1)):
   x=a[ii];mask=int(masks[ii],16);free=(~mask)&((1<<cap)-1);slot=(free&-free).bit_length()-1
   require(int(x['live'])==mask.bit_count()==min(cap-1,int(cap*pct/100+.5)) and int(x['addr'],16)==0x20000000+16*slot,'mask')
   arr.append(int(x['delta']));pos.append(slot)
  d[pct]=dict(**stats(arr),slot=mean(pos),live=int(x['live']),unique=len(set(masks[q*j:q*(j+1)])),residualW4=dict(Counter(t-i//4 for t,i in zip(arr,pos))))
 return d
def collect(*roots):
 d={}
 for root in roots:
  for f in sorted(P(root).glob('*/DONE')):
   p=f.parent
   if p.name.startswith('failed_') or p.name=='long_probe':continue
   try:
    dest=p/'audit.json'
    if dest.exists() and dest.stat().st_mtime>max(f.stat().st_mtime,P(__file__).stat().st_mtime):v=json.loads(dest.read_text())
    else:
     v=audit(p);dest.write_text(json.dumps(v,indent=2))
    d[p.name]=v
   except Exception as e:print('AUDIT_FAIL',p,repr(e),flush=True)
 return d
if __name__=='__main__':
 d=collect(*sys.argv[1:]);P('audit.json').write_text(json.dumps(d,indent=2));print('verified',len(d))

