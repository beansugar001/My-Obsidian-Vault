import csv,re,statistics as st
from pathlib import Path as P
def rows(p):return list(csv.DictReader(open(p)))
out=open('audit.csv','w',newline='');w=csv.writer(out);w.writerow('case N event request_decision freeze csr loop_net'.split())
for p in sorted([*P('.').glob('*.vcd'),*P('fault').glob('*.vcd')]):
 k=p.stem;log=p.with_suffix('.log').read_text(errors='replace')
 a={};v={};t=0
 for l in p.open():
  l=l.strip()
  if l.startswith('$var'):a[l.split()[3]]=l.split()[4]
  if l.startswith('#'):t=int(l[1:])
  elif l=='1!' and t>=45000:
   v[(t-35000)//10000]=tuple(int(x,2) for x in [F,C,T,R])
  elif l in ('1#','0#'):F=l[0]
  elif l in ('1%','0%'):T=l[0]
  elif l.startswith('b') and l.endswith(' $'):C=l.split()[0][1:]
  elif l.startswith('b') and l.endswith(' &'):R=l.split()[0][1:]
 assert [a[i] for i in '!#$%&']==['clk','freeze','sec_stall_cnt','trap_take','trap_flush_rem']
 for i in range(1,len(v)):
  f,c,h,r=v[i];assert v[i+1][1]-c==int(bool(f or h or r)),(k,i,v[i],v[i+1])
 g={}
 if p.parent==P('fault'):
  for line in re.findall('^RETURN (.*)',log,re.M):
   n,s,d,flag,handler,jump,end,csr=map(int,line.split())
   z=[v[i] for i in range(s,end)]
   assert sum(x[0] for x in z)==csr-3 and sum(x[2] for x in z)==1 and sum(x[3]>0 for x in z)==2 and v[end][1]-v[s][1]==csr
   g.setdefault(k,[]).append([d-s+2,d-s,csr-3,csr])
  assert len(g[k])==1024
  net='NA'
 else:
  ev=rows(k+'_event.csv');ids=rows(k+'_decode.csv')
  n,empty,total,sec,delta=map(int,re.search(r'D3 n=(\d+) empty=(\d+) net=(\d+) sec0=(\d+) stalls=(\d+)',log).groups())
  assert len(ids)==len(ev)==n*(2 if 'Pair' in k else 1) and sum(int(x['csr']) for x in ev)==delta
  net=total/n if 'Pair' not in k else 'pair='+str(total/n)
  for x,y in zip(ev,ids):
   s,d,end,f,c=[int(x[i]) for i in ['start','decision','finish','freeze','csr']]
   assert int(y['id'])+1==s==int(y['ex']) and v[end][1]-v[s][1]==c==f==sum(v[i][0] for i in range(s,end)),(k,x,y)
   g.setdefault(k+'_'+x['kind'],[]).append([end-s+2,d-s,f,c])
 for label,r in g.items():
  line=[label,len(r),*map(st.mean,zip(*r)),net];print(*line);w.writerow(line)
out.close()

