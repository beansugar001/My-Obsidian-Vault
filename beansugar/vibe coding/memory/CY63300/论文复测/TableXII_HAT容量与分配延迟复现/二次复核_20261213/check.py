from pathlib import Path
import csv,json,hashlib,statistics,collections,os,subprocess,difflib
y=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableXII_HAT容量与分配延迟复现')
o=Path(__file__).resolve().parent
os.chdir(o)
def get(i):return next(y.glob(f'{i:02}_*'))
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,v):Path(name).write_text(json.dumps(v,ensure_ascii=False,indent=1),encoding='utf8')
m=json.loads((y/'SHA256校验清单.json').read_text('utf8'))['files']
bad=[k for k,v in m.items() if not (y/k).exists() or sha(y/k)!=v['sha256']]
print('hash',len(m),len(bad),bad[:4],flush=True);save('hash.json',dict(checked=len(m),bad=bad))
r=read(next(get(7).glob('primary*.csv')))
groups=collections.defaultdict(list);logs={}
for p in get(7).glob('rand_cap*.log'):
 for line in p.read_text('utf8','replace').splitlines():
  if line.startswith('SWEEP_ROW,'):
   vals=line.split(',')[1:];logs[vals[1],vals[2]]=vals
assert len(logs)==len(r)==16000
for row in r:
 assert list(row.values())[:-2]==logs[row['tag'],row['pat_idx']]
 assert row['m_valid']+row['m_err']+row['s_valid']+row['s_exc']=='1010'
 assert int(row['live_before'])+1==int(row['live_after'])<=int(row['cap'])
 assert int(row['sys_cyc'])==int(row['mod_cyc'])+4==int(row['first_free'])+7
 assert int(row['alloc_addr'],16)==0x20000000+256*int(row['first_free'])
 groups[int(row['cap']),row['occ_label']].append(int(row['sys_cyc']))
s=json.loads(next(get(7).glob('primary*.json')).read_text('utf8'))
assert len(s)==len(groups)==16
for item in s:
 z=groups[item['cap'],item['target_occ']]
 assert len(z)==1000 and statistics.mean(z)==item['rand_sys_mean']
print('16000 rows verified',flush=True)
for c in [64,128,256,512]:
 l=(get(9)/f'v3_cap_{c}_func.log').read_text('utf8')
 assert l.count('CHECK_PASS,')==22 and 'pass=22,fail=0,xz=0' in l
save('allocation.json',{str(k):statistics.mean(z) for k,z in groups.items()})
p=get(6);a=(p/'tb_lookup_all.v').read_text('utf8')
b=a.replace('integer lat_v3,','integer ticks=0; always @(posedge clk) ticks<=ticks+1;\n    integer pre,ss3,ss4,ssq;\n    integer lat_v3,')
for key,var in [('if (!v3_pfreed','ssq = (!v3_pfreed && v3_pgen == 1);'),('if (v3_valid && !v3_error)','ss3 = v3_valid && !v3_error;'),('if (v4_valid && !v4_error','ss4 = v4_valid && !v4_error && v4_lbase==qaddr && v4_lgen==1;'),('mc_hit = 0;','pre = ticks;')]:
 b=b.replace(key,var+' '+key,1)
b=b.replace('if (i < 64 || (i % 16) == 0) begin','''$display("CHECK,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",i,qid,ss3,ss4,ssq,mc_lvalid && mc_lbase==qaddr,ticks-pre,lat_mc,lat_v3,lat_v4,mc_hit);
            if (i < 64 || (i % 16) == 0) begin''')
Path('probe.v').write_text(b,encoding='utf8')
Path('probe.diff').write_text(''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True))),encoding='utf8')
core=Path(r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl\core')
os.environ['PATH']=r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin;'+os.environ['PATH']
def run(cmd,name):
 cmd=list(map(str,cmd))
 with open('commands.txt','a',encoding='utf8') as f:print(subprocess.list2cmdline(cmd),file=f)
 with open(name+'.log','wb') as out,open(name+'.err','wb') as err:
  subprocess.run(cmd,stdout=out,stderr=err,timeout=120,check=True)
rows=[]
for row in read(p/'lookup_summary.csv'):
 cap=row['cap'];sc=row['scatter'];mode=row['mode'];tag=mode.removesuffix('_scattered');name=Path(row['log_file']).stem
 build='lookup'+cap+'_'+sc
 if tag=='uniform_random':
  run(['iverilog','-g2012','-I',core,'-DCAP='+cap,'-DSCATTER='+sc,'-o',build+'.vvp',get(4)/'v3_param_table_x/mcu_memory_security.v',get(4)/'v4_paper_direct_lookup/mcu_memory_security_v4.v',core/'bnbcache.v','probe.v'],build)
 ids=(p/f'trace_{tag}.hex').read_text()
 Path('ids.hex').write_text(ids)
 run(['vvp',build+'.vvp','+TRACE=ids.hex','+MODE='+mode],name)
 lines=Path(name+'.log').read_text().splitlines()
 z=[list(map(int,l.split(',')[1:])) for l in lines if l.startswith('CHECK,')]
 assert len(z)==1024 and [v[1] for v in z]==[int(v,16) for v in ids.split()]
 assert all(v[2:6]==[1]*4 and v[6]==v[7] for v in z)
 for i,k in [(6,'mc_mean'),(8,'v3_mean'),(9,'v4_mean')]:assert abs(statistics.mean(v[i] for v in z)-float(row[k]))<=0.000051
 late=[l.split(',') for l in (p/row['log_file']).read_text('utf8','replace').splitlines() if l.startswith('LOOKUP_ROW,')]
 rows.append([name,len(z),len(late),sum(v[8:10]==['0','0'] and v[11]=='0' for v in late),sum(v[10] for v in z)])
 print(rows[-1],flush=True)
save('checks.json',rows)
