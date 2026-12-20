import zipfile,hashlib,pathlib,collections,csv,io,re,statistics,json,math,gzip
from pathlib import Path as P
p=P(r'D:/xwechat_files/wxid_q9ug39l0kz9n22_1d46/msg/file/2026-12/RETURN_A_OFFLINE_20261218_113432.zip');z=zipfile.ZipFile(p);N=z.namelist();read=lambda x:z.read(x).decode('utf-8-sig','replace').replace('\r','')

import sys
out=P('A12audit');out.mkdir(exist_ok=True)
sha=lambda n:hashlib.sha256(z.read(n)).hexdigest()
def rows(n):return list(csv.DictReader(io.StringIO(read(n))))
def fields(s):return dict(re.findall(r'(\w+)=([^,\s]+)',s))
def val(s,k):return float(re.search(r'\|\s*'+k+r'\s*\|\s*([\d.]+)',s)[1])
def stats(a):return sum(a)/len(a)
def ck(b,msg):
 if not b:raise ValueError(msg)
def check(tag,fn,seq):
 rec=[]
 for x in seq:
  try:rec.append([str(x)[:90],'OK',str(fn(x))])
  except Exception as e:rec.append([str(x)[:90],'REVIEW',repr(e)])
 with (out/(tag+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows([['source','check','detail']]+rec)
 bad=[x for x in rec if x[1]!='OK'];print(tag,len(seq),len(bad),bad[:1])
assert not z.testzip() and len(N)==len(set(N))
for f in ['results/RETURN_SHA256.txt','INPUTS.sha256']:
 lines=[s.split(None,1) for s in read(f).splitlines() if s.strip()]
 bad=[n for h,n in lines if n not in N or sha(n)!=h]
 print(f,len(lines),len(bad),bad[:3])
def hw(x):
 a,d,u,t=x
 s=read(d+u);ts=read(d+t)
 v=[val(s,k) for k in ['Slice LUTs[*]?','Register as Flip Flop','Register as Latch','LUT as Memory','Block RAM Tile']]
 w=re.search(r'^\s*(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+\d+\s+\d+\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+\d+\s+\d+\s+',ts,re.M)
 assert w
 for k,j in [('LUT',0),('FF',1),('BRAM',4)]:
  if k in a:ck(v[j]==float(a[k]),k+str(v))
 for k,j in [('WNS',1),('TNS',2),('WHS',3),('THS',4)]:
  if k in a:ck(abs(float(w[j])-float(a[k]))<0.0011,k)
 if 'route_LUT' in a:
  syn=read(d+'util_synth.rpt')
  for k,j,b in [('LUT',0,'Slice LUTs[*]?'),('FF',1,'Register as Flip Flop')]:
   ck(v[j]==float(a['route_'+k]) and val(syn,b)==float(a['synth_'+k]),k)
 return (d,v,w.groups())
A=rows('01_V3/out/comparison.csv')
check('V16',hw,[(x,'01_V3/out/'+x['group']+'/impl/','util_impl.rpt','timing_summary.rpt') for x in A])
B=rows('02_SOC_Bench/out/V.csv')
C=[json.loads(read('03_Power/out/'+j+'/result.json')) for j in ['base','candidate','base_keep','candidate_keep']]
for tag,l,root in [('V6',B,'02_SOC_Bench/out/'),('VI4',C,'03_Power/out/')]:
 check(tag,hw,[(x,root+x['job']+'/','util.rpt','timing.rpt') for x in l])
S=rows('05_Sweep/sweep.csv')
check('sweep',hw,[(x,'05_Sweep/out/'+x['job']+'/','util_impl.rpt','timing_summary.rpt') for x in S])
print('sweep',collections.Counter(s['job'].split('_f')[-1] for s in S),collections.Counter(s['job'].split('_')[0] for s in S))
def reg(n):
 s=fields(read(n));ck(s.get('pass')=='1' and s.get('xz')=='0' and s.get('faults')=='0',str(s)[-180:]);return [s.get(k) for k in ('res','csr_cyc','total_cyc')]
check('reg',reg,[n for n in N if re.match(r'(01_V3/out/G\d+/reg|0[23]_[^/]+/out/\w+)/(aes128|crc32|hat_\w+|mc_\w+)\.log$',n)])
def power(x):
 d='03_Power/out/'+x['job']+'/saif_'+x['workload']+'/'
 c=read(d+'coverage.txt');ck(x['coverage'] in c and 'pass=1' in c and z.getinfo(d+'activity.saif').file_size>0,'activity')
 for k,f in [('W50','power50'),('W100_scaled','power100_scaled')]:
  ck(val(read(d+f+'.rpt'),r'Total On-Chip Power \(W\)')==float(x[k]),k)
 return [sha(d+'rom.hex'),c]
check('power',power,rows('03_Power/out/status.csv'))
def irq(x):
 k=int(x['N']);d='04_IRQ/04_table_vii/formal_p100k_n'+str(k)+'/'+x['scene'];l=rows(d+'.csv');s=fields(read(d+'.log'))
 ck(len(l)==k and all(x[m]==s[m] for m in 'req resp complete lost dup timeout deadline_miss xz fw_pass entered recovered'.split()),'count')
 for key,y in [('T4','t4'),('T5','t5_body')]:
  a=[int(v[y])-int(v['t0']) for v in l];ck(a==[int(v['lat_'+key.lower()]) for v in l],'lat')
  for m,b in [('mean',stats(a)),('max',max(a)),('p99',sorted(a)[math.ceil(.99*k)-1])]:ck(abs(float(x[key+'_'+m])-b)<.0001,key+m)
 return (s['cfg'],s['faults'],s['fault_handled'],x['T5_mean'],x['T5_p99'],x['T5_max'])
check('IRQ',irq,rows('results/IRQ_summary.csv'))
def bench(n):
 d='02_SOC_Bench/out/';v=json.loads(read(d+'rtl'+n+'/result.json'));x=next(x for x in rows(d+'VIII.csv') if x['wl']==v['wl']);s=fields(read(d+'rtl'+n+'/rtl.log'));pc=fields(read(d+'host'+n+'/pc.log'))
 ck(pc['ok']=='1' and pc['checksum']==s['res']==x['res'] and s['pass']=='1' and s['xz']=='0' and s['csr_cyc']==x['csr_cyc'] and abs(int(s['csr_cyc'])/int(x['units'])-float(x['cycles_per_unit']))<.00001,'pc-rtl')
 return x
check('VIII',bench,['09','10','17','18'])
def ix(x):
 d=k+x['image']+'/'
 ck(sha(d+'final.elf')==x['elf_sha256'] and 'pass=1' in read(d+'run.log'),'ELF')
 sz=int(re.search(r'\.text\s+PROGBITS\s+\w+\s+\w+\s+(\w+)',read(d+'elf_sections.log'))[1],16)
 cnt=len(gzip.decompress(z.read(d+'pc.trace.gz')).splitlines())
 ck((sz,cnt)==(int(x['text_bytes']),int(x['trace_lines'])),str((sz,cnt)))
 return sz,cnt
for name in ['IX_benchmarks','IX_scaled']:
 k='results/studies/'+name+'/';check(name,ix,rows(k+'measurements.csv'))
def win(x):
 s=fields(read(k+x['bench']+'.log'))
 ck(all(x[a]==s[a] for a in ['n_ops','net_cyc','sec_stalls','mc_hits','mc_misses','pass','xz']) and x['pass']=='1' and x['xz']=='0','log')
 v=int(x['t_meas_e'])-int(x['t_meas_s'])-int(x['t_emp_e'])+int(x['t_emp_s'])
 ck(v==int(x['net_cyc']) and abs(v/int(x['n_ops'])-float(x['t5_cyc_per_op']))<.00006,'window');return x['bench'],v,x['n_ops'],x['t5_cyc_per_op']
for name in ['IV_short_retry','XIV_WS16_MC8_P4']:
 k='results/studies/'+name+'/';check(name,win,rows(k+'measurements.csv'))
def xii(n):
 a=json.loads(read(n));d=n[:-5];s=fields(read(d+'.log'))
 if 'alloc/' in n:
  l=rows(d+'.csv');ck(len(l)==a['total']==a['ok']==int(s['ok']) and int(s['err'])==int(s['xz'])==int(s['meta_corrupt'])==0,'count')
  for col in ('ex_lat','commit_lat'):
   vals=[int(x[col]) for x in l];ck(abs(stats(vals)-a[col]['mean'])<1e-5 and max(vals)==a[col]['max'],'mean')
  ck(all(x['alloc_ok']=='1' and x['hat_err']=='0' for x in l),'op');return len(l),a['ex_lat']['mean'],a['commit_lat']['mean']
 ck(a['pass']==1 and a['xz']==0 and a['faults']==0 and a['net_cyc']==a['meas_cyc']-a['emp_cyc']==int(s['net_cyc']) and abs(a['net_cyc']/a['n_ops']-a['t5'])<1e-6,'lookup')
 if d+'_ops.csv' in N:
  l=rows(d+'_ops.csv');ck(stats([int(x['op_lat']) for x in l])==a['per_op_mean'],'perop')
 return a['n_ops'],a['t5'],a['per_op_mean']
for name in ['XII_alloc','XII_lookup']:check(name,xii,[n for n in N if n.startswith('results/studies/'+name+'/') and n.endswith('.json')])

