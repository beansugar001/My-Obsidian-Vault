from pathlib import Path
import csv,zipfile,collections,statistics,math
z=zipfile.ZipFile(next(Path().glob('P1.4b_*/P14*.zip')))
t=next(Path().glob('2026-12-20_TableX*/03*'))
C=collections.Counter()
for name in ['X_fixed','X_ring']:
 for r in csv.DictReader((t/name/'ops.csv').open()):
  i=int(r['id']); slot=(int(r['addr'],16)-0x20000000)//16
  a,b,c,d,e=[int(r[k]) for k in 'start request hat finish end_ex'.split()]
  assert e-a==int(r['delta'])
  C[name,'initial' if i<8 else 'full' if i%2==0 else 'reuse',slot,int(r['live']),int(r['queue']),b-a,c-b,d-c,e-d,e-a]+=1
print('X',sum(C.values()),[(k,v) for k,v in C.items() if k[2] in (0,7,8)][:12])
Y=[]
for cap in [64,128,256,512]:
 for w in [4,8,16,32]:
  p=(f'A{w}F32_' if w!=32 else 'history/M32_')+str(cap)+'_layout/'
  read=lambda f:z.read(p+f).decode().splitlines()
  masks=read('masks.hex')
  if w==4: ref=masks
  assert ref==masks
  ev=list(csv.DictReader(read('events.csv'))); dec=list(csv.DictReader(read('decode.csv')))
  assert len(ev)==len(dec)==len(masks)==1540
  for j,pct in enumerate([50,75,90,99]):
   for k,pattern in enumerate(['random','cluster','spaced','tail']):
    n=128 if k<3 else 1
    slots=[];xs=[];ph=set()
    for i in range(j*385+k*128,j*385+k*128+n):
     m=int(masks[i],16); s=(m^(m+1)).bit_length()-1
     r=ev[i];a=int(dec[i]['id']);b,c,d,e=[int(r[h]) for h in 'accept select_edge hat finish'.split()]
     assert int(r['live'])==m.bit_count()==min(cap-1,int(cap*pct/100+.5)) and int(r['addr'],16)==0x20000000+s*16
     x=e-a+1
     assert x==9+s//w==int(r['csr_delta'])+2
     ph.add((b-a,c-b-s//w,d-c,e-d+1))
     slots.append(s);xs.append(x)
    avg=statistics.mean; q=lambda v: sorted(v)[math.ceil(.99*n)-1]
    Y.append([cap,pct,w,pattern,n,avg(slots),q(slots),max(slots),avg(xs),q(xs),max(xs),str(sorted(ph))])
print(sum(y[4] for y in Y),set(y[-1] for y in Y))
print([y for y in Y if y[0]==512 and y[1]==99 and y[2]==4])
