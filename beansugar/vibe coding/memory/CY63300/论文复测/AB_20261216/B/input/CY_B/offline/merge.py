from run import *
def audit(role,mode):
 tasks=jobs(role,mode=='smoke')
 with zipfile.ZipFile(f'return_{role}_{mode}.zip') as z:
  assert len(z.namelist())==len(set(z.namelist()))
  assert sum(x.file_size for x in z.infolist())<1024**3
  checks={l[66:]:l[:64] for l in z.read('SHA256.txt').decode().splitlines()}
  assert set(checks)==set(z.namelist())-{'SHA256.txt'}
  for f,h in checks.items():assert sha(z.read(f))==h,f
  meta=json.loads(z.read('info.json'))
  assert meta['role']==role and meta['inputs']==manifest() and meta['smoke']==(mode=='smoke')
  if meta['failures']:raise ValueError(z.read('errors.txt')[:1400])
  assert meta['passed']==meta['expected']==len(tasks)
  rows=[check(role,j,z.read(name(j)+'.log')) for j in tasks]
  assert dump(rows)==z.read('results.csv')
  return dict(zip(tasks,rows))
def stats(data):
 for r in data:
  assert r['policy'] in (3,4)
 for field in ('pct','cpu_cyc'):
  groups={}
  for r in data:
   if field in r and r['order'].startswith('s'):groups.setdefault((r['cap'],r['policy'],r['ws']),[]).append(r)
  for (n,p,w),g in sorted(groups.items()):
   assert len(g)==12
   v=[x[field] for x in g];target=g[0]['paper_B' if field=='pct' else 'paper_cycles']
   yield dict(cap=n,policy=p,ws=w,field=field,seeds=len(v),mean=statistics.mean(v),sd=statistics.stdev(v),low=min(v),high=max(v),paper_B=target,mean_minus_paper=statistics.mean(v)-target,MAE=statistics.mean(abs(x-target) for x in v),inside_range=int(min(v)<=target<=max(v)))
def merge(mode):
 a,b=[audit(role,mode) for role in 'AB']
 combined=[]
 for j,r in b.items():
  assert all(r[k]==v for k,v in a[j].items() if k!='module_cyc'),j
  combined.append(dict(**r,module_cyc=a[j]['module_cyc']))
 assert len(combined)==(4 if mode=='smoke' else 84)
 dest=P('verified_'+mode);dest.mkdir(exist_ok=True)
 (dest/'paired.csv').write_bytes(dump(combined))
 (dest/'module.csv').write_bytes(dump(list(a.values())))
 if mode=='full':
  st=list(stats([dict(r,**({'cpu_cyc':b[j]['cpu_cyc'],'paper_cycles':b[j]['paper_cycles']} if j in b else {})) for j,r in a.items()]))
  assert len(st)==30
  (dest/'summary.csv').write_bytes(dump(st))
  pairs=[]
  for j,r in a.items():
   n,p,w,k=j
   if p==3 and k.startswith('s'):
    q=(n,4,w,k)
    pairs.append(dict(cap=n,ws=w,seed=k,P4_minus_P3_pp=a[q]['pct']-r['pct'],P4_minus_P3_cycles=b[q]['cpu_cyc']-b[j]['cpu_cyc'] if j in b else ''))
  assert len(pairs)==144
  (dest/'policy.csv').write_bytes(dump(pairs))
 print('VERIFIED',mode,len(a),len(b),len(combined))
if __name__=='__main__':
 mode=sys.argv[1] if len(sys.argv)>1 else 'full'
 assert mode in ('smoke','full')
 merge(mode)
