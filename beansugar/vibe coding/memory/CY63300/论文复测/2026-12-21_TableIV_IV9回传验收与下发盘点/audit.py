from pathlib import Path as P
import zipfile as Z,os,hashlib,collections,re
w=P(__file__).resolve().parent;z=w/'05_TableIV_IV9_回传.zip';a=Z.ZipFile(z)
sha=lambda b:hashlib.sha256(b).hexdigest()
rd=lambda f:a.read(f).decode('utf-8-sig','replace')
import csv
assert a.testzip() is None
b=Z.ZipFile(w/'IV9_c6090dfad6.zip')
assert all(a.read(f)==b.read(f) for f in b.namelist())
logs={};groups=collections.defaultdict(list);csr=0
for t in ['rounds','continuous','anchors']:
 for r in csv.DictReader(rd(t+'.csv').replace('\r','').splitlines()):
  f=r['log'];s=rd(f);lines=[x for x in s.splitlines() if x.startswith('T4F20_RESULT,')]
  assert len(lines)==1
  d=dict(i.split('=',1) for i in lines[0].split(',')[1:])
  v=lambda k:int(d[k])
  n=v('n_ops');net=v('net_cyc')/n
  assert v('pass')==1 and all(v(k)==0 for k in ['xz','xz_bus','xz_ctrl','faults']),f
  assert v('t_meas_e')-v('t_meas_s')==v('meas_cyc')==v('net_cyc')+v('emp_cyc') and v('t_emp_e')-v('t_emp_s')==v('emp_cyc'),f
  assert int(r['N'])==n and abs(float(r[{'rounds':'cycles','anchors':'net','continuous':'net_pair'}[t]])-net)<1e-6,f
  if t=='anchors':
   assert f in logs and (r['stalls']=='NA' or abs(float(r['stalls'])-v('sec_stalls')/n)<1e-6),f
   continue
  assert f not in logs
  logs[f]=d
  for x in s.splitlines():
   if x.startswith('CSR '):
    c=list(map(int,x.split()[1:]));assert c[:2]==c[2:4] and c[1]-c[0]==v('sec_stalls'),f
    csr+=1
  groups[d['bench'],r['mode']].append(net)
print(len(b.namelist()),len(logs),csr,len(groups),set((len(x),len(set(x))) for x in groups.values()))
with (w/'逐日志复算.csv').open('w',encoding='utf-8-sig',newline='') as h:
 writer=csv.writer(h);writer.writerow(['log','N','gross','empty','net/op','sec/op'])
 for f,d in logs.items():
  writer.writerow([f,d['n_ops'],d['meas_cyc'],d['emp_cyc'],int(d['net_cyc'])/int(d['n_ops']),int(d['sec_stalls'])/int(d['n_ops'])])
