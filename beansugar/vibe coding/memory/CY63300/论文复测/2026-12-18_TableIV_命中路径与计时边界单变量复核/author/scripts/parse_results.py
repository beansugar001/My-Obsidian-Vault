import argparse, csv, math, statistics
from collections import defaultdict

FIELDS = ['cycles','instret','mc_hit','mc_miss','hat_refill','hat_alloc_scan','hat_state_update','stall','exceptions']

def percentile(vals, q):
    if not vals: return math.nan
    x=sorted(vals); pos=(len(x)-1)*q; lo=int(pos); hi=min(lo+1,len(x)-1); f=pos-lo
    return x[lo]*(1-f)+x[hi]*f

p=argparse.ArgumentParser(description='Aggregate SEHTAG CSV rows; ignores comment lines beginning with #.')
p.add_argument('csv_file'); p.add_argument('--out',default='summary.csv')
a=p.parse_args()
groups=defaultdict(list)
with open(a.csv_file,newline='',encoding='utf-8') as f:
    rows=(line for line in f if not line.lstrip().startswith('#'))
    for row in csv.DictReader(rows):
        if not row.get('test'): continue
        key=(row['test'],row.get('config',''),row.get('seed',''))
        parsed={k:float(row.get(k,0) or 0) for k in FIELDS}
        parsed['iterations']=float(row.get('iterations',0) or 0)
        parsed['pass']=int(float(row.get('pass',0) or 0))
        groups[key].append(parsed)
with open(a.out,'w',newline='',encoding='utf-8') as f:
    cols=['test','config','seed','n','pass_all','cycles_mean','cycles_stdev','cycles_p50','cycles_p99','cycles_max','cycles_per_op','hit_rate','hat_refill_per_op','stall_per_op']
    w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
    for (test,cfg,seed),rs in sorted(groups.items()):
        cyc=[r['cycles'] for r in rs]; total_it=sum(r['iterations'] for r in rs)
        hit=sum(r['mc_hit'] for r in rs); miss=sum(r['mc_miss'] for r in rs)
        w.writerow(dict(test=test,config=cfg,seed=seed,n=len(rs),pass_all=int(all(r['pass'] for r in rs)),
            cycles_mean=statistics.fmean(cyc),cycles_stdev=statistics.stdev(cyc) if len(cyc)>1 else 0,
            cycles_p50=percentile(cyc,.5),cycles_p99=percentile(cyc,.99),cycles_max=max(cyc),
            cycles_per_op=(sum(cyc)/total_it if total_it else math.nan),
            hit_rate=(hit/(hit+miss) if hit+miss else math.nan),
            hat_refill_per_op=(sum(r['hat_refill'] for r in rs)/total_it if total_it else math.nan),
            stall_per_op=(sum(r['stall'] for r in rs)/total_it if total_it else math.nan)))
