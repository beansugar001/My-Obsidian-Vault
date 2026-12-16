from pathlib import Path as P
import re,hashlib,csv,sys,collections
root=P(sys.argv[1])
def rd(p):return p.read_text(encoding='utf-8-sig',errors='replace')
def one(pat):return next(root.glob(pat))
def rows(pat):return list(csv.DictReader(rd(one(pat)).splitlines()))
manifest=rd(one('20*/*.txt')).splitlines()
bad=[]
for x in manifest:
 h,f=x.split('  ',1);p=root/f
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:bad.append(f)
print('manifest',len(manifest),'bad',bad[:6])
dirs={d.parent.name:d.parent for d in root.rglob('summary.json')}
master=rows('15*/*.csv')
print('runs',len(master),'folders',len(dirs))
err=[];loops=[];ts=[];checks=collections.Counter()
for r in master:
 k=r['run_id'];d=dirs[k]
 def test(key,val):
  checks[key]+=1
  if not r[key] or abs(float(r[key])-float(val))>0.0001:err.append((k,key,val,r[key]))
 if r['status']!='OK':
  print('fail',k,r['elapsed_s'],re.findall(r'^ERROR:.*',rd(d/'vivado.log'),re.M)[:1] if (d/'vivado.log').exists() else '-')
  continue
 u=rd(d/'util_impl.rpt')
 for key,label in zip(['impl_lut','impl_ff','bram_tile','dsp'],['Slice LUTs','Slice Registers','Block RAM Tile','DSPs']):
  test(key,re.search(r'\|\s*'+label+r'\s*\|\s*([\d.]+)',u)[1])
 for key,fn in [('p_target_w','power_target.rpt'),('p_50m_w','power_50m.rpt')]:
  if (d/fn).exists():test(key,re.search(r'Total On-Chip Power \(W\)\s*\|\s*([\d.]+)',rd(d/fn))[1])
 drc=rd(d/'drc.rpt')
 if 'LUTLP-1#' in drc:loops.append(k)
 if r['wns_ns']:
  t=rd(d/'timing_summary.rpt')
  vals=re.search(r'WNS\(ns\)[^\n]*\n[^\n]*\n\s*([ 0-9.\-]+)',t)[1].split()
  for key,i in [('wns_ns',0),('tns_ns',1),('whs_ns',4)]:test(key,vals[i])
  if min(float(vals[i]) for i in (0,4,8))>=0 and float(vals[1])==float(vals[5])==0:ts.append(k)
print('checks',checks,'errors',len(err),err[:8])
print('timing met',len(ts),ts)
print('loops',len(loops),'in met',set(loops)&set(ts))
regs=rows('04*/*.csv')
for r in regs:
 line=r['summary'];p=one('04*/reg_'+r['label']+'_'+r['wl']+'.log')
 assert line in rd(p) and all(x in line for x in [' pass=1 ',' faults=0 ',' xz=0 '])
print('reg',len(regs))
for r in rows('12*/*.csv'):
 for f in [50,100]:
  prefix='12*/'+r['run_id']+'*'
  a=rd(one(prefix+'_xsim_'+str(f)+'m.log')); b=rd(one(prefix+'_power_saif_'+str(f)+'m.rpt'));c=rd(one(prefix+'_saif_power_'+str(f)+'m.log'))
  assert re.search('SAIF_SIM_DONE pass=1 res=0x00001040 .*faults=0 half_ns='+str(500//f),a)
  assert re.search(r'Total On-Chip Power \(W\)\s*\|\s*([\d.]+)',b)[1]==r[f'vivado_saif_{f}m_tot_w']
  print(r['run_id'],f,re.findall(r'Design nets matched = \d+ of \d+',c),re.findall(r'Confidence Level\s*\|\s*(\w+)',b)[:1])
import json
by={r['run_id']:r for r in master}
num=0
for pat in ['09*/*.csv','13*/*.csv','14*/*.csv']:
 for r in rows(pat):
  m=by[r.get('run_id') or r['vivado_run_id']]
  for k,c in [('vivado_lut','impl_lut'),('vivado_ff','impl_ff'),('vivado_p100_w','p_target_w'),('vivado_fmax_mhz','fmax_est_mhz')]:
   if k in r:assert float(r[k])==float(m[c]);num+=1
print('table cross checks',num)
dis=[]
for k in loops:
 d=dirs[k]
 drc=rd(d/'drc.rpt')
 cnt=len(re.findall(r'^LUTLP-1#\d+ Critical Warning',drc,re.M))
 if cnt and not json.loads(rd(d/'summary.json'))['drc_meth']['drc_crit_warnings']:dis.append(k)
print('zero critical summary with actual loop',len(dis))
print('unique regs',len(set((r['label'],r['wl']) for r in regs)))
print('timed full cores with positive setup/hold/pulse slack at 100MHz',[r['run_id'] for r in master if r['top']=='tinyriscv' and r['target_mhz']=='100.0' and r['run_id'] in ts])
