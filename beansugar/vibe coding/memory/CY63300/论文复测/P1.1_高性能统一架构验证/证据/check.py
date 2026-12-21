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

import sys
partial='--partial' in sys.argv
tags=['M4','M16','M32','BM16']
detail=[];xc=[];xx=[];fail=[];ledger=[]
def eq(f,key):
 b=hashlib.sha256(f.read_bytes()).hexdigest()
 assert sig.setdefault(key,b)==b,f
def checkrtl(d):
 for f in P('engine/rtl').glob('*.*'):
  if f.is_file():eq(f,('rtl',f.name));eq(d/'rtl'/f.name,('rtl',f.name))
checkrtl(P('src'))
def diff(r,k,x,y):return compare('IV',tag,r,k,x,y)
def ivrow(name,ref,b,y,stall,csr,n,inside=None):
 vals4=[b,y,y-b if b!=None else None,stall]
 for m,x,v in zip(['BASE','SEHTAG','Extra','Sec.stalls'],ref,vals4):
  if x!=None:diff(name,m,x,v)
 detail.append([tag,name,n,*vals4,csr,inside])
def ex(r):return avg(col(r,'finish'))-avg(col(r,'start'))+1
def loop(p,l):
 assert (p/(l+'.ok')).exists(),(p,l)
 t=(p/(l+'.log')).read_text(errors='ignore')
 z={a:int(b) for a,b in re.findall(r'(\w+)=(\d+)', '\n'.join(s for s in t.splitlines() if s.startswith(('D3 ','TB ','D6 ','WIN '))))}
 assert z['gross']-z['empty']==z['net'] and z['delta']==z['frozen']==z['stalls'] and z['empty_tb']==z['empty'] and z['n']==1024 and z['ok']==1 and not z['faults']
 return z
for tag in tags:
 w=int(tag.lstrip('BM'))
 for cap in [256,64,128,512]:
  pref=tag+('_'+str(cap) if cap!=256 else '')
  for k in (['X','ring','fill'] if cap==256 else [])+['random','pid']:
   p=P(pref+'_'+k)
   if partial and not (p/'DONE').exists():continue
   assert (p/'DONE').exists() and 'PASS ' in (p/'console.log').read_text(errors='ignore'),p
   for file in ['fw.hex','trace.hex','masks.hex']:
    if (p/file).exists():eq(p/file,(cap if k!='pid' else 0,k,file))
   defs=(p/'all.v').read_text()
   for var,v in [('POL',3),('HAT_MATCH_WIDTH',w),('HAT_MATCH_MODE',1),('HAT_ALLOC_MODE',3 if tag=='BM16' else 1),('HAT_PARALLEL_WIDTH',w),('HAT_ENTRIES',cap)]:assert f'define {var} {v}\n' in defs,(p,var)
   o=read(p/'ops.csv');e=read(p/'events.csv');c=read(p/'checks.csv')
   for a in e:
    assert int(a['EX'])-1==int(a['freeze'])==int(a['csr_delta'])==int(a['finish'])-int(a['start'])
    assert int(a['start'])<=int(a['accept'])<=int(a['select_edge'])<=int(a['finish']) and int(a['pre_freeze'])==int(a['select_edge'])-int(a['start'])
   assert all(int(a['delta'])==int(a['finish'])-int(a['start'])+1 for a in o)
   audit.append([p,len(o),len(e),len(c),sum(col(e,'freeze')),sum(col(e,'bus_overlap'))])
   if k in ('X','ring'):
    assert len(o)==(320 if k=='X' else 136)
    assert len(c)==(320 if k=='X' else 73)
    for a in c:assert a['write']=='0' and a['before']==a['after'] and int(a['reason'])==(9 if int(a['id'])<9 else 12)
    for j,(case,ref) in enumerate(zip(['Free A0-A7','Free A8','First reuse'],[[9.6,10,11],[11.2,12,13],[8.4,9,10]])):
     v=vals([a for a in o if max(0,int(a['id'])-7)==j]) if k=='X' else vals([o[:8],o[8::2],o[9::2]][j])
     xc.append([tag,k,case if k=='X' else ['initial 8','full release','reuse'][j],len(v),*stat(v)])
     if k=='X':
      for m,x,y in zip(['Avg','P99','Max'],ref,stat(v)):compare('X',tag,case,m,x,y)
   if k in ('fill','random'):
    assert len(o)==(256 if k=='fill' else 512)
    for a in o:
     slot=(int(a['addr'],16)-0x20000000)//16
     assert int(a['delta'])==8+(0 if tag=='BM16' else slot//w),(p,a)
    if k=='random':
     rr=vals(o)
     for a,s in zip(o,(p/'masks.hex').read_text().splitlines(),strict=True):
      n=int(s,16);slot=(n^(n+1)).bit_length()-1
      assert int(a['addr'],16)==0x20000000+16*slot
    else:print(tag,'fill253',vals(o)[253])
   if k=='pid':
    bad=P(pref+'_query')
    assert 'FAIL' in (bad/'console.log').read_text(errors='ignore') and (bad/'trace.hex').read_bytes()==(p/'trace.hex').read_bytes()
    fail.append([bad,'integer address: query assertion',p])
    assert len(o)==2048 and all(int(a['delta'])==(1 if int(a['hit']) else 4) for a in o)
    ref={64:[3.8,10,10.8,12.4,15.6],128:[4,10.1,11,13,17.8],256:[4.2,10.3,11.4,14,20.6],512:[4.5,10.7,12.2,15.8,24.9]}[cap]
    costs=[avg(vals(o))]+[avg(rr[i:i+128]) for i in range(0,512,128)]
    xx.append([tag,cap,sum(col(o,'hit')),*costs])
    for m,x,y in zip(['Lookup','50%','75%','90%','99%'],ref,costs):compare('XII',tag,cap,m,x,y)
 p=P('IV_'+tag);b=P('IV_BASE');f=P('FAULT_'+tag)
 if partial and not (p/'LDmiss.ok').exists():continue
 for d in [p,f]:
  if partial and not d.exists():continue
  checkrtl(d)
  cfg=(d/'config.txt').read_text().split()
  for v in ['POL=3','HAT_MATCH_MODE=1','HAT_MATCH_WIDTH='+str(w),'HAT_PARALLEL_WIDTH='+str(w),'HAT_ALLOC_MODE='+str(3 if tag=='BM16' else 1)]:assert v in cfg,(d,v)
 for l in ['pair','warmPair','near245','LWhit','LWpaper','SWhit','SWpaper','LDhit','LDmiss']:
  z=loop(p,l);base=loop(b,l)['net']/1024 if l[:2]!='LD' else None
  eq(next(p.glob('SEHTAG'+('LDMetahit' if l=='LDhit' else 'LDpaper' if l=='LDmiss' else l)+'_C.hex')),('iv',l))
  loops.append([tag,l,z['net']/1024,base,z['net']/1024-base if base else '',z['stalls']/1024,z['hits'],z['misses']])
  if l in ['pair','warmPair','near245']:
   a=read(p/(l+'.csv'));br=read(b/(l+'.csv'))
   assert len(a)==len(br)==2048 and col(a,'kind')==col(br,'kind')==[1,2]*1024
   assert sum(col(a,'csr'))==z['stalls'] and all(int(r['freeze'])==int(r['csr'])==int(r['finish'])-int(r['start']) and int(r['start'])<=int(r['accept'])<=int(r['decision'])<=int(r['finish']) for r in a)
   assert sum(col(a[::2],'reuse'))==(1015 if l=='pair' else 1024)
   assert set(col(a[::2],'live'))=={245 if l=='near245' else 0}
   for j in [0,1]:
    ar=a[j::2];bb=br[j::2]
    ledger.append([tag,l,j,ex(bb),ex(ar),avg(col(ar,'decision'))-avg(col(ar,'start')),avg(col(ar,'csr'))])
    if l!='pair' and j:continue
    ids=[i for i,r in enumerate(ar) if l!='pair' or (int(r['q'])<8 if j else r['reuse']=='0')]
    g=[ar[i] for i in ids]
    assert len(g)==(8 if j else 9 if l=='pair' else 1024)
    name,ref=('normal',[5.4,9.8,4.4,3.2]) if j else {'pair':('free-pool',[7,11.2,4.2,3]),'warmPair':('reuse',[6.5,9.3,2.8,2]),'near245':('near-full',[7.1,18.5,11.4,10.2])}[l]
    ivrow(name,ref,ex([bb[i] for i in ids]),ex(g),avg(col(g,'decision'))-avg(col(g,'start')),avg(col(g,'csr')),len(g),avg(col(g,'decision'))-avg(col(g,'accept')))

 for scenario,code,ref in [('df',8,7.5),('bounds_read',10,9.6),('bounds_write',10,9.6),('uaf_read',9,9.6),('uaf_write',9,9.6)]:
  log=(f/(scenario+'.log')).read_text(errors='ignore')
  ev=[tuple(map(int,r)) for r in re.findall(r'EVENT n=\s*(\d+) request=\s*(\d+) detect=\s*(\d+) handler=\s*(\d+)',log)]
  assert len(ev)==1024 and [r[0] for r in ev]==list(range(1000,2024))
  z={a:int(v) for a,v in re.findall(r'(\w+)=\s*(\d+)',next(r for r in log.splitlines() if r.startswith('VERIFIED')))}
  assert z['code']==code and z['flags']==2024 and z['whole']==z['wait']+z['response']==sum(r[3]-r[1] for r in ev) and z['wait']==sum(r[2]-r[1] for r in ev)
  ivrow(scenario,[None,ref,None,2.5 if code==8 else 3.7],None,1+z['wait']/1024,z['wait']/1024,z['csr']/1024,1024)
 if partial and not (P('win')/p/'LDmiss.ok').exists():continue
 checkrtl(P('win')/p)
 for name,ls,ref in [('LDhit',['LDhit'],[None,2,None,.1]),('LDmiss',['LDmiss'],[None,5.2,None,3.2]),('CheckedHit',['LWhit','SWhit'],[2,2.1,.1,.1]),('CheckedMiss',['LWpaper','SWpaper'],[2,5.1,3.1,3])]:
  vs=[];bs=[];cs=[]
  for l in ls:
   for d in ([P('win')/p,P('basewin')/b] if len(ls)==2 else [P('win')/p]):
    rows=read(d/(l+'_span.csv'))
    assert len(rows)==1024,(d,l,len(rows))
    assert loop(d,l)['net']==loop(P(d.name),l)['net']
    for r in rows:
     dur=int(r['allow'])-int(r['start'])+1
     assert int(r['next'])>int(r['allow'])
     if d.name=='IV_BASE':bs.append(dur)
     else:
      vs.append(dur);cs.append(int(r['csr']))
      assert int(r['csr'])==dur-1
  ivrow(name,ref,avg(bs) if bs else None,avg(vs),avg(cs),avg(cs),len(cs))
for n,h,r in [('IV','tag scenario n BASE EX Extra Sec_to_decision CSR internal',detail),('X','tag group phase n avg p99 max',xc),('XII','tag cap hits lookup occ50 occ75 occ90 occ99',xx),('audit','run ops events checks freeze overlap',audit),('failure','run cause replacement',fail),('loops','tag case net base extra stalls hits misses',loops),('ledger','tag case free BASE EX pre CSR',ledger),('compare','table tag case metric paper measured diff percent status',results)]:
 write(n,h,r)
print('audit',len(audit),len(loops),len(detail),len(xx),len(fail))
for tag in tags:
 for t in ['IV','X','XII']:
  rows=[a for a in results if a[:2]==[t,tag] and a[2] not in ('uaf_write','uaf_read','bounds_write')]
  print(tag,t,len(rows),[(a[2],a[3]) for a in rows if a[-1]=='通过'])
if not partial:assert (len(audit),len(loops),len(detail),len(xx),len(fail))==(44,36,52,16,16)

edges=[]
for q in ['BASE','M16']:
 d=P('probe/IV_'+q)
 for a in sorted(d.glob('*_edges.csv')):
  l=a.name.split('_')[0]
  if partial and not (d/(l+'.ok')).exists():continue
  rr=read(a);assert loop(d,l)['net']==loop(P(d.name),l)['net']
  assert len(rr)==(2048 if l in ('pair','warmPair','near245') else 1024),(q,l,len(rr))
  valid=[r for r in rr if int(r['id'])>=0]
  edges.append([q,l,len(rr),len(valid),avg(int(r['done'])-int(r['ex'])+1 for r in rr),avg(int(r['done'])-int(r['id'])+1 for r in valid) if valid else ''])
write('ID_EX','tag case n paired EX ID_through_EX',edges)
if not partial:assert len(edges)==16
for tag in tags:
 for tab in ['IV','X','XII']:
  with P(f'{tab}_{tag}.md').open('w',encoding='utf8') as h:
   names,labels={'IV':(['BASE','SEHTAG','Extra','Sec.stalls'],['free-pool','reuse','near-full','normal','df','LDhit','LDmiss','CheckedHit','CheckedMiss','bounds_read']),'X':(['Avg','P99','Max'],['Free A0-A7','Free A8','First reuse']),'XII':(['Lookup','50%','75%','90%','99%'],[64,128,256,512])}[tab]
   print('# Table',tab,tag,'\n\n单位为周期。每格依次为论文 / 本次（偏差）。红色表示绝对偏差超过 5%。IV 为事件窗口对照，异常截至检出。bounds_read 代表四类读写子项，明细见 IV.csv。',file=h)
   print('\n|场景|'+'|'.join(names)+'|\n|'+'---|'*(len(names)+1),file=h)
   for r in labels:
    cells=[]
    for m in names:
     s='—'
     for e in results:
      if e[:4]==[tab,tag,r,m]:
       s=f'{e[4]:g} / {e[5]:.2f}（{e[7]:+.2f}%）'
       if e[-1]!='通过':s=f'<span style="color:#b3261e">{s}</span>'
     cells.append(s)
    print('|'+str(r if r!='bounds_read' else 'Bounds/UAF')+'|'+'|'.join(cells)+'|',file=h)

if not partial:
 for name in tags:
  for c in [256,64,128,512]:
   pref=name if c==256 else name+'_'+str(c)
   bad=P(pref+'_query')
   assert 'FAIL                            query' in (bad/'console.log').read_text(errors='ignore')
   assert (P(pref+'_pid')/'snapshot.sha256').read_bytes()==(bad/'snapshot.sha256').read_bytes()
  assert len(set(tuple(a[4:8]) for a in detail if a[0]==name and a[1].startswith(('bounds','uaf'))))==1
  for l in ['warmPair','near245','pair']:
   group=read(P('IV_'+name)/(l+'.csv'))
   assert all(int(a['accept'])-int(a['start'])==3 and int(a['finish'])-int(a['decision'])==2 for a in group)
 for q in ['BASE','M16']:
  for f in P('probe/IV_'+q).glob('*_edges.csv'):
   case=f.name.split('_')[0]
   if case in ['near245','pair','warmPair']:continue
   alt=read((P('basewin') if q=='BASE' else P('win'))/('IV_'+q)/(case+'_span.csv'))
   for x,y in zip(read(f),alt,strict=True):
    assert x['pc']==y['pc'] and x['ex']==y['start'] and x['done']==y['allow'] and int(x['id'])>=0,(q,case,x,y)
 print('PASS: common RTL, matching snapshots, grants and ID/EX edges verified')

