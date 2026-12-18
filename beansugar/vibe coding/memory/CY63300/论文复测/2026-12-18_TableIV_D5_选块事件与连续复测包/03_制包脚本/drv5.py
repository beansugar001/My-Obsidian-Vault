s=read('dispatch.py').replace('IV_D4','IV_D5').replace("['ATTR'","['WIN','ATTR'")
s=s.replace(" t=0 if kind",''' orig=i
 i={8:4,9:4,10:1,11:3,12:7}.get(i,i)
 if m!='BASE':
  check(q['req5']==q['alloc']==q['first5']+q['used5']==q['src32ok5']+q['src32other5'] and q['free5']==q['free'],q)
  check(q['all5']==q['alloc_wait'] and q['before5']==q['pool5']+q['acc5'] and q['atpool5']==q['before5']+q['req5'] and q['done5']==q['all5']+q['req5'] and q['ftotal5']==q['free_wait']+q['free5'],q)
  check(q['access5']==q['checked']+q['meta'] and q['accesswait5']==q['refill_wait'],q)
  if orig in (8,9) and kind!='ctrl':check(q['used5']==q['freefull5']==n and q['near5']==(n if orig==9 else 0),q)
 t=0 if kind''')
s=s.replace("if i==1:check(q['sink']==36*(w+t//9)+sum(range(t%9)),q)","if i==1:check(q['sink']==(36*w if orig==1 else 36*(w//9)+sum(range(9-w%9,9)))+36*(t//9)+sum(range(t%9)),q)")
s=s.replace('for j in range((w*b+t)%(2*b)):v^=0x20000000+64*(j%b)','for j in range(-(w if orig==11 else w*b)%(2*b)-2*b,t%(2*b)):v^=0x20000000+64*(j%b)')
s=s.replace("m=='BASE' and i in (2,3)","m=='BASE' and i in (2,3,11)").replace("m=='W8' and i!=4","m=='W8' and i not in (4,8,9)").replace("or m=='W8'):continue","or (m=='W8' and i==4) or (m=='SEHTAG' and i==8)):continue")
s=s.replace("4 if stage=='selftest' else 39*R","5 if stage=='selftest' else 72*R").replace("if i==4 else 'cyc/iteration'","if i in (4,8,9) else 'cyc/iteration'")
s=s.replace("if i==4 or kind","if i==4 or kind")
s=s.replace("['LDMetamiss']","['LDpaper']").replace("['LWmiss','SWmiss']","['LWpaper','SWpaper']")
s=s.replace(" save(root/'three_metrics.csv',paired)", """ save(root/'three_metrics.csv',paired)
 windows=[]
 for t in entries:
  if t['mode']=='BASE' or t['kind']=='ctrl':continue
  a5=t['req5'];f5=t['free5']
  def ratio(key,count):return t[key]/count if count else 'NA'
  windows.append(dict(mode=t['mode'],scenario=t['scenario'],kind=t['kind'],trial=t['trial'],N=n,first=t['first5'],evicted_reuse=t['used5'],near=t['near5'],queue_full=t['freefull5'],start_to_accept=ratio('acc5',a5),accept_to_slot=ratio('slot5',a5),accept_to_pool=ratio('pool5',a5),request_to_pool=ratio('before5',a5),through_pool=ratio('atpool5',a5),post_pool=(t['all5']-t['atpool5'])/a5 if a5 else 'NA',alloc_service=ratio('done5',a5),free_service=ratio('ftotal5',f5),accept_to_match=ratio('fsum5',f5),accept_to_free_valid=ratio('fvalid5',f5),memory_stalls=ratio('accesswait5',t['access5']),csr_window=t['stalls']/n,from_reset=(t['pre']+t['delta'])/n,log=t['log']))
 save(root/'stall_windows.csv',windows)
 diag=[]
 for m in ('SEHTAG','W8'):
  for sc in ('pair','warmPair','near245'):
   for title,num,den in [('first-use','firstsum5','first5'),('first-service','firstsvc5','first5'),('reuse','reusesum5','used5'),('reuse-service','reusesvc5','used5'),('free-match','fsum5','free5'),('free-service','ftotal5','free5')]:
    subset=[v for v in entries if v['mode']==m and v['scenario']==sc and v['kind']=='C' and v[den]]
    vals=[v[num]/v[den] for v in subset]
    diag.append(dict(mode=m,scenario=sc,metric=title,count=sum(v[den] for v in subset),rounds=len(vals),mean=statistics.mean(vals) if vals else 'NA',sd=statistics.stdev(vals) if len(vals)>1 else 'NA'))
 save(root/'lifecycle.csv',diag)""")
s=s.replace(" save(root/'table_IV.csv',table)", """ for i5,t5 in enumerate(table):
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
 save(root/'table_IV.csv',table)""")
s=s.replace("'pair only' if j<4","'see lifecycle.csv; diagnostic' if j<4").replace("rounds=R if j in (5,6,7,8) else 0","rounds=R if j not in (4,9) else 0")
s=s.replace("if action=='recover':pack('RECOVER_UNVERIFIED');return","if action=='recover':pack('RECOVER_UNVERIFIED' if list(work.rglob('*.log')) else 'NO_DATA');return")
s=s.replace(" envkey"," envkey").replace("if stage=='selftest' and not x","if stage=='selftest' and not x")
s=s.replace("if stage=='selftest':return","if stage=='selftest':return")
s=s.replace("for path,h in json.loads((a/'seal.json').read_text()).items():check(sha(a/path)==h,path)","seal=json.loads((a/'seal.json').read_text());check('control/TIV_D4.zip' in seal and 'ROM_100k/SEHTAGnear245_C.hex' in seal,'not D5')\n for path,h in seal.items():check(sha(a/path)==h,path)")
write('dispatch.py',s)

