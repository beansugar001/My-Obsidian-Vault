from pathlib import Path
import csv,statistics,hashlib,zipfile
w=Path(__file__).parent
refs={64:[3.8,10,10.8,12.4,15.6],128:[4,10.1,11,13,17.8],256:[4.2,10.3,11.4,14,20.6],512:[4.5,10.7,12.2,15.8,24.9]}
def data(p,token):
 s=p.read_text(errors='ignore')
 assert 'Fatal:' not in s and 'PASS' in s
 return [x.split() for x in s.splitlines() if x.startswith(token+' ')]
assert len(data(w/'sim.txt','TX'))==109
rows=[]; raw=[]
for c,ref in refs.items():
 d=w/str(c);q=w/('q'+str(c))
 for f in [d,q]:
  assert (f/'PASS').exists()
  for v in (w/'rtl').glob('*.v'):assert v.read_bytes()==(f/'rtl'/v.name).read_bytes()
 a=data(d/'xsim.txt','OBS')
 b=data(q/'xsim.txt','Q')
 assert len(a)==2*c and len(b)==1024
 def delta(r):
  assert r[2:4]==r[4:6]
  return int(r[5])-int(r[4])
 empty=set(delta(r) for r in a[::2])
 assert len(empty)==1
 e=empty.pop()
 for i,r in enumerate(a[1::2]):
  assert int(r[1])==2*i+1 and int(r[9],16)==0x20000000+16*i and r[7]=='1'
  raw.append([c,'alloc',i,i,delta(r),e,delta(r)-e,r[6],r[9]])
 for i,r in enumerate(b):
  assert int(r[1])==i and r[8]==r[9] and r[7]=='1'
  raw.append([c,'LDMeta',64,i,delta(r),e,delta(r)-e,r[6],r[9]])
 for k,pct in enumerate([0,50,75,90,99]):
  j=min(c-1,(c*pct+50)//100) if k else 64
  events=[a[j*2+1]] if k else b
  x=statistics.mean(map(delta,events)); y=x-e
  rows.append([c,pct or 'lookup',j,100*j/c,len(events),ref[k],x,e,y,statistics.mean(int(r[6]) for r in events),100*(x/ref[k]-1),100*(y/ref[k]-1)])
 print(c,sorted(set(delta(r) for r in a[1::2])),e,sorted(set(delta(r) for r in b)),rows[-5])
for name,h,r in [('summary','capacity pct live actual_pct samples paper raw empty net frozen raw_error_pct net_error_pct',rows),('events','capacity op live i raw empty net frozen addr',raw)]:
 with (w/(name+'.csv')).open('w',newline='') as f:
  writer=csv.writer(f);writer.writerow(h.split());writer.writerows(r)
print('within',sum(abs(r[-1])<=5 for r in rows),sum(abs(r[-2])<=5 for r in rows))

