from pathlib import Path
import hashlib,csv,collections,sys
r=Path(sys.argv[1])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
files=[l.split('  ',1) for l in next(r.glob('18*/SHA256SUMS.txt')).read_text(encoding='utf-8-sig').splitlines()]
bad=[f for h,f in files if not (r/f).exists() or sha(r/f)!=h]
print(len(files),len(bad),bad[:4])
logs={p.name:p for p in r.rglob('*.log')}
a=collections.defaultdict(list)
for x in csv.DictReader(next(r.glob('14*/all_runs_detailed.csv')).open(encoding='utf-8-sig')):
 p=logs.pop(x['log_file'])
 assert sha(p)==x['log_sha256']
 line,=[l for l in p.read_text(errors='replace').splitlines() if l.startswith('T4F20_RESULT,')]
 q=dict(t.split('=',1) for t in line.split(',')[1:])
 assert all(x[k]==v for k,v in q.items())
 assert q['pass']=='1' and all(int(q[k])==0 for k in ['xz','xz_ctrl','xz_bus','faults'])
 n=int(q['n_ops'])
 c=(int(q['t_meas_e'])-int(q['t_meas_s'])-int(q['t_emp_e'])+int(q['t_emp_s']))/n
 assert abs(float(q['t5_cyc_per_op'])-c)<1e-6
 if x['phase'] in ('core120','miss100k_exact','base_ctrl'):
  assert int(q['commits_ldm'])+int(q['commits_ls'])==n
  if x['phase']!='base_ctrl':
   assert int(q['mc_hits'])+int(q['mc_misses'])==n and int(q['mc_misses'])==int(q['mc_refills']) and c==2+3*int(q['mc_misses'])/n
  print('',end='')
 a[x['phase']].append((n,c,x['group'],int(x['round'])))
print('remaining',len(logs))
for k,v in a.items():print(k,len(v),sum(t[0] for t in v),set(t[1] for t in v),len(set(t[2:] for t in v)))
print(sum(t[0] for v in a.values() for t in v))
