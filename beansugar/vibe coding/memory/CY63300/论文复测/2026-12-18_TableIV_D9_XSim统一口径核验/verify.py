from pathlib import Path as P
import csv,re,hashlib
def get(t,p):
 l=next(x for x in t.splitlines() if x.startswith(p+' '))
 return {k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',l)}
def wave(path):
 values={};names={};rows=[];start=acc=pool=None
 for l in path.open():
  l=l.strip()
  if l.startswith('$var'):
   a=l.split();names[a[3]]=a[4]
  elif l.startswith('#'):time=int(l[1:])//10000
  elif l and l[0] in '01bxz':
   if l.startswith('b'):val,key=l[1:].split()
   else:val,key=l[0],l[1:]
   name=names.get(key)
   if name=='clk' and val=='1':
    if values.get('start')=='1':start=time;acc=pool=None
    if values.get('hat_enable')=='1' and values.get('state')=='0':acc=time
    if values.get('state')=='11' and values.get('pool_found_comb')=='1':pool=time
    if values.get('finish_op')=='1' and start!=None:
     if pool!=None:rows.append((start,acc,pool,time))
     start=None
   values[name]=val
 return rows
out=[];edges=[]
for s in ['burst','pair','warmPair','near245','scatter']:
 for m in ['BASE','SEHTAG','W8','F8']:
  d=P('probe' if m=='BASE' else 'repeat')/m;t=(d/(s+'.log')).read_text(errors='replace')
  r=get(t,'D3');b=get(t,'TB');w=get(t,'WIN');n=r['n']
  assert r['ok']==1 and r['faults']==0 and b['gross']-r['empty']==r['net'] and b['delta']==b['frozen']==r['stalls'] and '$finish called' in t
  z=[s,m,n,r['net']/n,r['stalls']/n]
  if m!='BASE':
   a=wave(d/(s+'.vcd'))[-n:]
   assert len(a)==w['req5']==n
   assert sum(f-i+1 for i,j,k,f in a)==w['done5'] and sum(k-j for i,j,k,f in a)==w['pool5'] and sum(k-i for i,j,k,f in a)==w['before5']
   for i,j,k,f in a:edges.append([s,m,i,j,k,f,k-i])
   z+=[w[x]/n for x in ['done5','before5','pool5','all5','ftotal5']]+[w['used5'],get(t,'FIFO8')['hit8']]
  out.append(z);print(*z[:7])
for name,head,rows in [('wave','scenario mode start_edge accept_edge pool_edge finish_edge sec_start_to_pool',edges),('checks','scenario mode N net_per_iteration CSR_per_iteration alloc_service start_to_pool accept_to_pool alloc_freeze free_service reused fifo_hits',out)]:
 with open(name+'.csv','w',newline='') as f:
  writer=csv.writer(f);writer.writerow(head.split());writer.writerows(rows)
