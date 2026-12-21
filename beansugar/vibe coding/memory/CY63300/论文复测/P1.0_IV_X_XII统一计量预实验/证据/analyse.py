from pathlib import Path as P
import csv,re,math,statistics as st,hashlib
avg=st.mean
def read(p):
 return list(csv.DictReader(p.open()))
def write(n,head,rows):
 with open(n+'.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(head.split());w.writerows(rows)
def col(rs,k):return [int(t[k]) for t in rs]
def vals(rs):return col(rs,'delta')
def stat(v):return [avg(v),sorted(v)[math.ceil(len(v)*.99)-1],max(v)]
results=[];audit=[];iv=[];loops=[];sig={}
def compare(t,tag,r,key,x,y):
 results.append([t,tag,r,key,x,y,y-x,(y/x-1)*100,'通过' if abs(y-x)<=.05*x+1e-10 else '超差'])
for tag in ['W4','W16','W32','B16','W8','W1']:
 for cap in ([256,64,128,512] if tag not in ('W8','W1') else [256]):
  pref=tag+('_'+str(cap) if cap!=256 else '')
  for k in (['X','ring','fill'] if cap==256 else [])+['random','query']:
   p=P(pref+'_'+k)
   assert (p/'DONE').exists() and 'PASS ' in (p/'console.log').read_text(errors='ignore'),p
   for file in ['fw.hex','trace.hex','masks.hex']:
    if (p/file).exists():
     b=(p/file).read_bytes()
     assert b==sig.setdefault((cap if k!='query' else 0,k,file),b),p
   o=read(p/'ops.csv');e=read(p/'events.csv');c=read(p/'checks.csv')
   for a in e:
    assert int(a['EX'])-1==int(a['freeze'])==int(a['csr_delta'])==int(a['finish'])-int(a['start'])
    assert int(a['start'])<=int(a['accept'])<=int(a['select_edge'])<=int(a['finish'])
   assert all(int(a['delta'])==int(a['finish'])-int(a['start'])+1 for a in o)
   audit.append([p,len(o),len(e),len(c),sum(col(e,'freeze')),sum(col(e,'bus_overlap'))])
   if k in ('X','ring'):
    assert len(o)==(320 if k=='X' else 136)
    assert len(c)==(320 if k=='X' else 73)
    for a in c:
     assert a['write']=='0' and a['before']==a['after'] and int(a['reason'])==(9 if int(a['id'])<9 else 12)
    if k=='X':
     for j,(case,ref) in enumerate(zip(['Free A0-A7','Free A8','First reuse'],[[9.6,10,11],[11.2,12,13],[8.4,9,10]])):
      v=vals([a for a in o if max(0,int(a['id'])-7)==j])
      for m,x,y in zip(['Avg','P99','Max'],ref,stat(v)):compare('X',tag,case,m,x,y)
    else: print(tag,'ring',stat(vals(o[8::2])),stat(vals(o[9::2])))
   if k=='fill':assert len(o)==256;print(tag,'fill253',vals(o)[253])
   if k=='random':
    assert len(o)==512
    rr=vals(o)
   if k=='query':
    assert len(o)==2048 and all(int(a['delta'])==(1 if int(a['hit']) else 4) for a in o)
    ref={64:[3.8,10,10.8,12.4,15.6],128:[4,10.1,11,13,17.8],256:[4.2,10.3,11.4,14,20.6],512:[4.5,10.7,12.2,15.8,24.9]}[cap]
    for m,x,y in zip(['Lookup','50%','75%','90%','99%'],ref,[avg(vals(o))]+[avg(rr[i:i+128]) for i in range(0,512,128)]):compare('XII',tag,cap,m,x,y)
write('audit','run ops events checks frozen bus_overlap',audit)
base={}
for tag in ['BASE','W4','W8','W16','W32','B16','S','M16','M32']:
 p=P('IV_'+tag)
 for l in ['pair','warmPair','near245']+(['LWhit','LWpaper','SWhit','SWpaper']+(['LDhit','LDmiss'] if tag=='W4' else []) if tag in ['W4','BASE'] else []):
  assert (p/(l+'.ok')).exists(),(p,l)
  t=(p/(l+'.log')).read_text(errors='ignore')
  z={a:int(b) for a,b in re.findall(r'(\w+)=(\d+)', '\n'.join(s for s in t.splitlines() if s.startswith(('D3 ','TB ','D6 ','WIN '))))}
  assert z['gross']-z['empty']==z['net'] and z['delta']==z['frozen']==z['stalls'] and z['empty_tb']==z['empty']
  net=z['net']/1024
  if tag=='BASE':base[l]=net
  loops.append([tag,l,net,base.get(l,''),net-base[l] if l in base else '',z['stalls']/1024,z['hits'],z['misses'],z['memspan']/1024 if z['memops'] else ''])
  if tag=='BASE':continue
  if l in ('pair','warmPair','near245'):
   rows=read(p/(l+'.csv'))
   assert len(rows)==2048 and sum(col(rows,'csr'))==z['stalls']
   assert all(int(a['decision'])>=int(a['accept']) and int(a['decision'])<=int(a['finish']) and int(a['finish'])-int(a['start'])==int(a['csr'])==int(a['freeze']) for a in rows)
   for j,name in enumerate(['alloc','free']):
    r=rows[j::2];assert set(col(r,'kind'))=={j+1}
    groups=[(name,r)]
    if l=='pair':groups+=[('normal' if j else 'fresh',[a for a in r if int(a['q'])<8] if j else [a for a in r if not int(a['reuse'])])]
    for key,g in groups:
     svc=avg(col(g,'freeze'))+1;pre=avg(col(g,'decision'))-avg(col(g,'start'))
     iv.append([tag,l,key,len(g),svc,pre,avg(col(g,'decision'))-avg(col(g,'accept')),svc-1])
     ref={('pair','fresh'):11.2,('pair','normal'):9.8,('warmPair','alloc'):9.3,('near245','alloc'):18.5}.get((l,key))
     if ref:compare('IV',tag,l,key,ref,svc)
write('IV_events','tag case op n EX request_to_decision accept_to_decision CSR',iv)
write('IV_loops','tag case net BASE Extra stalls hits misses memspan',loops)
write('compare','table tag case metric paper measured diff pct status',results)
for t in ['IV','X','XII']:
 for tag in dict.fromkeys(a[1] for a in results if a[0]==t):
  s=[a for a in results if a[:2]==[t,tag]]
  print(t,tag,sum(a[-1]=='通过' for a in s),[round(a[5],3) for a in s])

for tag in ['W4','W8','W16','W32','W1','B16']:
 for cap in ([256] if tag in ['W8','W1'] else [64,128,256,512]):
  pref=tag+('_'+str(cap) if cap!=256 else '')
  p=P(pref+'_random')
  for a,s in zip(read(p/'ops.csv'),(p/'masks.hex').read_text().splitlines(),strict=True):
   n=int(s,16);slot=(n^(n+1)).bit_length()-1
   assert int(a['addr'],16)==0x20000000+16*slot and int(a['delta'])==8+(0 if tag=='B16' else slot//int(tag[1:])),(p,a,slot)
  q=read(P(pref+'_query/ops.csv'));assert sum(col(q,'hit'))==277
for n in ['16','32']:
 for l in ['near245','warmPair','pair']:
  a,b=[P('IV_'+x+n) for x in ['M','W']]
  assert next(a.glob('SEHTAG'+l+'_C.hex')).read_bytes()==next(b.glob('SEHTAG'+l+'_C.hex')).read_bytes()
  assert col(read(a/(l+'.csv')),'freeze')[::2]==col(read(b/(l+'.csv')),'freeze')[::2]
print('validated',len(audit),len(loops))
