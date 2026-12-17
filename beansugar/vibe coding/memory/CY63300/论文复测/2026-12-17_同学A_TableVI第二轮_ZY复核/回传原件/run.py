from pathlib import Path as P
import os,sys,hashlib,json,subprocess,zipfile,traceback,time,shutil,csv,re
os.chdir(P(__file__).resolve().parent)
if not __debug__:raise SystemExit("Do not use -O")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pack():
 files=[p for p in P('out').rglob('*') if p.is_file() and p.suffix in ('.txt','.json','.csv','.log','.rpt','.tcl','.xdc','.tsv','.saif','.md','.py','.v') and not any(x in p.parts for x in ['xsim.dir','.Xil']) and p.name!='routed.v']
 files+=list(P('fpga/rtl/ablation').glob('*.v'))+list(P('fpga/rtl/candidate').glob('*.v'))+[P(n) for n in ('flow.py','run.py','SHA256.txt','NOTES.md')]
 name=time.strftime('RETURN_A_VI_%Y%m%d_%H%M%S.zip')
 with zipfile.ZipFile(name,'x',zipfile.ZIP_DEFLATED) as z:
  for p in files:z.write(p)
  z.writestr('RETURN_SHA256.txt',''.join(sha(p)+'  '+p.as_posix()+'\n' for p in files))
 print(name)
mode=sys.argv[1] if len(sys.argv)>1 else 'check'
if mode=='pack':pack();sys.exit()
for line in P('SHA256.txt').read_text().splitlines():
 h,p=line.split('  ',1);assert sha(P(p))==h,p
import flow as f
jobs=['base','candidate','base_keep','candidate_keep']
for j in jobs[:2]:
 a=list(f.matrix[j]);a[5]='-flatten_hierarchy none';f.matrix[j+'_keep']=tuple(a)
if P('fpga/rtl/ablation').exists():
 a=list(f.matrix['candidate']);a[0]='ablation';f.matrix['ablation']=tuple(a)
 jobs.append('ablation')
def wl(k,x):return x+('_base' if k.startswith('base') else '_sehtag') if x in ['hat','mc'] else x
f.wl=wl
for k in jobs:
 f.stamp(k)
 v,r,defs=f.cfg(k)
 assert all((r/n).is_file() for n in f.files[v+'_cpu'])
 assert (r/'rib.v').exists() and (f.F/'tb'/(v+'.v')).exists()
 for x in f.gold: assert (f.F/'fw'/(wl(k,x)+'.hex')).exists()
print('Verified inputs',flush=True)
if mode=='check':sys.exit()
assert mode in ['all','build','saif']
f.out.mkdir(exist_ok=True)
errors=[]
def task(label,fn):
 try:fn()
 except Exception:
  errors.append(label);traceback.print_exc()
  with open('out/errors.txt','a') as o:o.write(label+'\n'+traceback.format_exc())
def power(k,x):
 d=f.out/k
 assert json.loads(f.text(d/'result.json'))['input']==f.stamp(k)
 sub=d/('saif_'+x)
 if (sub/'coverage.txt').exists() and (sub/'power100_scaled.rpt').exists():return
 f.power(k,d,x)
try:
 for n in ['vivado','iverilog','vvp']+([] if mode=='build' else ['xvlog','xelab','xsim']):assert shutil.which(n),n
 f.run(f.out,'version.log',['vivado','-version'])
 if mode!='saif':
  for k in jobs:task(k,lambda:f.implement(k))
 if mode!='build':
  for x in ['crc32','aes128','hat','mc']:
   for k in [j for j in jobs if not j.endswith('_keep')]:task(k+'_'+x,lambda:power(k,x))
 with open('out/status.csv','w',newline='') as o:
  w=csv.writer(o);w.writerow(['job','workload','coverage','W50','W100_scaled'])
  for k in jobs:
   for x in f.gold:
    sub=f.out/k/('saif_'+x)
    if not sub.exists():continue
    def watts(n):
     p=sub/n
     if p.exists():
      m=re.search(r'Total On-Chip Power \(W\)\s*\|\s*([\d.]+)',f.text(p))
      if m:return m[1]
     return 'NA'
    w.writerow([k,x,f.text(sub/'coverage.txt').splitlines()[0] if (sub/'coverage.txt').exists() else 'NA',watts('power50.rpt'),watts('power100_scaled.rpt')])
finally:pack()
if errors:sys.exit('Incomplete: '+str(errors))

