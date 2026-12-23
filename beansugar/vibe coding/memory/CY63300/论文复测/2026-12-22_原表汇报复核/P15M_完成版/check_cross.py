from pathlib import Path
import csv,hashlib,json,re,zipfile
from collections import Counter
W=Path('D:/CY_SIM/P15M')
D=W/'06_m4_cross'
S=W/'04_m3_cand/sim_M3_HAT_G0'
O=Path(__file__).resolve().parent
files=set()
def raw(p):
 files.add(p);return p.read_text(encoding='utf-8-sig',errors='replace')
def data(p):return list(csv.DictReader(raw(p).splitlines()))
def region(p):
 s=raw(p)
 assert s.count('SIM_PASS ')==1 and not re.search('^(SIM_FAIL|ERROR:|FATAL:)',s,re.M)
 return [dict(re.findall(r'(\w+)=(\w+)',l)) for l in s.splitlines() if l.startswith('REGION_END ')]
j=json.loads(raw(D/'m4_cross_summary.json'))
p=Path(j['table10']['log'])
a=region(p);s=raw(p).splitlines()
tr=[(i,dict(re.findall(r'(\w+)=(\w+)',l))) for i,l in enumerate(s) if l.startswith('TRAP_EVENT')]
ix=[i for i,l in enumerate(s) if l.startswith('REGION_END')]
assert [sum(x<k<y for k,_ in tr) for x,y in zip(ix[::2],ix[1::2])]==[8,1,1]
assert [int(t['code']) for _,t in tr]==[9]*9+[12]
assert all(t['waddr']=='30' and t['reg_we']=='1' and t['rd']!='30' and t['mem_we']=='0' and t['wdata']==t['pc'] for _,t in tr)
assert a[4]['mbox2']==a[4]['mbox3']=='536870912' and a[5]['mbox0']=='1' and int(a[5]['mbox1'])==0x13572468
stage=[int(r['mbox0'])/int(r['mbox1']) for r in a[::2]]
assert stage==[15.125,8,9]
ops=[r for r in data(S/'ops_m4_table10.csv') if r['in_region']=='1']
assert [int(r['ex_lat_incl']) for r in ops]==[7]*9+[6]
print('Table X',stage,'10/10',[(o['q_before'],o['commit_slot']) for o in ops])
for e in j['table12']:
 p=Path(e['log']);a=region(p)[0]
 if 'lookup' in e['point']:
  assert (int(a['mbox0'])-int(a['mbox1']))/int(a['mbox2'])==11 and a['d_mc_miss']=='2048'
  continue
 op,=[r for r in data(p.parent/('ops_t12_'+e['point']+'.csv')) if r['in_region']=='1']
 assert int(op['live_before'])==e['live_before'] and int(op['q_before'])==0 and int(a['mbox4'])==0 and int(a['mbox0'])==e['ours_sw'] and int(op['groups'])==e['groups'] and int(op['ex_lat_incl'])==e['ours_ex']
 print('XII',e['point'],op['groups'],op['ex_lat_incl'],a['mbox0'])
for e in j['table14']:
 p=Path(e['log']);r=region(p)[0];cap=e['cap'];b=e['scenario'][0]=='b'
 ev=[v for v in data(p.parent/f"mc_{cap}_{e['scenario']}.csv") if v['in_region']=='1']
 assert len(ev)==512
 age=list(range(cap));ids=[None]*cap
 def rank(t):
  if ids[t] is None:return 500-t
  return age[t]-(4 if b and ids[t]<2 else 1)
 def touch(i):
  prev=age[i]
  for k in range(cap):age[k]=0 if k==i else age[k]+int(age[k]<prev)
 for q in range(16):
  z=max(range(cap),key=rank)
  ids[z]=q;touch(z)
 for i,v in enumerate(ev):
  q=i%16 if not b else (2+(i//2)%14 if i%2 else (i//2)%2)
  hit=q in ids
  z=ids.index(q) if hit else max(range(cap),key=rank)
  expected=[int(hit),q,z,int(not hit),0 if hit else ids[z],*age[:4]]
  got=[int(v[k]) for k in 'is_hit query_oid slot_idx evict_valid evict_oid age0 age1 age2 age3'.split()]
  assert expected==got,(p,i,expected,got)
  ids[z]=q
  if hit or (b and q<2):touch(z)
 assert sum(int(v['is_hit']) for v in ev)==int(r['d_mc_hit'])==e['rtl_hits']
 print('XIV',cap,b,len(ev),e['rtl_hits'],int(r['mbox0'])/512)
for i in [2,4]:
 for g,folder in [('base',W/'03_m2_traj/sim_BASE'),('seh',S)]:
  a=region(folder/f'run_m4_{g}_r{i}.txt')[0]
  print('IV',i,g,[a[k] for k in ['mbox0','mbox1','mbox2']])
  files.add(W/f'05_m4_table4/fw_build/m4_{g}_r{i}.dis')
for name in ['04_m3_cand/m3_candidates.csv','04_m3_cand/m3_hat_g0.patch.diff','04_m3_cand/rtl_m3/hat_core_param.v','05_m4_table4/fw_m4_table4.c','05_m4_table4/m4_table4_unified.csv','07_m5_table7/m5_t7_verify_report.json','p15M_lib.py']:files.add(W/name)
files.update(D.glob('*.c'));files.add(D/'run_m4_cross.py')
m5=json.loads(raw(W/'07_m5_table7/m5_t7_verify_report.json'))
assert hashlib.sha256(Path(m5['pkg_zip']).read_bytes()).hexdigest()==m5['pkg_sha256']
with zipfile.ZipFile(O/'P15M_跨表核对证据.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(files):z.write(p,p.relative_to(W).as_posix())
 z.writestr('SHA256.txt',''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(W).as_posix()+'\n' for p in sorted(files)))
print('files',len(files))

