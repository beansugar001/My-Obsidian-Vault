from pathlib import Path
import csv,re,os,collections,hashlib,math
p=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测')
m=p/'TableVIII_最后四项实物性能复现'
data=list(csv.reader((m/'TableVIII_18项实物对照.csv').open(encoding='utf-8-sig')))[1:]
dirs=sorted(x for x in p.glob('TableVIII_*') if x.is_dir() and x.name.split('_')[1] in ['01','02','11','15','最后四项实物性能复现','第三批','第二批','第五批','第四批'])
def read(f):return f.read_text(encoding='utf-8-sig',errors='replace')
rev=p/'CY63300_停驻护栏修订与实物采样复验'
def find(d,n):return next(d.rglob(n))
S=[find(rev,'crc32_revC_r250.S'),find(rev,'aes128_revC_r140_s16384.S')]+[find(dirs[d],n+'*.S') for d,n in [(6,'aes128_dec_revC'),(5,'blowfish_enc'),(5,'blowfish_enc'),(6,'sha1_unroll5'),(6,'bitcount_revC'),(5,'stringsearch_revC')]]+[find(m,n+'.c') for n in ['09','10']]+[find(dirs[8],'bench.c')]*2+[find(dirs[5],'adpcm_enc*.S')]*2+[find(dirs[7],'bench.c')]*2+[find(m,n+'.c') for n in ['17','18']]
import json
def files(i):
 if i==0:return find(p/'CY63300_OSC16MHz修调与实物验证','crc32_aba_analysis.json')
 if i==1:return find(rev,'aes128_acceptance_and_perf.json')
 if i in [3,4,7,12,13]:return find(dirs[5],'batch3_physical_results.json')
 d=(m/data[i][-1]).resolve().parent
 return next(x for x in sorted(d.rglob('*.json'),key=lambda f:'raw_sba' not in f.name) if data[i][6] in read(x))
def walk(t,k=''):
 if isinstance(t,dict):
  for a,v in t.items():yield from walk(v,k+'.'+a)
 elif isinstance(t,list):
  for j,v in enumerate(t):yield from walk(v,k+f'[{j}]')
 else:yield k,t

S[0]=Path(r'D:\project\RISCV-63300\_analysis\cy63300_cpu_freq_r2_20261216\crc32_aba\prod\crc32_aba_revC.S')
def raw(i):
 if i==0:return find(files(0).parent.parent,'measurement_crc32_aba_raw_sba.json')
 if i==1:return next(x for x in rev.rglob('measurement_aes128_revC_raw_sba.json') if data[i][6] in read(x))
 if i in [3,4,7,12,13]:return find(dirs[5],'measurement_'+{3:'blowfish',4:'blowfish',7:'stringsearch',12:'adpcm',13:'adpcm'}[i]+'_raw_sba.json')
 return files(i)
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
def rel(x):return x.resolve().relative_to(p).as_posix() if x.resolve().is_relative_to(p) else x.as_posix()
def calc():
 rows=[]
 for i,r in enumerate(data):
  f=raw(i);o=json.loads(read(f));w=o.get('raw_ex_words_u32',[])
  k={3:5,4:9,7:6,10:0,11:4,12:3,13:9,14:0,15:4}.get(i)
  key='inner_cycles' if i in (8,9,16,17) else 'cyc_delta'
  cyc=w[k] if k!=None else o[key]
  assert cyc==int(r[6])
  n=int(r[5]);c=cyc/n;pc=float(r[8]);pp=float(re.match(r'[\d.]+',r[14])[0])
  assert abs(c-float(r[9]))<1e-6
  factor=[16]*8+[1/16e6,16,16e6,16e6,16000,16000,16e6,16e6,1/16000,16000]
  rate=c*factor[i] if i in (8,16) else factor[i]/c
  lo,hi=(pp*.95/factor[i],pp*1.05/factor[i]) if i in (8,16) else (factor[i]/(pp*1.05),factor[i]/(pp*.95))
  lo=max(lo,pc*.95);hi=min(hi,pc*1.05)
  assert lo<=hi and abs(rate-float(r[12]))<.0001
  ratio=100*(c/pc-1);dp=100*(rate/pp-1)
  unit='保持' if lo<=c<=hi else (f'至少降{100*(1-hi/c):.2f}%' if c>hi else '核对工作量')
  b=next((q for q in S[i].parent.rglob('*.bin') if sha(q)==o.get('candidate_sha256')),None)
  rows.append([i+1,r[1],cyc,n,pc,c,ratio,r[14],rate,dp,lo,hi,unit,rel(S[i]),rel(f),'raw_ex_words_u32[%d]'%k if k!=None else key,o.get('dual_read_match'),o.get('startup_image_match'),o.get('candidate_sha256'),rel(b) if b else '待关联',rel(m/r[-1]),sha(S[i]),sha(f)])
 return rows
def replay():
 routes=[(int(a,16),int(b)) for a,b in re.findall(r'\{\s*(0x\w+?)u,\s*(\d+)u,',read(S[17]))];assert len(routes)==20
 nodes={(j,x>>(32-j)) for x,l in routes for j in range(l+1)}
 depths=[];fallback=0
 for n in range(50000):
  x=routes[n%500][0] if n%500<20 else (0x0A010200+n*0x010101)&0xffffffff
  j=0
  while j<=32 and (j,x>>(32-j)) in nodes:j+=1
  depths.append(j)
  fallback+=not any(l and x>>(32-l)==a>>(32-l) for a,l in routes)
 pat=b''.join(int(x,16).to_bytes(4,'little') for x in re.findall(r'0x[0-9A-Fa-f]+',read(S[7]).split('pat_const:')[1].split('.org')[0]))
 assert len(pat)==32
 a=0x13572468;t=bytearray()
 for _ in range(32768):
  a=(a*1664525+1013904223)&0xffffffff;t.append(32+(a>>24)%95)
 for z in range(1024,32737,2048):t[z:z+32]=pat
 skip={x:31-i for i,x in enumerate(pat[:-1])}
 pos=vis=cmp=hit=0
 while pos<=32736:
  vis+=1
  for j in range(31,-1,-1):
   cmp+=1
   if t[pos+j]!=pat[j]:pos+=skip.get(t[pos+31],32);break
  else:pos+=1;hit+=1
 w=json.loads(read(raw(7)))['raw_ex_words_u32']
 assert w[0]==hit and cmp==w[3]
 return dict(Patricia_nodes=len(nodes),mean_nodes=sum(depths)/50000,default_only=fallback,BMH_windows=vis,BMH_comparisons=cmp,BMH_matches=hit)
rows=calc();stats=replay()

assert len(rows)==18 and all(x[16] and x[17] and x[19]!='待关联' for x in rows)
for d,n,j,labs in [(8,'cycles.csv',10,['FFT','IFFT']),(7,'per_frame.csv',14,['enc','dec'])]:
 t=list(csv.DictReader(read(find(dirs[d],n)).splitlines()))
 for k,lab in enumerate(labs):
  z=[v for v in t if list(v.values())[0]==lab]
  assert len(z)==rows[j+k][3] and sum(int(v['cycles']) for v in z)==rows[j+k][2]
  assert all(v['fnv']==v['ref'] for v in z) if d==7 else all(int(v['hash'],16)==[0xed5bd70f,0xb8294bb][k] for v in z)
  stats[lab]=[len(z),sum(int(v['cycles']) for v in z)]
if __name__=='__main__':
 print(stats)
 for x in rows:print(x[0],round(x[9],2),round(x[10],3),round(x[11],3),x[12])
