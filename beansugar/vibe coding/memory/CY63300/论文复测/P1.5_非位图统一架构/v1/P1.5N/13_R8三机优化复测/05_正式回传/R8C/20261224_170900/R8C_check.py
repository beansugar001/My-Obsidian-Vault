from pathlib import Path
import zipfile,sys,io,csv,re,struct,json,hashlib
from fractions import Fraction as F
assert __debug__
sha=lambda b:hashlib.sha256(b).hexdigest()
src,ret=map(Path,sys.argv[1:3])
assert sha(src.read_bytes())=='b6e0194d4a2f7b0fb7ceca753eaeec9a4d21365f53d5103ce622c232418dbd1b'
def verify(f,folder):
 a=zipfile.ZipFile(f)
 assert not a.testzip() and len(set(a.namelist()))==len(a.namelist())
 read=lambda p:a.read(folder+'/'+p)
 seen={'SHA256SUMS.txt'}
 for line in read('SHA256SUMS.txt').decode().splitlines():
  digest,p=line.split('  ',1)
  assert p not in seen and sha(read(p))==digest,p
  seen.add(p)
 assert {folder+'/'+n for n in seen}==set(a.namelist())
 print(f.name,len(seen),sha(f.read_bytes()))
 return read
a=verify(src,'R8C');b=verify(ret,ret.stem)
assert a('SHA256SUMS.txt')==b('inputs.txt') and a('build.json')==b('build.json') and a('config/server.json')==b('server.json')
tasks=json.loads(a('config/tasks.json'))['tasks']
assert tasks==json.loads(b('tasks.json'))
s=json.loads(b('summary.json'))
assert s['input_sha256']==sha(b('inputs.txt')) and s['package']=='R8C' and s['status']=='FULL_DONE' and not s['error']
csvrows=lambda n:list(csv.DictReader(io.StringIO(b(n).decode('utf-8-sig'))))
metrics=csvrows('metrics.csv');compare=csvrows('comparison.csv')
assert len(metrics)==len(s['rows'])==8 and len(compare)==6
needle=b'Sphinx of black quartz judge my '
x=0x13572468
data=bytearray()
for j in range(32768):
 x=(x*1664525+1013904223)%(2**32)
 data.append(32+((x>>24)%95))
for j in range(16):
 i=1024+2048*j
 data[i:i+32]=needle
pos=[m.start() for m in re.finditer(b'(?='+re.escape(needle)+b')',data)]
assert len(pos)==16
h=0
for p in pos:h=(((h<<5)|(h>>27))^(p+1))&0xffffffff
rows=[]
for stage,runs,scope in [('smoke',1,'DIAG'),('formal',250,'FULL')]:
 for i in range(4):
  k='S'+str(i)
  t,=[t for t in tasks if t['id']==k]
  item,=[v for v in s['rows'] if v['stage']==stage and v['task']==k]
  assert item['status']=='PASS'
  r,=[v for v in metrics if v['scope']==scope and v['task']==k]
  read=lambda name:b('work/'+stage+'/runs/'+k+'/'+name).decode(errors='replace')
  log=read('run.txt');rom='/images/'+k+('_diag' if runs==1 else '')+'.hex '
  assert rom in read('go.f') and rom in log and '-runall' in read('go.f') and '-d BASE_MODE' in read('x.f')
  assert 'xsim v2025.2' in log and log.count('BENCH_END ')==log.count('$finish called')==1 and 'R6_OPS count=0' in log
  logs='\n'.join(read(n) for n in ['compile.txt','elab.txt','run.txt'])
  assert not re.search(r'\b(ERROR|FATAL)\b',logs,re.I)
  warns=[l for l in logs.splitlines() if 'warning' in l.lower()]
  assert len(warns)==1 and 'qtag' in warns[0] and '10-3091' in warns[0],warns
  vals={key:int(value,16) for key,value in re.findall(r'\b([ME]\d+)=([0-9a-fA-F]+)',log)}
  ram=struct.pack('<16384I',*(int(s,16) for s in read('ram.txt').split()))
  assert len(vals)==32
  for tag,base in [('M',0xf000),('E',0xf100)]:
   assert struct.unpack_from('<16I',ram,base)==tuple(vals[tag+str(n)] for n in range(16))
  assert ram[4096:36864]==data and bytes(struct.unpack_from('<32I',ram,1280))==needle
  assert list(struct.unpack_from('<%dI'%(16*runs),ram,0x9000))==pos*runs
  p=cost=trials=0
  while p<=32736:
   trials+=1
   for j in range(31,-1,-1):
    cost+=1
    if data[p+j]!=needle[j]:
     p+=1 if i else 31-needle[:-1].rfind(data[p+31])
     break
   else:p+=1
  assert vals['E3']==cost and vals['M5']==vals['E2']==h and vals['E1']==16*runs and vals['M4']==vals['M3']==runs
  assert vals['M12']==t['park'] and not vals['M1']
  if runs>1:assert all(vals[n]==v for n,v in t['check'].items())
  start,end=vals['M6'],vals['M7']
  total=end-start; units=runs*32768
  assert 0<start<end<int(re.search(r'BENCH_END cycles=(\d+)',log)[1])
  assert total==vals['M8']==vals['E6']==int(r['cycles']) and int(r['units'])==units
  c=F(total,units);rate=16/c;dc=100*(c/10-1);dr=100*(10/c-1)
  assert all(abs(float(r[key])-float(v))<=tol for key,v,tol in [('cyc_per_unit',c,0.000051),('perf_16mhz',rate,0.000051),('diff_pct',dc,1e-6),('rate_diff_pct',dr,1e-6)])
  assert r['both_in5']==('' if runs==1 else str(max(abs(dc),abs(dr))<=5))
  assert int(r['comparisons_per_round'])==cost and int(r['positions_checked'])==len(pos)*runs
  if i:
   pair,=[p for p in compare if p['阶段']==stage and p['实验']==k]
   assert int(pair['对照总周期'])==prev and int(pair['实验总周期'])==total and abs(float(pair['周期减少百分比'])-100*(1-total/prev))<1e-6
  prev=total
  rows.append([scope,k,start,end,total,units,trials,cost,16*runs,round(float(c),8),round(float(rate),8),round(float(dc),6),round(float(dr),6),r['both_in5']])
print('PASS: full input, ROM paths, RAM, both mailboxes, match offsets, cycles, comparisons and rates. qtag warning in all 8 elaborations.')
for row in rows:print(*row)
if len(sys.argv)>3:
 out=Path(sys.argv[3])
 buf=io.StringIO()
 writer=csv.writer(buf)
 writer.writerow('scope variant M6 M7 cycles bytes starts_per_round comparisons_per_round hits cycles_per_byte MB_per_s delta_cycles_pct delta_rate_pct both_in5'.split())
 writer.writerows(rows)
 (out/'replay.csv').write_bytes(buf.getvalue().encode('utf-8-sig'))
