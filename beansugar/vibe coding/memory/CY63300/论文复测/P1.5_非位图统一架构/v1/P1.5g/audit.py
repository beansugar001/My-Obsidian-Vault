from pathlib import Path as P
import os,statistics as st,csv,re,collections
os.chdir(P(__file__).parent)
def read(f):return list(csv.reader(f.open()))[1:]
names=['空闲池','隔离后重用','近满','正常释放','重复释放','LDMeta命中','LDMeta未命中','受检读写命中','受检读写未命中','越界/UAF检测']
paper=[11.2,9.3,18.5,9.8,7.5,2,5.2,2.1,5.1,9.6]
hist={r[0]:float(r[3]) for r in read(P('history.csv'))[::-1]}
base=[hist.get(i) for i in 'Bnew BASEwarmPair Bnear Bfreefix - - - BASELWhit BASELWpaper -'.split()]
rows=[];raw=[];tab=[]
for a in 'ABC':
 V=[[] for _ in names]
 for d in sorted(P(a).glob('*/data_*')):
  if not (d/'run.txt').exists():continue
  s=(d/'run.txt').read_text(errors='replace')
  assert 'PREFIX_OK' in s and 'Fatal:' not in s,d
  k=d.name[5:];dec=read(d/'decode.csv');v=[]
  if k.startswith('SEHTAG'):
   for z,l in zip(read(d/'event.csv'),dec,strict=True):
    kind,x,t,y,csr,h=map(int,z)
    assert int(l[0])+1==int(l[1])==x and y-x==csr
    if kind==2:continue
    if kind==1:assert h==8;i=1
    else:
     if 'paper' in k and h:continue
     assert h==int('paper' not in k)
     i=(5 if 'LD' in k else 7)+1-h
    v.append((y-x+2,t-x,csr))
   assert len(dec)==(4096 if i==1 else 2048)
  elif k.startswith('S'):
   i={'Snear':2,'Snew':0,'Sfree2':3}[k]
   for j,z in enumerate(read(d/'finite.csv')):
    q,b,m,di,x,t,y,csr,sel=map(int,z)
    assert q==j and di+1==x and x<=sel<=t<y and y-x==csr
    v.append((y-di+1,sel-x,csr))
  else:
   i=4 if k=='df' else 9
   for j,(z,l) in enumerate(zip(re.findall('^RETURN (.*)',s,re.M),dec,strict=True)):
    n,x,t,f,e,u,y,csr=map(int,z.split())
    assert n==1001+j and int(l[0])+1==x==int(l[1]) and x<=t<f<e<u<y
    v.append((t-x+2,t-x,csr))
  assert len(v)==2048 or i in [6,8] and len(v)>0
  V[i]+=v;raw.append([a,k,len(v),str(dict(collections.Counter(v)))])
 for i,v in enumerate(V):
  if not v:continue
  x,t,c=map(st.mean,zip(*v));b=base[i];p=paper[i]
  rows.append([a,names[i],len(v),p,x,100*(x/p-1),b,x-b if b!=None else None,t,c])
  if i==0:print(a,x,t,c)
 tab.append(V)
for path,col,r in [('detail','arch case samples distribution',raw),('compare','arch scenario N paper actual delta_pct historical_BASE cross_version_extra edge_delta csr',rows)]:
 with open(path+'.csv','w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(col.split());w.writerows(r)
print(len(raw),len(rows))
if len(raw)==45:
 lines=['|场景|论文|历史BASE|A|B|C|','|---|---:|---:|---:|---:|---:|']
 for i,p in enumerate(paper):
  xs=[st.mean(z[0] for z in v[i]) for v in tab]
  lines.append('|'+names[i]+'|'+str(p)+'|'+str(base[i] or '—')+'|'+''.join(f'{x:.3f} ({(x/p-1):+.1%})|' for x in xs))
 P('table.md').write_text('\n'.join(lines),encoding='utf8')
