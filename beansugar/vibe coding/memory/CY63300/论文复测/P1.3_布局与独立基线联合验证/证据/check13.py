import csv,re,statistics as st,math,sys,hashlib
from pathlib import Path as P
avg=st.mean
def read(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
def log(f):
 t=f.read_text(errors='ignore')
 assert 'Exiting xsim' in t and '$finish' in t and not re.search('unexpected manner|FAIL |Fatal:|ERROR:',t),f
 return t
def out(n,h,r):
 with open(n+'.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(h.split());w.writerows(r)
def edges(p):
 a=read(p)
 assert all(int(t['id'])+1==int(t['ex']) for t in a)
 return a
def sample(o,i):
 assert int(o['start'])==int(i['ex'])
 return int(o['finish'])-int(i['id'])+1
def pct(x,y):return 100*(x/y-1)
def p99(v):return sorted(v)[math.ceil(.99*len(v))-1]
def nums(s):return {k:int(v) for k,v in re.findall(r'(\w+)=\s*(\d+)',s)}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
b=[];r=[];ft=[];h=[];tr=[];part='--partial' in sys.argv
for f in P('src/rtl').glob('*.v'):assert sha(f)==sha(P('engine/rtl')/f.name)
for t in ['M32','BM32']:
 for c in [64,128,256,512]:
  d=P(f'{t}_{c}_layout')
  if part and not (d/'DONE').exists():continue
  assert 'PASS layouts' in log(d/'console.log')
  if t=='BM32':assert sha(d/'masks.hex')==sha(P(f'M32_{c}_layout/masks.hex'))
  o=read(d/'ops.csv');e=read(d/'events.csv');i=edges(d/'decode.csv');m=(d/'masks.hex').read_text().splitlines()
  assert len(o)==len(i)==len(m)==len(e)==1540
  for j,occ in enumerate([50,75,90,99]):
   live=min(c-1,int(c*occ/100+.5));ref={64:[10,10.8,12.4,15.6],128:[10.1,11,13,17.8],256:[10.3,11.4,14,20.6],512:[10.7,12.2,15.8,24.9]}[c][j]
   for k,case in enumerate(['random','cluster','spaced','tail']):
    s=j*385+k*128;n=128 if k<3 else 1
    v=[];slots=[]
    for a in range(s,s+n):
     mask=int(m[a],16);slot=(mask^(mask+1)).bit_length()-1
     assert mask.bit_count()==live==int(o[a]['live']) and int(o[a]['addr'],16)==0x20000000+slot*16
     x=sample(o[a],i[a]);assert x==9+(slot//32 if t=='M32' else 0)
     assert int(e[a]['csr_delta'])==int(e[a]['freeze'])==x-2
     v.append(x);slots.append(slot)
    h.append([t,c,occ,live,case,n,len(set(m[s:s+n])),avg(slots),avg(v),min(v),p99(v),max(v),ref,pct(avg(v),ref)])
 for case in ['ring','compact','rotate']:
  d=P(t+'_256_'+case)
  if part and not (d/'DONE').exists():continue
  assert 'PASS rounds' in log(d/'console.log')
  o=read(d/'ops.csv');q=read(d/'checks.csv');e=read(d/'events.csv');i=edges(d/'decode.csv')
  assert len(o)==2056 and len(q)==1033 and len(i)==len(e)==2065
  assert all(int(a['reason'])==(9 if j<9 else 12) and a['before']==a['after'] and a['write']=='0' for j,a in enumerate(q))
  v=[sample(a,z) for a,z in zip(o,i[9:],strict=True)]
  assert all(int(a['csr_delta'])==int(a['freeze']) for a in e)
  assert [int(a['addr'],16) for a in o[9::2]]==[0x20000000+j%9*16 for j in range(1024)]
  assert [int(a['gen']) for a in o[9::2]]==[2+j//9 for j in range(1024)]
  gaps=[int(o[j+1]['start'])-int(o[j]['start']) for j in range(10,len(o),2)]
  span=int(o[-1]['finish'])-int(o[9]['finish'])
  r.append([t,case,len(q),avg(v[8::2]),avg(v[9::2]),p99(v[9::2]),avg(gaps),span,span/1023])
 for l in ['df','bounds_read','bounds_write','uaf_read','uaf_write']:
  d=P('FAULT_'+t)
  if part and not (d/(l+'_id.csv')).exists():continue
  a=log(d/(l+'.log'));z=nums(a.split('VERIFIED')[-1]);i=edges(d/(l+'_id.csv'))
  ev=[list(map(int,row.split()[1:])) for row in a.splitlines() if row.startswith('RETURN ')]
  assert len(ev)==len(i)==1024 and z['flags']==2024
  for j,((n,ex,de,flag,en,jmp,ret,csr),u) in enumerate(zip(ev,i)):
   assert n==1001+j and int(u['ex'])==ex<=de<flag<en<jmp<ret
   tr.append([t,l,n,int(u['id']),ex,de,flag,en,jmp,ret,csr])
  assert sum(x[-1] for x in ev)==z['csr'] and sum(x[2]-x[1] for x in ev)==z['wait']
  ft.append([t,l,len(ev),*[avg(v[j]-v[1]+2 for v in ev) for j in range(2,7)],z['wait']/1024,z['held']/1024,z['csr']/1024])
for t in ['BASE','M32','BM32']:
 d=P('IV_'+t)
 for l,n in [('fresh8',8),('fresh128',128),('near253',3),('free8',8),('freeHigh',8)]:
  if part and not (d/(l+'.ok')).exists():continue
  assert (d/(l+'.ok')).exists(),(t,l)
  a=log(d/(l+'.log'));z=nums(a.split('D3 n=')[-1])
  assert z['ok']==1 and z['faults']==0 and z['gross']-z['empty']==z['net'] and z['delta']==z['stalls']==z['frozen']
  o=read(d/(l+'.csv'));i=edges(d/(l+'_id.csv'))
  assert len(o)==len(i)==n and all(int(x['kind'])==(2 if l.startswith('free') else 1) for x in o)
  v=[sample(x,y) for x,y in zip(o,i)]
  if t!='BASE':
   assert all(int(x['csr'])==int(x['freeze'])==int(x['finish'])-int(x['start']) for x in o)
   assert sum(int(x['csr']) for x in o)==z['stalls']
   assert sha(d/(l+'.hex'))==sha(P('IV_BM32')/(l+'.hex'))
  b.append([t,l,n,avg(v),z['net']/n,z['gross'],z['empty'],avg(int(x['decision'])-int(x['start']) for x in o) if t!='BASE' else '',z['stalls']/n])
out('base','core test n ID_done C_net gross empty wait CSR',b)
out('queue','core variant checks full_release reuse reuse_P99 gap span cycles_per_pair',r)
out('fault','core case n detect flag handler jump resume wait held CSR',ft)
out('timeline','core case n id ex detect flag handler jump resume CSR',tr)
out('hat','core cap pct live pattern n unique first_slot mean min P99 max paper pct_diff',h)

print(len(h),len(r),len(b),len(ft))
if not part:assert (len(h),len(r),len(b),len(ft))==(128,6,15,10)

scalar=[]
for t in ['BASE','M32','BM32']:
 d=P('SC_'+t)
 for l,n in [('fresh8',8),('fresh128',128),('near253',3)]:
  assert (d/(l+'.ok')).exists()
  z=nums(log(d/(l+'.log')).split('D3 n=')[-1])
  assert z['ok']==1 and not z['faults'] and z['gross']-z['empty']==z['net'] and z['delta']==z['stalls']==z['frozen']
  o=read(d/(l+'.csv'));i=edges(d/(l+'_id.csv'))
  assert n==len(o)==len(i) and all(x['kind']=='1' for x in o)
  assert sum(int(x['csr']) for x in o)==z['stalls']
  if t!='BASE':assert sha(d/(l+'.hex'))==sha(P('SC_BM32')/(l+'.hex'))
  scalar.append([t,l,n,avg(sample(x,y) for x,y in zip(o,i)),z['net']/n,z['gross'],z['empty'],avg(int(x['decision'])-int(x['start']) for x in o) if t!='BASE' else '',z['stalls']/n])
out('scalar','core test n ID_done C_net gross empty wait CSR',scalar)

for a in read(P('P12_fill.csv')):
 if a['tag'] not in ('M32','BM32'):continue
 row=next(x for x in h if x[0]==a['tag'] and x[1]==int(a['cap']) and x[2]==int(a['pct']) and x[4]=='tail')
 assert row[8]==float(a['sequential'])
for t in ['BASE','M32','BM32']:
 for l in ['fresh8','fresh128','near253','free8','freeHigh']:
  d=P('IV_'+t)
  if t!='BASE':
   o=read(d/(l+'.csv'))
   assert int(o[0]['live'])==dict(fresh8=0,fresh128=0,near253=253,free8=8,freeHigh=253)[l]
for t in ['M32','BM32']:
 for l in ['ring','compact','rotate']:
  p=P(t+'_256_'+l)
  assert sha(p/'snapshot.sha256')==sha(P(t+'_256_ring/snapshot.sha256'))
  for fn in ['fw.hex']:
   assert sha(p/fn)==sha(P('BM32_256_'+l)/fn)
print('PASS 8 layouts, 6 continuous, 15 independent, 9 scalar, 10 fault')

