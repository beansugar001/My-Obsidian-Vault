import random,gzip
from collections import Counter
warm,N=1260,10080
def make(w):
 cold=range(2,w)
 base=[j for x in cold for j in (0,1,x)]*2
 orders=dict(round=base,pairs=[j for x in cold for j in (0,1,0,1,x,x)])
 for seed in range(63301,63313):
  b=base.copy();random.Random(seed).shuffle(b);orders["s"+str(seed)]=b
 assert all(Counter(a)==Counter(base) and N%len(a)==warm%len(a)==0 for a in orders.values())
 return orders
def seq(w,key):
 b=make(w)[key];return b*((warm+N)//len(b))
def model(n,p,a):
 q=[];slots=[];hits=[];evictions=[]
 def score(v):return q.index(v)+(3 if p==4 and v<2 else 0)
 for x in a:
  m=int(x in q)
  old=-1
  if m:q.remove(x)
  elif len(slots)<n:slots.append(x)
  else:
   old=min(slots,key=score);slots[slots.index(old)]=x;q.remove(old)
  q.append(x)
  hits.append(m);evictions.append((old,(1<<len(q))-1))
 return hits,evictions
def cpu(n,p,k,h,log):
 [result]=[x for x in log if x.startswith('T4_RESULT')]
 r=dict(x.split('=') for x in result.split(',')[1:])
 assert r['cfg']==f'c{n}_{p}' and r['bench']==k
 g=lambda key:int(r[key])
 assert g('pass')==1 and g('xz')==g('faults')==0 and g('commits_ldm')==g('n_ops')==N
 assert g('meas_cyc')-g('emp_cyc')==g('net_cyc')==g('t_meas_e')-g('t_meas_s')-g('t_emp_e')+g('t_emp_s')
 spans=[];a=seq(16,k)[warm:];i=0
 for l in log:
  if not l.startswith('EV,'):continue
  _,stamp,addr,m,s,re,state,base,qt=l.split(',')
  assert int(addr,16)==int(base,16)==0x20000000+64*a[i]
  spans.append((int(m),int(s),int(re),int(state)))
  if s=='0':
   assert spans==([(1,0,0,0)] if h[i] else [(0,1,0,0),(0,1,0,1),(0,1,0,2),(1,0,1,0)])
   spans=[];i+=1
 assert not spans and i==N and g('mc_hits')==sum(h) and g('mc_misses')==N-sum(h)
 assert g('net_cyc')==2*N+3*g('mc_misses') and g('sec_stalls')==3*g('mc_misses')
 return g('net_cyc'),g('emp_cyc')
