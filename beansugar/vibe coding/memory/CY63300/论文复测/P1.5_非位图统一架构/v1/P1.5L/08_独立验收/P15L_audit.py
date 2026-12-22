from pathlib import Path
import csv, re, json, zipfile, hashlib, zlib, struct
from statistics import mean
from docx import Document
O=Path(__file__).resolve().parent
A=Path('D:/obsidianvaults/笔记/beansugar/vibe coding/memory/CY63300/论文复测/P1.5_非位图统一架构/v1/P1.5L')
W=Path('D:/CY_SIM/P15L')
K=Path('D:/CY_SIM/P15k')
R=A/'03_结果'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return p.read_text(encoding='utf-8-sig',errors='replace')
def rows(p):return list(csv.DictReader(read(p).splitlines()))
def records(p,label='REGION_END'):
 return [dict(re.findall(r'(\w+)=(\w+)',s)) for s in read(p).splitlines() if s.startswith(label+' ')]
def net(d):return (int(d['mbox0'])-int(d['mbox1']))/int(d['mbox2'])
def manifest(s,readfile):
 lines=[l.split(None,1) for l in s.splitlines() if l.strip()]
 return [len(lines),[n for h,n in lines if sha(readfile(n.replace(chr(92),'/')))!=h.lower()]]
out={}; data=[];logs=[]
def score(group,cell,paper,v,n,file,detail=''):
 err=(v/paper-1)*100 if paper else None
 data.append([group,cell,paper,v,err,abs(err)<=5+1e-9 if paper else '',n,detail,str(file)])
def check(p):
 s=read(p)
 logs.append([str(p),sha(p.read_bytes()),len(records(p,'SIM_PASS')),len(re.findall('^(?:ERROR:|FATAL:|Fatal:|SIM_FAIL|SIM_TIMEOUT)',s,re.M)),len(records(p)),len(records(p,'TRAP_EVENT'))])
for p in sorted(W.glob('0[3-8]_*/**/run*.txt')):check(p)
out['newlogs']=len(logs)
out['vault_hash_count_and_diff']=manifest(read(A/'07_独立复核/SHA256.txt'),lambda n:(A/n).read_bytes())
z=zipfile.ZipFile(next((A/'06_复现包').glob('*.zip')))
iso=W/'temp/iso_test'
root='P15L_REPRO_PKG/'
engine=z.read(root+'engine/run_engine.py').decode('utf-8-sig')
smoke=iso/root/'RETURN/run_smoke.txt'
out['zip']={'bad':z.testzip(),'n':len(z.namelist()),'sha':manifest(z.read(root+'SHA256.txt').decode('utf-8-sig'),lambda n:z.read(root+n)),'diff_iso':[f for f in z.namelist() if not f.endswith('/') and (iso/f).read_bytes()!=z.read(f)],'mode_lines':[l.strip() for l in engine.splitlines() if 'mode' in l or 'LONG_OPS' in l or '.c"' in l],'smoke':records(smoke,'SIM_PASS')}
out['X']={}
for p in sorted(W.glob('03_*/sim*/run_t10.txt')):
 t=records(p,'TRAP_EVENT'); regs=records(p); ops=[r for r in rows(p.with_name('ops_t10.csv')) if r['in_region']=='1']
 exp=[0x20000000+64*i for i in range(9)]+[0x20000000]
 assert [int(x['addr'],16) for x in t]==exp and [int(x['code']) for x in t]==[9]*9+[12]
 assert all(x['mem_we']=='0' and int(x['ret'])>int(x['entry'])>int(x['detect']) for x in t)
 assert (t[-1]['snap_gen'],t[-1]['hat_gen'])==('1','2')
 assert [int(x['q_before']) for x in ops[:10]]==list(range(9))+[8] and ops[9]['gen']=='2' and ops[9]['addr']=='20000000'
 ex=[int(r['ex_lat']) for r in ops[:10]]
 sw=[int(regs[2]['mbox2'])/8,int(regs[2]['mbox3']),int(regs[4]['mbox2'])]
 out['X'][p.parent.name]={'ex':ex,'sw':sw,'pairs':regs[4]['d_alloc'],'traps':t}
 for i,(paper,v,n) in enumerate(zip([9.6,11.2,8.4],[mean(ex[:8]),*ex[8:]],[8,1,1])):
  score('X_'+p.parent.name,'stage'+str(i+1),paper,v,n,p,'EX only. raw CSR = '+str(sw[i]))
out['IV_sources']=[records(p)[-1] for p in sorted(W.glob('04_*/sim_L0/run_orig*.txt'))]
out['IV_scenarios']={}
for p in sorted(W.glob('04_*/sim_L0/ops_m*.csv')):
 rr=[r for r in rows(p) if r['in_region']=='1' and r['is_alloc']=='1']
 out['IV_scenarios'][p.stem]=dict(n=len(rr),**{k:mean(int(r[k]) for r in rr) for k in ['first_edge','ex_lat','sec_stall_c','groups']},live=sorted(set(r['live_before'] for r in rr)),Q=sorted(set(r['q_before'] for r in rr)))
 assert all(int(r['ex_lat'])==int(r['finish_cyc'])-int(r['start_cyc'])+1 and int(r['first_edge'])==int(r['first_hit'])-int(r['start_cyc']) for r in rr)
sums=rows(R/'l13_results.csv')
for i,sp in enumerate([11.2,9.3,18.5,9.8,7.5,2,5.2,2.1,5.1,9.6],1):
 for mode in ['s','b']:
  bp={1:7,2:6.5,3:7.1,4:5.4,8:2,9:2}.get(i)
  if mode=='b' and not bp: continue
  p=K/f'03_k03_table4/work_{mode}_r{i}/run_{mode}_r{i}.txt';check(p)
  rr=records(p);v=mean(map(net,rr));n=sum(int(d['mbox2']) for d in rr)
  if mode=='s':
   assert abs(v-float(sums[i-1]['measured']))<.0001
   sv=v
   score('IV_SEHTAG',i,sp,v,n,p)
   field='d_alloc_sec' if i<=3 else 'd_free_sec' if i==4 else 'd_sec_stall'
   score('IV_stall_monitor',i,[3,2,10.2,3.2,2.5,.1,3.2,.1,3,3.7][i-1],sum(int(d[field]) for d in rr)/n,n,p,field)
  else:
   score('IV_BASE',i,bp,v,n,p)
   score('IV_Extra',i,round(sp-bp,2),sv-v,n,p,'SEHTAG minus BASE')
out['XII_clipped']=[]
for cap,ref in zip([64,128,256,512],[[3.8,10,10.8,12.4,15.6],[4,10.1,11,13,17.8],[4.2,10.3,11.4,14,20.6],[4.5,10.7,12.2,15.8,24.9]]):
 for occ,paper in zip([0,50,75,90,99],ref):
  suffix='occ'+str(occ) if occ else 'lookup'
  p=K/f'05_k05_table12/sim_cap{cap}/run_c{cap}_{suffix}.txt';check(p)
  rr=records(p)
  score('XII_A',f'{cap}_{suffix}',paper,net(rr[0]),rr[0]['mbox2'],p)
  if not occ: continue
  score('XII_C',f'{cap}_{suffix}',paper,net(rr[1]),rr[1]['mbox2'],p,'before halloc live='+str(int(rr[1]['mbox3'])-1))
  p=W/f'05_l05_table12/sim_cap{cap}/run_gB_c{cap}_o{occ}.txt'
  rr=records(p);d=records(p,'SIM_PASS')[0];live=int(d['mbox3'])
  assert len(rr)==int(d['mbox2'])==16 and all(r['d_alloc']=='1' and r['d_fault']=='0' for r in rr)
  if live!=cap*occ//100:out['XII_clipped'].append([cap,occ,live,live*100/cap])
  line=next(r for r in rows(R/'l05_groupB_results.csv') if int(r['cap'])==cap and int(r['occ_pct'])==occ)
  assert net(d)==float(line['sw_net_avg']) and mean(int(r['d_alloc_ex']) for r in rr)==float(line['ex_avg'])
  score('XII_B_nominal',f'{cap}_{suffix}',paper,net(d),16,p,f'live={live} ({live*100/cap:.4f}%) Q=8 by design')
out['XIV']=[]
for mc,refs in zip([4,8,16],[(5.1,3.15),(5.1,2.58),(2.1,2.1)]):
 for i,s in enumerate('ab'):
  p=K/f'06_k06_table14/sim_mc{mc}_s{i}/run.txt';check(p)
  d=records(p)[-1]
  model=next(r for r in rows(R/'l06_aligned_model.csv') if r['keep_age']=='True' and r['ws']=='16' and int(r['mc'])==mc and r['scenario']==s)
  assert model['hits']==d['d_mc_hit']
  out['XIV'].append([mc,s,d['d_mc_hit'],d['d_mc_miss'],net(d)])
  score('XIV_net',str(mc)+s,refs[i],net(d),d['mbox2'],p)
crc=zlib.crc32(b''.join(struct.pack('<I',((i*2654435761)^0xa5a55a5a)&0xffffffff) for i in range(1024))*8)
out['crc']=hex(crc)
for f,refs in [('crc32',[8,8]),('adpcm',[45,45,42])]:
 p=W/f'08_l08_table8/sim_base_cpu/run_{f}.txt'
 rr=records(p)
 if f=='crc32':assert all(int(r['mbox2'])==crc for r in rr) and int(rr[0]['mbox3'])==zlib.crc32(b'123456789')
 for j,r in enumerate(rr):score('VIII_candidate' if j else 'VIII_control',f+str(j),refs[j],int(r['mbox0'])/int(r['mbox1']),r['mbox1'],p)
 out[f+'_change']=100*(int(rr[1]['mbox0'])/int(rr[0]['mbox0'])-1)
out['sizes']={p.name:p.stat().st_size for p in (W/'08_l08_table8').rglob('l08_*') if p.suffix in ('.bin','.elf')}
out['reuse_X']={}
for code,name in [('04','L0'),('06','L1')]:
 x=W/f'03_l03_table10/sim_{name}_B1_J{code}'
 y=K/f'04_k04_table10/sim_B1_J{code}_BRIDGE_FIX'
 def rtl(d):return {f.name:sha(f.read_bytes()) for f in (d/'rtl').glob('*.v')}
 p=y/'run_t10.txt';check(p)
 d=records(p)[-1]
 out['reuse_X'][name]=[len(rtl(x)),rtl(x)==rtl(y),read(x/'x.f').split()==read(y/'x.f').split(),sha((x.parent/'fw_l03_table10.c').read_bytes())==sha((y.parent/'fw_k04_table10.c').read_bytes()),int(d['mbox0'])/int(d['mbox1']),d['d_alloc'],d['d_free']]
out['bad_logs']=[l for l in logs if l[2]!=1 or l[3]]
out['counts']={g:[sum(x[5] for x in data if x[0]==g),sum(x[0]==g for x in data)] for g in sorted(set(x[0] for x in data))}
doc=Document(next((A/'05_报告').glob('*.docx')))
out['doc_notes']={i:p.text for i,p in enumerate(doc.paragraphs) if i in (4,5,60,95,97,176,183)}
out['doc_red']={}
for i,t in enumerate(doc.tables):
 missed=[];red_ok=[]
 for ri,row in enumerate(t.rows):
  for ci,c in enumerate(row.cells):
   for par in c.paragraphs:
    for run in par.runs:
     for m in re.findall(r'([+-]?\d+(?:\.\d+)?)%',run.text.replace('−','-')):
      red=str(run.font.color.rgb)=='C00000'
      if abs(float(m))>5 and not red and ('+' in m or '-' in m):missed.append([ri,ci,m])
      if abs(float(m))<=5 and red:red_ok.append([ri,ci,m])
 if missed or red_ok:out['doc_red'][i]=[missed,red_ok]
for name,header,body in [('P15L_recalc',['group','item','paper','value','diff_pct','within_5_numeric_only','n','note','source'],data),('P15L_logs',['path','sha256','pass','errors','regions','traps'],logs)]:
 with open(O/(name+'.csv'),'w',encoding='utf-8-sig',newline='') as fp:
  cw=csv.writer(fp);cw.writerow(header);cw.writerows(body)
(O/'P15L_check.json').write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding='utf-8')
for k,v in out.items():
 if k not in ['X','IV_sources','doc_notes']:print(k,str(v)[:500])
print({k:(v['ex'],v['sw'],v['pairs']) for k,v in out['X'].items()})

