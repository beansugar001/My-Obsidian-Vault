from pathlib import Path as P
s=P('d4src/TIV_D3/engine/dispatch.py').read_text(encoding='utf8').replace('IV_D3','IV_D4').replace('m,i,n,w):','m,i,n,w,kind):').replace("['D3','TB'","['ATTR','D3','TB'")
s=s[:s.index(' if i==0:check')]+''' check(q['pre']==q['sec0'] and q['empty_wait']==0 and q['frozen']==q['alloc_wait']+q['free_wait']+q['refill_wait']-q['overlap'],q)
 t=0 if kind=='solo' else n
 if kind=='cold':w=0
 if i==0:check(q['sink']==w+t,q)
 if i==1:check(q['sink']==36*(w+t//9)+sum(range(t%9)),q)
 if i in (2,3):
  b=9 if i==3 else 1;v=0
  for j in range((w*b+t)%(2*b)):v^=0x20000000+64*(j%b)
  check(q['sink']==v,q)
 if kind=='ctrl':
  check(not any(q[z] for z in 'heap hits misses fills stalls alloc free checked meta'.split()),q)
  if i==4:check(q['sink']==(0x20000000 if n%2 else 0),q)
  return q
 if i==4:
  check(q['sink']==(0 if kind=='solo' else q['xorptr'] if m!='BASE' else (0x20000000 if n%2 else 0)),q)
  if m!='BASE':check(q['alloc']==q['free']==n,q)
 elif m!='BASE':
  check(q['meta' if i in (2,3) else 'checked']==n,q)
  miss=1 if kind=='cold' else n if i in (1,3,7) else 0
  check(q['misses']==q['fills']==miss and q['hits']==n-miss and (not miss or q['refill_wait']>0),q)
 else:check(q['heap']==n,q)
'''+s[s.index(' return q\ndef execute'):]
s=s.replace('for i,name in cases.items():',"""for i,name,kind in [(i,z,v) for i,z in cases.items() for v in (['cold'] if stage=='selftest' and i==2 else ['C'] if stage=='selftest' else ['C','ctrl','solo'])]:""").replace("and i==1)","and i in (1,2))").replace(',i,n,w)',',i,n,w,kind)').replace('stage=stage,mode','kind=kind,stage=stage,mode').replace('0 if i==4 else w','0 if i==4 or kind=="cold" else w').replace('3 if stage==','4 if stage==').replace('13*R','39*R')
s=s[:s.index(' rows=[]')]+''' paired=[];rows=[]
 for m,name in dict.fromkeys((v['mode'],v['scenario']) for v in entries):
  g={(v['trial'],v['kind']):v for v in entries if v['mode']==m and v['scenario']==name}
  for r in range(1,R+1):
   c,h,l=[g[r,v] for v in ('C','ctrl','solo')]
   for scope,t,sub in [('C',c,0),('matched',c,h['net']),('solo',l,0)]:
    paired.append(dict(mode=m,scenario=name,trial=r,scope=scope,N=n,unit=t['unit'],cost=(t['net']-sub)/n,security=t['security'],alloc_wait=t['alloc_wait']/n,free_wait=t['free_wait']/n,refill_wait=t['refill_wait']/n,log=t['log'],control=h['log'] if scope=='matched' else ''))
  for scope in ('C','matched','solo'):
   z=[t for t in paired if (t['mode'],t['scenario'],t['scope'])==(m,name,scope)]
   v=[t['cost'] for t in z]
   rows.append(dict(mode=m,scenario=name,scope=scope,N=n,rounds=R,mean=statistics.mean(v),sd=statistics.stdev(v) if R>1 else 'NA',security=statistics.mean(t['security'] for t in z) if m!='BASE' else 'NA',unit=z[0]['unit']))
 save(root/'three_metrics.csv',paired)
'''+s[s.index(" save(root/'summary"):]
i=s.index('  def avg');j=s.index(" save(root/'table",i)
s=s[:i]+"  for scope in ('C','matched','solo'):\n"+''.join(' '+l for l in s[i:j].replace("in keys and","in keys and z['scope']==scope and").replace("{'Operation","{'scope':scope,'Operation").splitlines(True))+s[j:]
s=s.replace('enumerate(table)','enumerate(table[::3])').replace("scope='C loop'","scope='C/matched/solo'")
P('TIV_D4/engine/dispatch.py').write_text(s,encoding='utf8')

