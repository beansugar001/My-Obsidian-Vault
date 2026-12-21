import csv,os,statistics as st,collections as co,sys
from pathlib import Path as P
os.chdir(P(__file__).resolve().parent)
def read(f):return list(csv.reader(f.open()))[1:]
rows=[];hist=[]
for a in 'serial f16 f32 rev dual last out'.split():
 width=dict(serial=1,f32=32).get(a,16)
 order=list(range(256))
 if a=='rev':order.reverse()
 if a=='dual':order=[x for b in range(0,128,8) for x in [*range(b,b+8),*range(255-b,247-b,-1)]]
 for mode in range(6):
  d=P(a)/str(mode)
  if not (d/'pass').exists():continue
  assert 'TRACE_PASS' in (d/'run.txt').read_text()
  ops=read(d/'op.csv');dec=read(d/'decode.csv')
  assert len(ops)==len(dec)==18552
  obj={};q=co.deque();free=co.deque();anchor=0;seed=17
  metrics=co.defaultdict(list)
  for j,(z,l) in enumerate(zip(ops,dec)):
   z[5]=int(z[5],16)
   x,s,t,y,op,addr,slot,live,nq,g=map(int,z)
   assert int(l[0])+1==int(l[1])==x and x<=s<=t<y and live==len(obj) and len(q)==nq,(d,j,z)
   if j<256:idx=j
   elif j<264:idx=j-8
   else:
    r,u=divmod(j-264,6)
    if not u:
     seed=(109*seed+89)&65535
     k=[0,245,(3*r)%246,seed%(21 if r%4 else 246),seed%248,0][mode]
    idx=(k+u%3*(83 if mode>=4 else 1))%248
   assert op==int(j<256 or j>=264 and u>=3)
   if op:
    want=(0x20000000+j*64,order[j]) if j<256 else free.popleft()
    assert idx not in obj and (addr,slot)==want,(d,j,z,want)
    obj[idx]=want
    expected=(order.index(slot)//width-anchor)%(256//width)+1
    assert g==expected==s-x and t==s+1 and y==t+1,(d,j,z,expected)
    if a=='last':anchor=slot//16
   else:
    assert obj.pop(idx)==(addr,slot),(d,j,z)
    q.append((addr,slot))
    if len(q)>8:
     free.append(q.popleft())
     if a=='out':anchor=free[-1][1]//16
   if 253<=j<256:metrics['tail'].append(y-x+2)
   if j>=6264:
    metrics['alloc' if op else 'release'].append(y-x+2)
    if op:
     metrics['first'].append(s-x)
     metrics['a'+str(live)].append(y-x+2)
    if u==0:start=x-1
    if u==5:metrics['batch'].append(y-start+1)
  assert len(obj)==248 and len(q)==8 and not free
  for m,v in metrics.items():hist.append([a,mode,m,len(v),str(dict(sorted(co.Counter(v).items())))])
  rows.append([a,mode]+[st.mean(metrics[m]) for m in 'tail alloc release first a245 a246 a247 batch'.split()])
  print(a,mode,*[round(x,3) for x in rows[-1][2:5]],flush=True)
for f,col,v in [('results','arch mode tail alloc release first live245 live246 live247 batch',rows),('hist','arch mode metric n distribution',hist)]:
 with open(f+'.csv','w',newline='') as h:
  wr=csv.writer(h);wr.writerow(col.split());wr.writerows(v)
