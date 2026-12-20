import zipfile,hashlib,pathlib,collections,csv,io,re,statistics,json,math,gzip
from pathlib import Path as P
p=P(r'D:/xwechat_files/wxid_q9ug39l0kz9n22_1d46/msg/file/2026-12/RETURN_A_OFFLINE_20261218_113432.zip');z=zipfile.ZipFile(p);N=z.namelist();read=lambda x:z.read(x).decode('utf-8-sig','replace').replace('\r','')

out=P('A12audit')
def rows(s):return list(csv.DictReader(io.StringIO(read(s))))
def save(n,a):
 with (out/n).open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(a)
m=[['path','loop_cells','unrouted_final','DRC','warning']]
for n in N:
 if not n.endswith('/drc.rpt') or '/out/' not in n:continue
 s=read(n);u=read(n[:-7]+'console.log');find=re.findall(r'(\d+) LUT cells form a combinatorial loop',s)
 rr=re.findall(r'Number of Unrouted Nets\s*=\s*(\d+)',u)
 m.append([n,','.join(find),rr[-1] if rr else 'unknown','LUTLP-1#' in s,' / '.join(line.strip() for line in s.splitlines() if re.search(r'\|\s*(Critical Warning|Error)\s*\|',line))])
save('drc.csv',m);print('drc',len(m)-1,collections.Counter((x[2],x[3]) for x in m[1:]))
missing=[]
for line in read('INPUTS.sha256').splitlines():
 if not line.strip():continue
 h,n=line.split(None,1)
 if n not in N:missing.append([n,'omitted'])
 elif hashlib.sha256(z.read(n)).hexdigest()!=h:missing.append([n,'template ok' if hashlib.sha256(z.read('results/验收模板原件.md')).hexdigest()==h else 'different'])
save('inputs.csv',missing);print(missing[-1])
for f in ['65.7','100','104']:
 a=[v for v in rows('05_Sweep/sweep.csv') if v['job'].endswith('f'+f)];print(f,max(a,key=lambda x:float(x['WNS'])))
for g in ['G01','G15']:
 print(g,[re.sub(' +',' ',x) for x in read('01_V3/out/'+g+'/impl/util_impl_hier.rpt').splitlines() if '(tinyriscv)' in x or 'u_hat ' in x])
for n in ['05_Sweep/out/G01_h256_m8_f100/','01_V3/out/G01/impl/']:
 print(n,hashlib.sha256(z.read(n+'util_impl.rpt')).hexdigest())
print('reg logs',collections.Counter(x.split('/')[0] for x in N if re.match(r'(01_V3/out/G\d+/reg|0[23]_[^/]+/out/\w+)/(aes128|crc32|hat_\w+|mc_\w+)\.log$',x)))
a=rows('results/IRQ_summary.csv')
print('irq',sum(int(x['req']) for x in a),sum(int(x['entered']) for x in a if x['N']=='1000'))
print('IX traces',[sum(int(v['trace_lines']) for v in rows('results/studies/'+n+'/measurements.csv')) for n in ['IX_benchmarks','IX_scaled']])
print('lookup',sum(json.loads(read(n))['n_ops'] for n in N if n.startswith('results/studies/XII_lookup/') and n.endswith('.json')))
for x in ['G01','G15','both']:
 a=(P('A12local')/x/'replay.log').read_text(errors='ignore')
 for w in ['hat_sehtag','mc_sehtag','crc32','aes128']:
  s=read('01_V3/out/G01/reg/'+w+'.log')
  raw=next(v for v in s.splitlines() if 'REG_SUMMARY' in v).split(' wl=')[-1]
  assert raw in a
print('replay all equal')
print('definitions',[(j,len([x for x in N if x.startswith('04_IRQ/rtl/') and x.endswith('tinyriscv.v') and j in x])) for j in ['v3','v7']])
print([x for x in N if x.startswith('04_IRQ/rtl/') and x.endswith('tinyriscv.v')])
print('V3-V7')
for n in N:
 if n.startswith('04_IRQ/rtl/') and n.endswith('tinyriscv.v'):
  print(n, [s.strip()[:95] for s in read(n).splitlines() if 'qtag' in s][:3])

