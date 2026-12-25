from pathlib import Path
import sys,hashlib,zipfile,io,struct,re,csv,json
from fractions import Fraction as F
assert __debug__
def sha(b):return hashlib.sha256(b).hexdigest()
def archive(f,p):
 a=zipfile.ZipFile(f)
 assert not a.testzip() and len(a.namelist())==len(set(a.namelist()))
 get=lambda n:a.read(p+'/'+n)
 names={'SHA256SUMS.txt'}
 for l in get('SHA256SUMS.txt').decode().splitlines():
  h,n=l.split('  ',1)
  assert n not in names and sha(get(n))==h,n
  names.add(n)
 assert {p+'/'+n for n in names}==set(a.namelist())
 return get
def symbol(elf,s):
 assert elf[:6]==b'\x7fELF\x01\x01'
 off=struct.unpack_from('<I',elf,32)[0]
 stride,n=struct.unpack_from('<HH',elf,46)
 secs=[struct.unpack_from('<10I',elf,off+i*stride) for i in range(n)]
 for sec in secs:
  if sec[1]!=2:continue
  syms=secs[sec[6]][4]
  for i in range(sec[4],sec[4]+sec[5],sec[9]):
   ix,ad,size=struct.unpack_from('<III',elf,i)
   if elf[syms+ix:].split(b'\0',1)[0]==s.encode():
    assert size==16384
    return ad-0x20000000
 raise ValueError(s)
def shortest(graph,i):
 # Independent Bellman-Ford on the actual saved matrix.
 d=[10**8]*64;d[i]=0
 for _ in range(63):
  old=d.copy()
  for u in range(64):
   for j,w in enumerate(graph[u]):
    if w!=9999 and old[u]+w<d[j]:d[j]=old[u]+w
  if old==d:break
 return d[i+32]
def validate(z,ret):
 k=ret.name.split('_')[1]
 q=k=='R10A'
 src=next((z/'01_发给同学').glob(k+'_*.zip'))
 assert sha(src.read_bytes())+'  '+src.name in (src.parent/'SHA256SUMS.txt').read_text(encoding='utf-8-sig')
 a=archive(src,k);b=archive(ret,ret.stem)
 assert a('SHA256SUMS.txt')==b('inputs.txt') and a('build.json')==b('build.json') and a('config/server.json')==b('server.json')
 tasks=json.loads(a('config/tasks.json'))['tasks']
 assert tasks==json.loads(b('tasks.json'))
 sumry=json.loads(b('summary.json'))
 assert sumry['package']==k and sumry['input_sha256']==sha(b('inputs.txt')) and sumry['status']=='FULL_DONE' and not sumry['error']
 rows=lambda name:list(csv.DictReader(io.StringIO(b(name+'.csv').decode('utf-8-sig'))))
 metrics=rows('metrics')
 assert len(metrics)==len(sumry['rows'])==2*len(tasks)
 expected_ids='Q0 Q3 Q4 Q5 Q6 Q7' if q else 'D3 D4 D5 D6 D7'
 assert [t['id'] for t in tasks]==expected_ids.split()
 matrix=[[0 if i==j else 9999 if (i+j)%7==0 else (i*31+j*17)%50+1 for j in range(64)] for i in range(64)]
 ref=sorted((((i*0x9e3779b9)^(i*0x85ebca6b))&0xffffffff) for i in range(4096)) if q else [shortest(matrix,i) for i in range(20)]
 totals={};report=[];traces=[];warnings=[];vers=set()
 for stage,scope,count in [('smoke','DIAG',1),('formal','FULL',5 if q else 25)]:
  for t in tasks:
   tid=t['id'];tag=tid+('_diag' if count==1 else '')
   ss,=[s for s in sumry['rows'] if s['stage']==stage and s['task']==tid]
   assert ss['status']=='PASS'
   m,=[v for v in metrics if v['scope']==scope and v['task']==tid]
   read=lambda name:b('work/'+stage+'/runs/'+tid+'/'+name).decode(errors='replace')
   path='engine/table08/sources/'+tag+'/'
   p=json.loads(a(path+'provenance.json'))
   code='qsort.c' if q else 'dijkstra.c'
   author=Path('D:/project/RISCV-63300/三方测试/Repo_Fanglongrui/test/benchmarks')/code
   assert sha(author.read_bytes())==p[code]
   assert a(path+'program.bin')==a('engine/table08/images/'+tag+'.bin')
   log=read('run.txt');cmd=read('go.f')
   ver=re.search('xsim v([0-9.]+)',log)[1];vers.add(ver)
   assert '-d BASE_MODE' in read('x.f') and '-runall' in cmd and 'PARK=3ff4' in cmd
   assert all('/images/'+tag+'.hex ' in x and 'BOOT=0' in x for x in [log,cmd])
   assert 'R6_OPS count=0' in log and log.count('BENCH_END ')==1 and log.count('$finish called')==1
   logs=read('compile.txt')+read('elab.txt')+log
   assert not re.search(r'\b(ERROR|FATAL|SIM_FAIL|SIM_TIMEOUT)\b',logs,re.I)
   warn=[l for l in logs.splitlines() if 'WARNING:' in l]
   assert all('qtag' in l and 'VRFC 10-3091' in l for l in warn)
   warnings+=warn
   mem=struct.pack('<16384I',*(int(v,16) for v in read('ram.txt').split()))
   vals={i:int(h,16) for i,h in re.findall(r'\b([ME]\d+)=(\w{8})',log)}
   for key,off in [('M',0xf000),('E',0xf100)]:
    assert struct.unpack_from('<16I',mem,off)==tuple(vals[key+str(j)] for j in range(16))
   assert all(vals[field]==value for field,value in (t if count>1 else t['diagnostic'])['check'].items())
   assert vals['M4']==vals['M6']==count and vals['M5']==1 and vals['M7']==int(tid[1])
   addr=symbol(a(path+'program.elf'),'a' if q else 'AdjMatrix')
   real=list(struct.unpack_from('<4096I',mem,addr))
   if q:
    assert real==ref and list(struct.unpack_from('<4096I',mem,0))==ref
    assert a(path+'main.c').index(b'for(unsigned r=0;r<ROUNDS;r++)')<a(path+'main.c').index(b'a[i]=(i*0x9E3779B9u)')<a(path+'main.c').index(b'unsigned start=tick()')
   else:
    assert real==sum(matrix,[]) and list(struct.unpack_from('<%dI'%(20*count),mem,0))==ref*count
   h=2166136261;prev=0;periods=[]
   for i in range(count):
    start,end,sig=struct.unpack_from('<3I',mem,0xe000+i*12)
    for u in ref:h=((h^u)*16777619)&0xffffffff
    assert h==sig and prev<=start<end<int(re.search(r'BENCH_END cycles=(\d+)',log)[1])
    prev=end;periods.append(end-start)
    traces.append([stage,tid,i+1,start,end,end-start,hex(sig)])
   cycles=sum(periods)
   totals[stage,tid]=cycles
   assert cycles==int(m['cycles'])==vals['M3'] and int(m['units'])==count and h==vals['M2']
   c=F(cycles,count);tm=c/(16000000 if q else 16000)
   dc=c/(6400000 if q else 950000)-1;dr=tm/(F('0.4') if q else 59)-1
   assert all(abs(float(m[f])-float(v))<1.0e-6 for f,v in [('cyc_per_unit',c),('perf_16mhz',tm),('diff_pct',dc*100),('rate_diff_pct',dr*100)])
   assert m['both_in5']==('' if count==1 else str(max(abs(dc),abs(dr))<=F('0.05')))
   report.append([tid,scope,ver,count,cycles,min(periods),max(periods),float(c),float(tm),round(float(dc*100),6),round(float(dr*100),6),m['both_in5'],hex(addr+0x20000000)])
 for row in rows('comparison'):
  st=row['阶段'];x=totals[st,row['对照']];y=totals[st,row['实验']]
  assert x==int(row['对照总周期']) and y==int(row['实验总周期']) and abs(100*(1-y/x)-float(row['周期减少百分比']))<1e-6
 print(k,vers,len(warnings),'warnings',sha(ret.read_bytes()),'PASS')
 for row in report:
  if row[1]=='FULL': print(*row)
 return report,traces,warnings,ref,src
if __name__=='__main__':
 for arg in sys.argv[2:]:validate(Path(sys.argv[1]),Path(arg))
