from run import *
import statistics as st,math,collections,itertools
sys.path.insert(0,str(hist/'model'))
import quarantine_ref_model as old
A,B=map(lambda x:Path(x).resolve(),sys.argv[1:3])
out=Path(sys.argv[3]).resolve();out.mkdir(exist_ok=True,parents=True)
def read(f):
 with f.open() as handle:return list(csv.DictReader(handle))
def save(p,rows):
 with p.open('w',newline='',encoding='utf-8-sig') as h:
  w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def dig(p):return hashlib.sha256(p.read_bytes()).hexdigest()
records={}
for p in A.rglob('*'):
 if p.name not in ('raw.log','ops.txt','expected.jsonl','actual.csv','diff.json','edges.csv','caught.json','audit.json','trace.vcd','metrics.json','result.csv','first.json','span.json'):continue
 k=p.relative_to(A);z=B/k
 if p.suffix=='.vcd':
  def normalized(f):return f.read_bytes().split(b'$end',1)[1]
  assert normalized(p)==normalized(z),k
 elif p.name=='raw.log' and k.parts[0].startswith('mix'):
  assert p.read_bytes().replace(b'roundA',b'ROOT')==z.read_bytes().replace(b'roundB',b'ROOT'),k
 else:assert dig(p)==dig(z),k
 records[str(k)]=dig(p)
js(out/'replica.json',records);print('replica',len(records))
sw,checks=old.run_identical_sequence()
for j in range(4):
 p=A/f'v{j}/raw.log';rows=old.parse_rtl_csv(p)
 assert len(rows)==len(sw)==56
 d=old.diff_traces(sw,rows);js(out/f'v{j}.json',d)
 names=[s for s in p.read_text().splitlines() if s.startswith('[CHECK_')]
 assert len(names)==19
 put(out/f'v{j}.txt','\n'.join(names))
 print('v',j,len(d),sum('PASS' in s for s in names))
for j in [0,3]:
 obs=[s.split(',') for s in (A/f'native{j}/raw.log').read_text().splitlines() if s.startswith('OBS,')]
 assert len(obs)==45
 for n in [*range(27,35),36,37]:
  assert obs[n-1][5:8]==['0','1','00000009']
 for n in [*range(1,27),35,38,39,40,41,43,44,45]:assert obs[n-1][5:7]==['1','0']
 assert obs[41][5:8]==['0','1','00000008']
 assert obs[37][10]=='2' and obs[37][11]==('8' if j else '7')
cpu=[s.split(',') for s in (A/'cpu/raw.log').read_text().splitlines() if s.startswith('CPU,')]
assert len(cpu)==320 and all(s[5:8]==['0']*3 for s in cpu)
assert {'0020918b','0001a00b'}<=set(s[4] for s in cpu)
assert '65536,    1,0, 8' in (A/'wrap/raw.log').read_text()
def wave(f):
 ids={};v={};edges={};t=0
 for s in f.read_text().splitlines():
  if s.startswith('$var'):
   l=s.split();ids[l[3]]=l[4]
  elif s.startswith('#'):
   if t%10000==5000:edges[t//10000+1]=v.copy()
   if t%10000==0:edges[-(t//10000+1)]=v.copy()
   t=int(s[1:])
  elif s and s[0] in '01xzb':
   x,key=s[1:].split() if s.startswith('b') else (s[0],s[1:])
   v[ids[key]]=None if 'x' in x or 'z' in x else int(x,2)
 return edges
verified=[]
def cross(path,mode):
 e=wave(path/'trace.vcd')
 for row in read(path/'actual.csv')[:148]:
  n=int(row['n']);op=int(row['op'])
  if not op:continue
  a,b=int(row['start']),int(row['end'])
  z=e[b]
  if op<=2:
   hs,he=int(row['hs']),int(row['he'])
   assert e[-a]['instruction_valid_i']==1 and e[hs-1]['hen']==1 and e[hs-1]['hstate']==0,(mode,n,a,hs)
   assert e[he]['hv']+e[he]['herr']==1 and z['result_valid_o']==1 and z['exception_o']==int(row['ex'])
   assert [t for t in range(a,b+1) if e[t]['result_valid_o']]==[b]
   assert [t for t in range(a,b+1) if e[t-1]['hen']]==[hs]
   assert not any(e[t]['hv'] or e[t]['herr'] for t in range(hs,he))
  else:
   for var,col in [('fault','ec'),('commit','comm'),('wen','we'),('mismatch','mismatch'),('snapshot','snap'),('current','current'),('done','valid'),('target','ram'+row['idx'])]:
    assert z[var]==int(row[col]),(n,var,z[var],row[col])
   if int(row['ex']):assert not z['allow'] and not z['wen'] and not z['commit']
  verified.append(dict(case=mode,n=n,start=a,end=b,T1=row['T1'],cycles=b-a+1,ex=row['ex'],ec=row['ec']))
for sub in ['', 'r6']:
 for m in ['func','perf']:cross(A/sub/m,sub+'_'+m)
save(out/'vcd.csv',verified);print('VCD',len(verified))
def stats(x):
 n=len(x);y=sorted(x);q=lambda p:y[math.ceil(n*p/100)-1]
 h=collections.Counter(x)
 def inv(p):
  total=0
  for k in sorted(h):
   total+=h[k]
   if total*100>=p*n:return k
 avg=sum(k*v for k,v in h.items())/n
 assert avg==st.mean(x) and max(h)==max(x) and all(inv(p)==q(p) for p in [90,95,99])
 return dict(n=n,mean=avg,median=st.median(y),min=min(x),max=max(x),p90=q(90),p95=q(95),p99=q(99),sd=st.pstdev(y),hist=dict(sorted(h.items())))
allstats=[];stress=[];controls=[];assertions={}
for sub in ['','r6']:
 for mode in ['func','perf','stress','control','orig']:
  if sub and mode=='orig':continue
  p=A/sub/mode;rows=read(p/'actual.csv')
  count=0
  with (p/'raw.log').open() as h,(p/'expected.jsonl').open() as l,(p/'ops.txt').open() as u:
   for row,raw,model,request in itertools.zip_longest(rows,(s for s in h if s.startswith('ROW,')),l,u):
    group,stage,expect=json.loads(model)
    observed=list(map(int,raw.split(',')[1:]))
    assert observed==[int(row[k]) for k in fields]
    op,i,oldref,size,wd=request.split()
    assert list(map(int,(op,i,size)))==[int(row[k]) for k in ['op','idx','sz']] and int(wd,16)==int(row['wd'])
    assert group==row['group'] and stage==row['stage']
    if mode!='orig':
     assert all(int(row[k])==v for k,v in expect.items()) and row['match']=='1'
     if int(op) in [1,2]:assert int(row['T1'])==int(row['he'])-int(row['hs'])+1 and int(row['T2'])==int(row['end'])-int(row['start'])+1
     count+=len(expect)
  assertions[sub+'/'+mode]=[len(rows),count]
  if mode=='perf':
   for repeat in (20,100,1000):
    for stage in 'ABC':
     z=[r for r in rows if r['group'].startswith(str(repeat)+'_') and r['stage']==stage]
     assert len(z)==repeat*(8 if stage=='A' else 1)
     for name in ['T1','T2']:
      success=sum(r['valid']=='1' and r['ex']=='0' for r in z)
      allstats.append(dict(version=sub or 'rev34',repeat=repeat,stage=stage,boundary=name,success=success,failed=len(z)-success,**stats([int(r[name]) for r in z])))
  if mode=='stress':
   for group in sorted(set(r['group'] for r in rows)):
    z=[r for r in rows if r['group']==group and r['stage'] in ('mix','long')]
    assert len(z)==(2000 if group=='steady' else 1000)
    for op in '1234':
     xx=[r for r in z if r['op']==op]
     if xx:stress.append(dict(version=sub or 'R5',seed=group,op=op,faults=sum(int(r['ex']) for r in xx),errors=sum(r['match']!='1' for r in xx),**stats([int(r['T2']) for r in xx])))
  if mode=='control':
   for group in sorted(set(r['group'] for r in rows)):
    for stage in ['A','B','C','probe']:
     xx=[int(r['T2']) for r in rows if r['group']==group and r['stage']==stage]
     if xx:controls.append(dict(version=sub or 'rev34',group=group,stage=stage,**stats(xx)))
  if mode=='func' and sub:
   qrows=[];faults=[];objects=[]
   for i,r in enumerate(rows):
    queue=[(int(r['q'+str((int(r['head'])+j)%8)])-base)//256 for j in range(int(r['qc']))]
    for j in range(9):
     k=str(j);hatval=int(r['hat'+k]);state=(hatval>>8)&3
     objects.append(dict(n=i+1,op=r['op'],id=j,addr=hex(hatval>>26),size=(hatval>>10)&65535,state=state,live=int(state==1),gen=r['gen'+k],queue=queue.index(j) if j in queue else '-',recent=[h for h in range(4) if int(r['r'+str(h)])==a(j)],data=r['ram'+k],ret=r['ret'],ex=r['ex'],cycles=r['T2'],integrity=r['match']))
    o=objects[-9+int(r['idx'])]
    qrows.append(dict(n=i+1,group=r['group'],stage=r['stage'],op=r['op'],id=r['idx'],addr=hex(int(r['addr'])),depth=r['qc'],queue=queue,head=r['head'],tail=r['tail'],state=o['state'],gen=o['gen'],cycles=r['T2']))
    if r['stage'] in ['U8','U1','GEN','extra']:
     assert all(r[k]==rows[i-1][k] for k in fields[20:25]+fields[27:])
     faults.append(dict(n=i+1,group=r['group'],stage=r['stage'],id=r['idx'],state=o['state'],old=r['snap'],current=r['current'],expected=12 if r['stage']=='GEN' else 9,actual=r['ec'],before=rows[i-1]['ram'+r['idx']],after=o['data'],commit=r['comm'],we=r['we'],cycles=r['T2'],match=r['match']))
   assert len(faults)==22 and all(int(x['actual'])==x['expected'] for x in faults)
   save(out/'table3.csv',faults);save(out/'table4.csv',qrows);save(out/'objects.csv',objects)
js(out/'checks.json',assertions)
save(out/'stats.csv',allstats);js(out/'stats.json',allstats)
save(out/'stress.csv',stress);save(out/'controls.csv',controls)
print('all',assertions)
print('stress faults',sum(x['faults'] for x in stress if x['version']=='r6'))
print(stress[-2:])

