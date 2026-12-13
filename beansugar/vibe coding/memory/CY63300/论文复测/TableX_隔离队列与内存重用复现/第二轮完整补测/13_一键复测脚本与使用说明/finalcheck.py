from run import *
import statistics,math,collections
A,B,d=map(lambda t:Path(t).resolve(),sys.argv[1:4])
def read(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
papers=[(9.6,10,11),(11.2,12,13),(8.4,9,10)]
proof=[]
for i,(avg,q,mx) in enumerate(papers):
 bins=[(q-1,k) for k in [41,81,61]]
 k=bins[i][1]
 seq=[q-1]*k+[q]*(99-k)+[mx]
 assert (statistics.mean(seq),seq[98],max(seq))==(avg,q,mx)
 proof.append(dict(math_only=True,n=100,frequency=dict(collections.Counter(seq)),linear=statistics.quantiles(seq,n=100,method='inclusive')[98]))
js(d/'math_only.json',proof)
# recompute fields from frequency distribution and raw data
records=read(d/'stats.csv')
for root2 in (A,B):
 for v in ('rev34','r6'):
  rows=read(root2/('' if v=='rev34' else v)/'perf/actual.csv')
  for t in records:
   if t['version']!=v:continue
   z=[r for r in rows if r['stage']==t['stage'] and r['group'].split('_')[0]==t['repeat']]
   x=sorted(int(r[t['boundary']]) for r in z);n=len(x)
   mean=sum(x)/n
   actual=dict(n=n,mean=mean,min=x[0],max=x[-1],median=(x[(n-1)//2]+x[n//2])/2,sd=math.sqrt(sum((a-mean)**2 for a in x)/n),success=sum(r['valid']=='1' and r['ex']=='0' for r in z))
   for p in [90,95,99]:actual['p'+str(p)]=x[(n*p-1)//100]
   assert all(math.isclose(float(t[k]),val) for k,val in actual.items()) and int(t['failed'])==n-actual['success']
   assert t['hist']==str(dict(collections.Counter(x)))
  for stage in 'ABC':
   y=[int(r['T2']) for r in rows if r['stage']==stage and r['group'].startswith('20_')]
   ref=read(hist/'data/phase4_lat_rev34_sys_handler.csv')
   assert y==[int(r['cycles']) for r in ref if r['stage']==dict(A='fill_free_A0_A7',B='evict_free_A8',C='reuse_alloc_A0')[stage]]
 for sub in ['','r6']:
  rows=read(root2/sub/'stress/actual.csv')
  for g in ['17','101','1701','63300','20261213','steady']:
   z=[r for r in rows if r['group']==g and r['stage'] in ('mix','long')]
   assert len(z)==(2000 if g=='steady' else 1000) and all(r['match']=='1' and r['valid']=='1' for r in z)
  for op in ['1','2']:
   x=[int(r['T2']) for r in rows if r['stage']=='long' and r['op']==op]
   assert len(x)==1000
 assert sha(root2/'span/span.json')==sha(A/'span/span.json')
 assert len(json.loads((root2/'negative/caught.json').read_text()))==1
print('two passes, 36 groups, all metrics independently verified; 20 trials match archive')
with (d/'differences.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['stage','metric','paper','measured','delta','relative_pct'])
 for stage,paper in zip('ABC',papers):
  row=next(r for r in records if r['version']=='rev34' and r['repeat']=='1000' and r['boundary']=='T2' and r['stage']==stage)
  for name,target in zip(['mean','p99','max'],paper):
   v=float(row[name]);w.writerow([stage,name,target,v,round(v-target,4),round(100*(v-target)/target,4)])
# Produce a data-driven plot without plotting dependencies
plot=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="450"><rect width="100%" height="100%" fill="white"/><g font-family="Microsoft YaHei, sans-serif" fill="#14304a"><text x="34" y="39" font-size="24">Table X   单次操作周期 · 1000 轮</text><text x="36" y="69" fill="#416ca8">蓝色　论文</text><text x="180" y="69" fill="#057a6a">绿色　指令封装实测</text>']
for i,r in enumerate(read(d/'differences.csv')):
 x=55+100*i
 for j,(key,color) in enumerate([('paper','#416ca8'),('measured','#057a6a')]):
  val=float(r[key]);height=val*17;px=x+j*36
  plot.append(f'<rect x="{px}" y="{355-height}" width="32" height="{height}" fill="{color}"/><text text-anchor="middle" x="{px+16}" y="{346-height}">{val:g}</text>')
 plot.append(f'<text x="{x+34}" y="380" text-anchor="middle">{r["metric"]}</text>')
for i,s in enumerate(['填满队列','第九次释放','首次重用']):plot.append(f'<text x="{185+300*i}" y="418" font-size="19" text-anchor="middle">{s}</text>')
put(d/'TableX.svg',''.join(plot)+'</g></svg>')
print('comparison plot generated')
