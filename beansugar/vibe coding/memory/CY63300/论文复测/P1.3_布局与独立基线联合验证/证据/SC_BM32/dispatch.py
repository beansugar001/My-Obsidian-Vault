from build import *
import hashlib,json,zipfile,csv,time,traceback,re,statistics,platform,msvcrt
e=P(__file__).resolve().parent
a=e.parent
os.chdir(a)
ret=a/'RETURN';ret.mkdir(exist_ok=True)
lock=open(ret/'lock','ab');msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
stamp=str(time.time_ns())
action=sys.argv[1]
backend=sys.argv[2] if len(sys.argv)>2 else 'icarus'
x=backend=='xsim'
audit=action=='audit'
tag='AUDIT' if audit else 'FORMAL'
work=a/'results'/backend/tag
work.mkdir(parents=True,exist_ok=True)
trace=work/(stamp+'.txt')
def say(s):
 print(s,flush=True)
 with trace.open('a',encoding='utf8') as f:print(time.strftime('%Y-%m-%d %H:%M:%S'),s,file=f)
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def save(p,rows):
 t=P(str(p)+'.tmp')
 with t.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 t.replace(p)
def check(test,msg):
 if not test:raise ValueError(msg)
def pack(state):
 z=ret/f'RETURN_IV_D8_{backend}_{state}_{stamp}.zip'
 tmp=z.with_suffix('.tmp')
 with zipfile.ZipFile(tmp,'w',8) as w:
  w.writestr('status.txt',state+' | '+backend+' | review required')
  for base in [work,e,a/'docs']:
   for p in base.rglob('*'):
    if p.is_file() and not set(p.parts).intersection({'xsim.dir','__pycache__','.Xil'}) and p.suffix not in ['.sim','.wdb','.pb','.tmp']:w.write(p,p.relative_to(a))
  for p in [a/'seal.json',a/'00_README.md',a/'manifest.csv']:w.write(p,p.name)
 with zipfile.ZipFile(tmp) as w:check(not w.testzip(),'CRC')
 tmp.rename(z);say('SEND '+str(z))
def parse(log,m,i,n,w,kind):
 txt=P(log).read_text(errors='replace')
 q={}
 for key in ['FIFO8','D6','WIN','ATTR','D3','TB','CHECK']:
  lines=[l for l in txt.splitlines() if l.startswith(key+' ')]
  check(len(lines)==1,log)
  q.update({k:int(v) for k,v in re.findall(r'(\w+)=(\S+)',lines[0])})
 check(q['ok']==1 and q['n']==n and q['faults']==0 and q['empty']==q['empty_tb']>0 and q['gross']-q['empty']==q['net'] and q['sec_begin']==q['sec0'] and q['stalls']==q['delta']==q['frozen'],q)
 check(q['pre']==q['sec0'] and q['empty_wait']==0 and q['frozen']==q['alloc_wait']+q['free_wait']+q['refill_wait']-q['overlap'],q)
 if m=='BASE' and i in (4,8,9,13,14) and kind=='C':check(q['bn']==q['fn']==n and q['heap']==2*n and q['ba']>0 and q['bf']>0,q)
 if m!='BASE':
  check(q['hit8']+q['miss8']==q['req5'],q)
  if m in ('F1','F8'):
   check(q['hit8']==q['used5'] and q['push8']==q['freefull5'] and not q['skip8'],q)
  else:check(q['hit8']==q['push8']==q['max8']==0,q)
  check(q["pred7"]==q["slot5"],q)
  check(q['memops']==q['access5']==q['pidpass'] and not q['oidmiss'] and q['memspan']==q['memops']+q['refill_wait'],q)
  check(q['nslot']==q['first5'] and q['ordered']==q['used5'] and q['nsum']==q['firstsum5'],q)
  if i==13:check(q['near253']==1 and q['nslot']==1,q)
  if i==4 and kind!='ctrl':check(q['norm6']==8 and q['nslot']==9,q)
 orig=i
 i={14:4,13:4,8:4,9:4,10:1,11:3,12:7}.get(i,i)
 if m!='BASE':
  check(q['req5']==q['alloc']==q['first5']+q['used5']==q['src32ok5']+q['src32other5'] and q['free5']==q['free'],q)
  check(q['all5']==q['alloc_wait'] and q['before5']==q['pool5']+q['acc5'] and q['atpool5']==q['before5']+q['req5'] and q['done5']==q['all5']+q['req5'] and q['ftotal5']==q['free_wait']+q['free5'],q)
  check(q['access5']==q['checked']+q['meta'] and q['accesswait5']==q['refill_wait'],q)
  if orig in (8,9,14) and kind!='ctrl':check(q['used5']==q['freefull5']==n and q['near5']==(n if orig in (9,14) else 0),q)
 t=0 if kind=='solo' else n
 if kind=='cold':w=0
 if i==0:check(q['sink']==w+t,q)
 if i==1:check(q['sink']==(36*w if orig==1 else 36*(w//9)+sum(range(9-w%9,9)))+36*(t//9)+sum(range(t%9)),q)
 if i in (2,3):
  b=9 if i==3 else 1;v=0
  for j in range(-(w if orig==11 else w*b)%(2*b)-2*b,t%(2*b)):v^=0x20000000+64*(j%b)
  check(q['sink']==v,q)
 if kind=='ctrl':
  check(not any(q[z] for z in 'heap hits misses fills stalls alloc free checked meta'.split()),q)
  if i==4:check(q['sink']==(0x20000000 if n%2 else 0),q)
  return q
 if i==4:
  check(q['sink']==(0 if kind=='solo' else q['xorptr'] if m!='BASE' else ((0x20000000+(73*64 if orig==14 else 245*64 if orig==9 else 253*64 if orig==13 else 0)) if n%2 else 0)),q)
  if m!='BASE':check(q['alloc']==q['free']==n,q)
 elif m!='BASE':
  check(q['meta' if i in (2,3) else 'checked']==n,q)
  miss=n if i in (1,3,7) else 0
  check(q['misses']==q['fills']==miss and q['hits']==n-miss and (not miss or q['refill_wait']>0),q)
 else:check(q['heap']==n,q)
 return q
def execute(stage,n,w,R,envkey):
 root=work/stage
 fresh=action!='resume' or stage=='selftest'
 if fresh and root.exists():root.rename(work/(stage+'_old_'+stamp))
 root.mkdir(exist_ok=True)
 entries=[];errors=[]
 for m in modes:
  sub=root/m;sub.mkdir(exist_ok=True)
  os.chdir(sub)
  for p in e.iterdir():
   if p.is_file():shutil.copy(p,sub)
   else:shutil.copytree(p,sub/p.name,dirs_exist_ok=True)
  design(m,x)
  if m in ('F1','F8') and stage=='selftest':
   opt='HAT_ALLOC_MODE='+str(int(m=='F8'))
   log=P('burst8.log')
   if log.exists():log.rename('burst_'+stamp+'.old')
   if x:
    P('burst8.f').write_text('-i rtl -d FREE8 -d '+opt+' burst8.v rtl/hat_core_param.v\n')
    run([shutil.which('xvlog.bat'),'-f','burst8.f'],log)
    run([shutil.which('xelab.bat'),'burst8','-s','BQ'],log)
    run([shutil.which('xsim.bat'),'BQ','-runall'],log)
   else:
    run(['iverilog','-g2012','-Irtl','-DFREE8','-D'+opt,'-s','burst8','-o','b.sim','burst8.v','rtl/hat_core_param.v'],log)
    run(['vvp','-n','b.sim'],log)
   check('BURST_PASS pops=32 full_skip=4' in log.read_text(errors='replace'),log)
   say('burst8 '+m+' PASS')

  if stage!='selftest':
   k=compile_c(m=='BASE',13,1,0,'C')
   check(sha(k+'.hex')==sha(a/'ROM_100k'/(k+'.hex')),k)
   log=P('diagnostic253.log')
   if log.exists():log.rename('diag253_'+stamp+'.old')
   sim(m,k,log,x)
   diag253=parse(log,m,13,1,0,'C')
   save(sub/'live253.csv',[dict(mode=m,scale='single diagnostic',**diag253)])
   say('DIAGNOSTIC live253 '+m+' PASS')
  for i,name,kind in [(i,z,v) for i,z in cases.items() for v in (['cold'] if stage=='selftest' and i==2 else ['C'] if stage=='selftest' else ['C','ctrl','solo'])]:
   if i==13:continue
   if (m=='BASE' and i in (2,3,11)) or (m in ('W4','W8') and i not in (4,8,9,14)):continue
   if stage=='selftest' and not ((m=='BASE' and i in (0,8)) or (m=='SEHTAG' and i in (1,2)) or (m in ('F1','F8') and i==8) or (m=='W8' and i==4) or (m=='SEHTAG' and i==8)):continue
   k=compile_c(m=='BASE',i,n,w,kind)
   rom=sha(k+'.hex')
   if stage=='full':check(sha(a/'ROM_100k'/(k+'.hex'))==rom,'Compiler output differs: '+k)
   for r in range(1,R+1):
    label=k+'_'+str(r).zfill(2)
    log=P(label+'.log');done=P(label+'.json')
    signature=[envkey,stage,m,i,n,w,r,rom]
    reuse=False
    if not fresh and done.exists() and log.exists():
     try:reuse=json.loads(done.read_text())==[signature,sha(log)]
     except ValueError:pass
    say(f'{stage} {m} {label}/{R} '+('REUSE' if reuse else 'RUN'))
    if backend=='xsim' and stage=='full' and action=='manual' and r==1:
     print('CWD:',sub,'ROM:',k+'.hex','sha256:',rom)
     if input('Enter RUN for 20 independent XSim launches of this group: ').strip()!='RUN':raise RuntimeError('operator paused; use RESUME')
    try:
     if not reuse:
      if log.exists():log.rename(label+'.old'+stamp)
      if stage=='selftest' and not x and m!='BASE':run(['vvp','-n',m+'.sim','+ROM='+k+'.hex','+TRACE','+LIMIT=50000'],log)
      elif x and i==8 and kind=='C' and r==1 and m in ('SEHTAG','F1','F8'):
       opts=m+'_'+k+'_wave.f'
       P(opts).write_text(m+' -testplusarg ROM='+k+'.hex -testplusarg LIMIT=300000000 -tclbatch wave.tcl\n')
       run([shutil.which('xsim.bat'),'-f',opts],log)
       check(P('allocation.vcd').stat().st_size>500,'missing VCD')
      else:sim(m,k,log,x)
     q=parse(log,m,i,n,w,kind)
     done.write_text(json.dumps([signature,sha(log)]))
     entries.append(dict(kind=kind,stage=stage,mode=m,scenario=name,trial=r,warmup=(0 if i==4 or kind=="cold" else w*(9 if i in (1,3,7) else 1)),unit='cyc/pair' if i in (4,8,9,14) else 'cyc/iteration',cost=q['net']/n,security=q['stalls']/n if m!='BASE' else 'NA',rom=rom,log=m+'/'+log.name,**q))
     save(root/'rounds.csv',entries)
    except Exception:
     errors.append(dict(mode=m,label=label,error=traceback.format_exc()))
     save(root/'errors.csv',errors)
     say(errors[-1]['error'])
     if stage=='selftest' or not audit:raise
 check(not errors and len(entries)==(8 if stage=='selftest' else 171*R),errors)
 if stage=='selftest':return
 paired=[];rows=[]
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
 windows=[]
 for t in entries:
  if t['mode']=='BASE' or t['kind']=='ctrl':continue
  a5=t['req5'];f5=t['free5']
  def ratio(key,count):return t[key]/count if count else 'NA'
  windows.append(dict(mode=t['mode'],scenario=t['scenario'],kind=t['kind'],trial=t['trial'],N=n,first=t['first5'],evicted_reuse=t['used5'],near=t['near5'],queue_full=t['freefull5'],start_to_accept=ratio('acc5',a5),accept_to_slot=ratio('slot5',a5),accept_to_pool=ratio('pool5',a5),request_to_pool=ratio('before5',a5),through_pool=ratio('atpool5',a5),post_pool=(t['all5']-t['atpool5'])/a5 if a5 else 'NA',alloc_service=ratio('done5',a5),free_service=ratio('ftotal5',f5),accept_to_match=ratio('fsum5',f5),accept_to_free_valid=ratio('fvalid5',f5),memory_stalls=ratio('accesswait5',t['access5']),csr_window=t['stalls']/n,from_reset=(t['pre']+t['delta'])/n,log=t['log']))
 save(root/'stall_windows.csv',windows)
 events=[]
 for t in entries:
  for line in (root/t['log']).read_text(errors='replace').splitlines():
   if line.startswith(('A5 ','F5 ','M5 ','B6 ')):
    events.append(dict(mode=t['mode'],scenario=t['scenario'],kind=t['kind'],trial=t['trial'],source=t['log'],event=line[:2],fields=line[3:]))
 save(root/'events.csv',events)
 diag=[]
 for m in ('SEHTAG','W4','W8','F1','F8'):
  for sc in ('pair','warmPair','near245','scatter'):
   for title,num,den in [('first-use','firstsum5','first5'),('first-service','firstsvc5','first5'),('reuse','reusesum5','used5'),('reuse-service','reusesvc5','used5'),('free-match','fsum5','free5'),('free-service','ftotal5','free5')]:
    subset=[v for v in entries if v['mode']==m and v['scenario']==sc and v['kind']=='C' and v[den]]
    vals=[v[num]/v[den] for v in subset]
    diag.append(dict(mode=m,scenario=sc,metric=title,count=sum(v[den] for v in subset),rounds=len(vals),mean=statistics.mean(vals) if vals else 'NA',sd=statistics.stdev(vals) if len(vals)>1 else 'NA'))
 save(root/'lifecycle.csv',diag)
 save(root/'summary.csv',rows)
 table=[]
 for j,name in enumerate(['halloc / free-pool','halloc / quarantine reuse','halloc / HAT near-full','hfree / normal','hfree / double-free','LDMeta / hit','LDMeta / miss','Checked load/store / hit','Checked load/store / miss','Bounds/UAF detection']):
  keys={5:['LDMetahit'],6:['LDpaper'],7:['LWhit','SWhit'],8:['LWpaper','SWpaper']}.get(j,[])
  for scope in ('C','matched','solo'):
   def avg(m,t):
    return statistics.mean(z[t] for z in rows if z['scenario'] in keys and z['scope']==scope and z['mode']==m) if keys else '未单测'
   b=avg('BASE','mean') if j not in (4,5,6,9) else 'N/A'
   s=avg('SEHTAG','mean')
   table.append({'scope':scope,'Operation / Scenario':name,'BASE':b,'SEHTAG':s,'Extra':s-b if j in (7,8) else b,'Sec. stalls':avg('SEHTAG','security')})
 for i5,t5 in enumerate(table):
  j=i5//3
  t5.update(service_cycles='NA',event_wait='NA',events=0,status='historical evidence required' if j in (4,9) else 'C/matched/solo' if j>=5 else 'paired total unavailable per instruction')
  if j<4 and t5['scope']=='C':
   sc,wait,serv=[('pair','first-use','first-service'),('warmPair','reuse','reuse-service'),('near245','reuse','reuse-service'),('warmPair','free-match','free-service')][j]
   def pick(key):return next(v for v in diag if v['mode']=='SEHTAG' and v['scenario']==sc and v['metric']==key)
   t5.update(service_cycles=pick(serv)['mean'],event_wait=pick(wait)['mean'],events=pick(wait)['count'],status=['first-use diagnostic only','evicted reuse','245 live + 8 queued','full queue release'][j])
  if j in (5,6,7,8):
   t5['events']=n*R*(2 if j>=7 else 1)
   t5['event_wait']=t5['Sec. stalls']
  for key,ref in [('SEHTAG',[11.2,9.3,18.5,9.8,7.5,2,5.2,2.1,5.1,9.6][j]),('Sec. stalls',[3,2,10.2,3.2,2.5,.1,3.2,.1,3,3.7][j])]:
   t5['paper_'+key]=ref
   t5['pct_'+key]=100*(t5[key]-ref)/ref if isinstance(t5[key],(int,float)) else 'NA'
 def avg6(m,sc,num,den):
  g=[v for v in entries if (v['mode'],v['scenario'],v['kind'])==(m,sc,'C')]
  check(len(g)==R and all(v[den]>0 for v in g),sc)
  return statistics.mean(v[num]/v[den] for v in g)
 for j,sc in enumerate(('pair','warmPair','near245','pair')):
  row=table[3*j]
  if j==3:row.update(service_cycles=avg6('SEHTAG',sc,'normsvc','norm6'),event_wait=avg6('SEHTAG',sc,'normwait','norm6'),events=8*R,status='first 8 nonfull releases per round, diagnostic')
  if j==0:row.update(status='new HAT entries, diagnostic',event_wait=avg6('SEHTAG',sc,'nsum','nslot'))
  base=avg6('BASE',sc,'bf' if j==3 else 'ba','fn' if j==3 else 'bn')
  row['BASE']=base
  row['SEHTAG']=row['service_cycles']
  row['Extra']=row['service_cycles']-base
  row['Sec. stalls']=row['event_wait']
  row['status']+=' | event proxies only, not C net'
  for key in ['SEHTAG','Sec. stalls']:row['pct_'+key]=100*(row[key]/row['paper_'+key]-1)
 for j,t in enumerate(table):
  idx=j//3
  t['source']='D8 control' if idx not in (4,9) else 'historical evidence separate'
  t['paper_BASE']=[7,6.5,7.1,5.4,'NA','NA','NA',2,2,'NA'][idx]
  t['paper_Extra']=[4.2,2.8,11.4,4.4,'NA','NA','NA',.1,3.1,'NA'][idx]
  for key in ('BASE','Extra'):
   t['pct_'+key]=100*(t[key]/t['paper_'+key]-1) if isinstance(t[key],(float,int)) else 'NA'
 for j,t in enumerate(table):
  idx=j//3
  if idx<4:
   t.update(BASE='unpaired',SEHTAG='event only',Extra='unpaired',**{'Sec. stalls':'see event_wait'})
   for key in ('BASE','Extra','SEHTAG','Sec. stalls'):t['pct_'+key]='NA'
  if idx in (4,9):t['status']='history only; no new measurement'
  if idx in (7,8):t['status']='LW/SW arithmetic mean; see separate rows; matched is marginal only'
 save(root/'D7_control_all.csv',table)
 report7(root,entries,n,R)
 report8(root,entries,n,R,table[::3])

 save(root/'D7_control_primary.csv',table[::3])
 save(root/'event_audit.csv',[dict(mode=v['mode'],scene=v['scenario'],trial=v['trial'],base_alloc=v['ba']/v['bn'] if v['bn'] else 'NA',base_free=v['bf']/v['fn'] if v['fn'] else 'NA',new_slots=v['nslot'],fifo_returns=v['ordered'],normal_releases=v['norm6'],pid_checked=v['pidpass'],no_pid=v['oidmiss'],access_window=v['memspan']/v['memops'] if v['memops'] else 'NA',log=v['log']) for v in entries if v['kind']=='C'])
 save(root/'live253_diagnostic.csv',[next(csv.DictReader((root/m/'live253.csv').open(encoding='utf-8-sig'))) for m in modes])

 save(root/'coverage.csv',[dict(scenario=t['Operation / Scenario'],scope='C/matched/solo' if j in (5,6,7,8) else 'see lifecycle.csv; diagnostic' if j<4 else 'history only',rounds=R if j not in (4,9) else 0) for j,t in enumerate(table[::3])])
def report7(root,entries,n,R):
 lookup={(t['mode'],t['scenario'],t['trial'],t['kind']):t for t in entries}
 paired=[];near=[];cache=[]
 for t in entries:
  m,s,r=t['mode'],t['scenario'],t['trial']
  if m=='BASE' or t['kind']!='C':continue
  b=lookup.get(('BASE',s,r,'C'))
  if b:
   check(b['n']==t['n']==n and t['warmup']==b['warmup'],s)
   paired.append(dict(mode=m,scene=s,trial=r,unit=t['unit'],base=b['net']/n,protected=t['net']/n,extra=(t['net']-b['net'])/n,csr=t['stalls']/n,base_log=b['log'],test_log=t['log']))
  if s in ('near245','scatter'):
   check(t['near5']==t['ordered']==t['req5']==n and t['slot5']==t['pred7'],s)
   ref=lookup['SEHTAG',s,r,'C']
   check(t['xorptr']==ref['xorptr'],s)
   near.append(dict(mode=m,layout=s,trial=r,N=n,live=245,queued=8,search=t['slot5']/n,accept_to_pool=t['pool5']/n,alloc_service=t['done5']/n,release_service=t['ftotal5']/n,freeze_alloc=t['alloc_wait']/n,freeze_release=t['free_wait']/n,log=t['log']))
  if m=='SEHTAG' and s in ('LDMetahit','LDpaper','LWhit','LWpaper','SWhit','SWpaper'):
   ctrl=lookup[m,s,r,'ctrl'];solo=lookup[m,s,r,'solo']
   check(solo['hits']==t['hits'] and solo['misses']==t['misses'],s)
   cache.append(dict(scene=s,trial=r,N=n,C=t['net']/n,control=ctrl['net']/n,marginal=(t['net']-ctrl['net'])/n,unroll9=solo['net']/n,hit=t['hits'],miss=t['misses'],stall=t['stalls']/n,refill=t['refill_wait']/n,allow_inclusive=t['memspan']/n,test=t['log'],control_log=ctrl['log'],solo_log=solo['log']))
 check(len(near)==10*R and len(cache)==6*R,'D7 coverage')
 save(root/'aligned.csv',paired);save(root/'near.csv',near);save(root/'cache.csv',cache)


def report8(root,entries,n,R,template):
 index={(t['mode'],t['scenario'],t['trial'],t['kind']):t for t in entries}
 rows=[];flows=[]
 for t in entries:
  m,s,r=t['mode'],t['scenario'],t['trial']
  if t['kind']!='C' or m=='BASE' or s not in ('near245','scatter','warmPair','pair'):continue
  ref=index['SEHTAG',s,r,'C']
  check(t['xorptr']==ref['xorptr'] and t['ordered']==ref['ordered'],(m,s,r))
  flows.append(dict(mode=m,scenario=s,trial=r,N=n,hits=t['hit8'],fallback=t['miss8'],enqueue=t['push8'],full_skip=t['skip8'],peak=t['max8'],search=t['slot5']/n,selection=t['pool5']/n,service=t['done5']/n,release=t['ftotal5']/n,alloc_freeze=t['alloc_wait']/n,free_freeze=t['free_wait']/n,csr_pair=t['stalls']/n,log=t['log']))
 for m in ('F1','F8'):
  for layout in ('near245','scatter'):
   for r in range(1,R+1):
    for j,sc in enumerate(['pair','warmPair',layout,'pair',None,'LDMetahit','LDpaper','LWhit','LWpaper',None]):
     def get(mode,scene,kind='C'):return index[mode,scene,r,kind]
     def row(scope,count,base,sec,stall,logs,freeze='NA'):
      extra=sec-base if isinstance(base,(float,int)) else base
      rows.append(dict(mode=m,layout=layout,trial=r,line=j+1,scenario=template[j]['Operation / Scenario'],scope=scope,N=count,BASE=base,SEHTAG=sec,Extra=extra,Sec_stalls=stall,freeze=freeze,logs=logs))
     if sc is None:
      row('historical only',0,'N/A','unmeasured','unmeasured','../../historical_only.csv')
     elif j<4:
      b=get('BASE',sc);t=get(m,sc)
      d=[9,n,n,8][j]
      check(b['bn']==b['fn']==n and t[['first5','used5','near5','norm6'][j]]==d,sc)
      base=b[['ba9','ba','ba','bf8'][j]]/d
      svc=t[['firstsvc5','reusesvc5','done5','normsvc'][j]]/d
      wait=t[['firstsum5','reusesum5','pool5','normwait'][j]]/d
      row('service proxy; not C latency',d,base,svc,wait,b['log']+'|'+t['log'],svc-1)
     else:
      scenes=[sc]+(['SWhit' if j==7 else 'SWpaper'] if j>=7 else [])
      for kind in ('C','solo'):
       ts=[get(m,u,kind) for u in scenes];bs=[get('BASE',u,kind) for u in scenes] if j>=7 else []
       for v in ts+bs:check(v['warmup']==ts[0]['warmup'] and v['n']==n,sc)
       row(kind,n*len(ts),statistics.mean(v['net']/n for v in bs) if bs else 'N/A',statistics.mean(v['net']/n for v in ts),statistics.mean(v['stalls']/n for v in ts),'|'.join(v['log'] for v in ts+bs),statistics.mean(v['frozen']/n for v in ts))
 check(len(rows)==56*R and len(flows)==20*R,'D8 coverage')
 save(root/'FIFO8.csv',flows);save(root/'D8_trials.csv',rows)
 out=[]
 for key in dict.fromkeys((v['mode'],v['layout'],v['line'],v['scope']) for v in rows):
  g=[v for v in rows if (v['mode'],v['layout'],v['line'],v['scope'])==key]
  check(len(g)==R,key)
  z={k:g[0][k] for k in ('mode','layout','line','scenario','scope','N')}
  z['rounds']=R if z['N'] else 0
  for k in ('BASE','SEHTAG','Extra','Sec_stalls','freeze'):
   vs=[v[k] for v in g];ok=isinstance(vs[0],(int,float))
   z[k]=statistics.mean(vs) if ok else vs[0]
   z[k+'_sd']=statistics.stdev(vs) if ok and R>1 else 'NA'
  out.append(z)
 save(root/'Table_IV_D8.csv',out)
 save(root/'table_IV.csv',[v for v in out if v['scope']!='solo'])

def main():
 if action=='recover':pack('RECOVER_UNVERIFIED' if list(work.rglob('*.log')) else 'NO_DATA');return
 check(action in ('start','resume','audit','manual') and backend in ('icarus','xsim'),'unknown mode')
 say(platform.platform()+' '+sys.version+' '+backend+' '+tag)
 seal=json.loads((a/'seal.json').read_text());check('control/TIV_D7_release.zip' in seal and 'ROM_100k/SEHTAGnear245_C.hex' in seal,'not D8')
 for path,h in seal.items():check(sha(a/path)==h,path)
 tools=['riscv-none-embed-'+v for v in ['gcc','objcopy','objdump']]+(['xvlog.bat','xelab.bat','xsim.bat'] if x else ['iverilog','vvp'])
 os.chdir(work)
 sig=[sys.version,sha(a/'seal.json')]
 for t in tools:
  p=shutil.which(t);check(p,t)
  f=work/(stamp+t+'.txt')
  run([p,'-version' if x and t.endswith('.bat') else '-V' if t in ['vvp','iverilog'] else '--version'],f)
  sig.extend([p,sha(p),sha(f)])
 if action in ('start','manual') and (work/'full').exists():raise ValueError('Use RESUME or new directory')
 history=list(csv.DictReader((e/'history.csv').open(encoding='utf-8-sig')))
 chosen=[v for v in history if v['bench']=='exp05_hfree_df_n1000' or v['bench'].endswith('_trap_n10000')]
 check(len(chosen)==5 and all(int(v['pass'])==1 and int(v['meas_cyc'])-int(v['emp_cyc'])==int(v['net_cyc']) and int(v['faults'])==int(v['n_ops']) and int(v['xz'])==0 for v in chosen),'historical counters')
 save(work/'historical_only.csv',chosen)
 execute('selftest',19,10,1,sig)
 if audit:execute('audit',37,12,1,sig)
 else:execute('full',100000,1000,20,sig)
 pack('AUDIT_ONLY' if audit else 'FULL_REVIEW')
try:main()
except Exception:
 say(traceback.format_exc());pack('FAILED_'+tag);sys.exit(1)

