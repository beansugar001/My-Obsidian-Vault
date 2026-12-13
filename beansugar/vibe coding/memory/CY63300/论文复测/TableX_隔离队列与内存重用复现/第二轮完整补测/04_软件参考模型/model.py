import random
base=0x20000000
def a(i):return base+256*i
fields='n op idx addr start hs he end pulses valid ex ec code comm we ret snap current freed mismatch qc head tail bitmap recent wd sz'.split()+['q%d'%i for i in range(8)]+['r%d'%i for i in range(4)]+[k+str(i) for i in range(12) for k in ('hat','gen','magic','ram')]
def generate(mode):
 rows=[]
 def send(op,i=0,old=0,stage='-',group='-',size=16):
  nonlocal st,gen,q,h,r,f,ram,tags,sizes
  n=len(rows)+1;wd=0x43000000+n;err=0;ret=0
  if op==0:
   st,gen,ram,tags,sizes=([0]*12 for _ in range(5));q=[];h=f=0;r=[0]*4
  if op==1:
   i=next(k for k,v in enumerate(st) if v in (0,2))
   st[i]=1;gen[i]=(gen[i]+1)%65536;tags[i]=1+old;sizes[i]=size;ret=a(i)
  if op==2:
   if st[i]!=1:err=8
   else:
    if len(q)==8:st[q.pop(0)]=2;h=(h+1)%8
    q.append(i);st[i]=3;r[f]=a(i);f=(f+1)%4;ret=1
  snap=1 if old else gen[i]
  if op>=3:
   if st[i]!=1:err=9
   elif snap!=gen[i]:err=12
   elif op==4:ram[i]=wd
   else:ret=ram[i]
  exp=dict(n=n,op=op,idx=i,addr=a(i),wd=wd,sz=size,valid=1,ex=int(bool(err)),ec=err,code=(2 if op==2 and err else err),comm=int(op>=3 and not err),we=int(op==4 and not err),qc=len(q),head=h,tail=(h+len(q))%8,bitmap=sum(1<<j for j,v in enumerate(st) if v in (1,3)),recent=f,pulses=int(op in (1,2)))
  if not err or op>=3:exp.update(ret=ret)
  if op>=3:exp.update(snap=snap,current=gen[i],freed=int(st[i]!=1),mismatch=int(snap!=gen[i]))
  for j in range(8):exp['q%d'%((h+j)%8)]=a(q[j]) if j<len(q) else 0
  for j,z in enumerate(r):exp['r%d'%j]=z
  for j,v in enumerate(st):
   c=(j^sizes[j]^tags[j]^gen[j])&15
   exp['hat%d'%j]=(a(j)<<26|sizes[j]<<10|v<<8|tags[j]<<4|c) if v else 0
   exp['gen%d'%j]=gen[j];exp['magic%d'%j]=0 if not v else 165 if v==1 else 222
   exp['ram%d'%j]=ram[j]
  rows.append((f'{op} {i} {old} {size} {wd:x}',group,stage,exp))
  return i
 st=gen=q=h=r=f=ram=tags=sizes=None
 def init(g,size=16):
  send(0,group=g)
  for j in range(9):send(1,stage='init',group=g,size=size)
 def cycle(g,size=16,order=range(9)):
  init(g,size)
  for k,j in enumerate(order):send(2,j,0,'A' if k<8 else 'B',g,size)
  send(1,0,1,'C',g,size)
 if mode=='perf':
  for count in [20,100,1000]:
   for t in range(count):cycle(str(count)+'_'+str(t))
 elif mode=='stress':
  for seed in [17,101,1701,63300,20261213]:
   g=str(seed);rng=random.Random(seed);init(g)
   for k in range(1000):
    live=[j for j,v in enumerate(st) if v==1];dead=[j for j,v in enumerate(st) if v>1]
    op=rng.choice([3,4]+([2,2] if live else [])+([1,1] if len(live)+len(q)<12 else [])+([5] if dead else []))
    j=rng.choice((live if op==2 else dead if op==5 else live+dead))
    send(2 if op==5 else op,j,int(op in (3,4) and rng.random()<.5),'mix',g)
  g='steady';cycle(g)
  for k in range(1000):
   send(2,k%9,0,'long',g);send(1,stage='long',group=g)
 elif mode=='control':
  for sz in [16,32,64,128]:cycle(str(sz),sz)
  cycle('reverse',16,range(8,-1,-1))
  cycle('swap',16,[1,0,2,3,4,5,6,7,8])
  for m in range(9):
   g='depth'+str(m);init(g)
   for j in range(m):send(2,j,group=g)
   send(2,8,stage='probe',group=g)
  init('early');send(2,group='early');send(1,group='early')
 elif mode=='orig':
  cycle('cold');init('dup');send(2,group='dup');send(2,group='dup')
 else:
  for probe in (3,4):
   g='read' if probe==3 else 'write'
   init(g)
   def s(op,j,stage,old=0):send(op,j,old,stage,g)
   for j in range(9):s(4,j,'set');s(3,j,'get')
   for j in range(8):s(2,j,'fill')
   for j in range(8):s(probe,j,'U8',1);s(3,8,'recover')
   s(2,8,'evict');s(probe,0,'U1',1);s(probe,8,'extra',1)
   s(1,0,'reuse',1);s(4,0,'new');s(3,0,'new');s(probe,0,'GEN',1);s(3,0,'after');s(4,0,'after');s(3,0,'after')
  g='double';init(g)
  for j in [0,0,1,2,3,4,5,0,6,7,8]:s(2,j,'free')
  s(1,0,'reuse');s(2,0,'refree')
 return rows
def check(obs,expected):
 return {k:[v,obs.get(k)] for k,v in expected.items() if v!=obs.get(k)}

