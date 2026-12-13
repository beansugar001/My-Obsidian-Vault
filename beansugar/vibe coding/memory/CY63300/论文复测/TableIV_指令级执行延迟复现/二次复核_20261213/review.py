from pathlib import Path
import csv, json, hashlib, os, subprocess, statistics, collections, sys
root=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableIV_指令级执行延迟复现')
out=Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=False)
os.chdir(out)
def folder(i):return next(root.glob('%02d_*'%i))
def put(k,v):Path(k).write_text(json.dumps(v,indent=1,ensure_ascii=False),encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def result(p):
 data=[s for s in p.read_text('utf8','replace').splitlines() if s.startswith('T4_RESULT,')]
 assert len(data)==1,p
 return dict(x.split('=') for x in data[0].split(',')[1:])
m=json.loads((root/'SHA256校验清单.json').read_text('utf-8-sig'))['files']
bad=[k for k,v in m.items() if not (root/k).exists() or sha(root/k)!=v['sha256']]
put('hash.json',dict(total=len(m),bad=bad));print(len(m),bad[:4])
logs={p.name:p for d in range(1,17) for p in folder(d).rglob('*.log')}
index={};rep=collections.defaultdict(list);outcomes=[];mismatch=[]
for f in [*folder(10).glob('*.csv'),*folder(11).glob('*.csv')]:
 rows=list(csv.DictReader(f.open(encoding='utf-8-sig')))
 for r in rows:
  p=logs[r['log_file']];t=result(p)
  if not all(r[k]==v for k,v in t.items()):mismatch.append([p.name,[k for k,v in t.items() if r[k]!=v]])
  n=int(t['n_ops']);e=int(t['t_emp_e'])-int(t['t_emp_s']);q=int(t['t_meas_e'])-int(t['t_meas_s'])
  assert e==int(t['emp_cyc']) and q==int(t['meas_cyc']) and q-e==int(t['net_cyc']) and n>0
  assert abs((q-e)/n-float(t['t5_cyc_per_op']))<.000051 and abs(int(t['sec_stalls'])/n-float(t['t6_sec_per_op']))<.000051
  if 'group' in r:rep[r['group']].append((n,(q-e)/n))
  index[p.stem]=t
  outcomes.append([p.name,n,t['pass'],t['xz'],(q-e)/n,int(t['sec_stalls'])/n])
 print(f.name,len(rows),sum(r['pass']=='1' for r in rows))
print('different',mismatch[:4],'failures',[r for r in outcomes if r[2]!='1' or r[3]!='0'])
put('mismatch.json',mismatch)
put('repeat.json',{g:[len(s),sorted(set(n for n,t in s)),statistics.mean(t for n,t in s)] for g,s in rep.items()})
with open('recount.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['file','n','pass','xz','t5','t6']);w.writerows(outcomes)
binpath=Path(r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin')
obj=Path(r'D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin\riscv-none-embed-objcopy.exe')
os.environ['PATH']=str(binpath)+os.pathsep+str(obj.parent)+os.pathsep+os.environ['PATH']
rtl=folder(6)/'rtl'
def run(args,file):
 with open('commands.txt','a',encoding='utf8') as f: print(subprocess.list2cmdline(list(map(str,args))),file=f)
 with open(file,'wb') as f: subprocess.run(args,stdout=f,stderr=f,check=True,timeout=120)
names=['exp01_halloc_freepool_k8_BASE','exp01_halloc_freepool_k8_SEHTAG_WRAP','sv_sv08_objsize_16B_SEHTAG_WRAP','exp02_halloc_qreuse_first_SEHTAG_WRAP','sv_sv_base_nearfull_clean_BASE','exp03_nearfull_front_99pct_253_SEHTAG_WRAP','exp04_hfree_normal_k8_SEHTAG_WRAP','exp05_hfree_df_n100_SEHTAG_WRAP','exp06_ldmeta_hit_n100_SEHTAG_WRAP','exp07_ldmeta_miss_n90_SEHTAG_WRAP','exp08_sehtag_lw_hit_n100_SEHTAG_WRAP','exp08_sehtag_sw_hit_n100_SEHTAG_WRAP','exp09_sehtag_lw_miss_n90_SEHTAG_WRAP','exp09_sehtag_sw_miss_n90_SEHTAG_WRAP','exp10_bounds_sw_trap_n100_SEHTAG_TRAP','exp10_uaf_lw_trap_n100_SEHTAG_TRAP','sv_table_x_regression_postfix']
summary={}
for name in names:
 t=index[name];cfg=t['cfg'];exe=cfg+'.vvp'
 if not Path(exe).exists():
  flags={'BASE':['-DBASE_MODE'],'SEHTAG_WRAP':[],'SEHTAG_TRAP':['-DTRAP_HANDLER']}[cfg]
  run(['iverilog','-g2012',*flags,'-I',rtl,'-s','tb_table_iv_cpu','-o',exe,*sorted(rtl.glob('*.v')),folder(6)/'tb_table_iv_cpu.v'],cfg+'.compile')
 elf=logs[name+'.log'].with_suffix('.elf')
 run([obj,'-O','binary',elf,name+'.bin'],name+'.objlog')
 b=Path(name+'.bin').read_bytes();assert 0<len(b)<=16384
 Path(name+'.hex').write_text(''.join('%08x\n'%int.from_bytes(b[j:j+4],'little') for j in range(0,len(b),4)))
 run(['vvp',exe,'+ROM='+name+'.hex','+BENCH='+t['bench'],'+CFG='+cfg],name+'.log')
 z=result(Path(name+'.log'))
 summary[name]=dict(t5=z['t5_cyc_per_op'],t6=z['t6_sec_per_op'],differences={k:[v,z[k]] for k,v in t.items() if v!=z[k]})
 print(name,summary[name],flush=True)
 put('replay.json',summary)
