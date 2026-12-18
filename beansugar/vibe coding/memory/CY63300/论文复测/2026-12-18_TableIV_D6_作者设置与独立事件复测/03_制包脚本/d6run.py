h=P(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableIV_指令级执行延迟复现\10_空循环及安全停顿统计\table_iv_all_runs.csv')
hist=[x for x in csv.DictReader(h.open(encoding='utf-8-sig')) if x['bench'].startswith(('exp05_','exp10_'))]
with (e/'history.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=hist[0]);w.writeheader();w.writerows(hist)
wr('history_source.txt',str(h)+'\n'+hashlib.sha256(h.read_bytes()).hexdigest())
s=rd('dispatch.py').replace('IV_D5','IV_D6').replace('control/TIV_D4.zip','control/TIV_D5.zip').replace('not D5','not D6').replace("['WIN','ATTR'","['D6','WIN','ATTR'")
s=s.replace(' orig=i',''' if m=='BASE' and i in (4,8,9,13) and kind=='C':check(q['bn']==q['fn']==n and q['heap']==2*n and q['ba']>0 and q['bf']>0,q)
 if m!='BASE':
  check(q['memops']==q['access5']==q['pidpass'] and not q['oidmiss'] and q['memspan']==q['memops']+q['refill_wait'],q)
  check(q['nslot']==q['first5'] and q['ordered']==q['used5'] and q['nsum']==q['firstsum5'],q)
  if i==13:check(q['near253']==1 and q['nslot']==1,q)
  if i==4 and kind!='ctrl':check(q['norm6']==8 and q['nslot']==9,q)
 orig=i''').replace('i={8:4','i={13:4,8:4').replace("245*64 if orig==9 else 0","245*64 if orig==9 else 253*64 if orig==13 else 0")
s=s.replace("miss=1 if kind=='cold' else n if","miss=n if")
s=rep(s,"  for i,name,kind in",'''  if stage!='selftest':
   k=compile_c(m=='BASE',13,1,0,'C')
   check(sha(k+'.hex')==sha(a/'ROM_100k'/(k+'.hex')),k)
   log=P('diagnostic253.log')
   if log.exists():log.rename('diag253_'+stamp+'.old')
   sim(m,k,log,x)
   diag253=parse(log,m,13,1,0,'C')
   save(sub/'live253.csv',[dict(mode=m,scale='single diagnostic',**diag253)])
   say('DIAGNOSTIC live253 '+m+' PASS')
  for i,name,kind in''').replace("   if (m=='BASE' and i in","   if i==13:continue\n   if (m=='BASE' and i in")
s=s.replace("  if t['mode']=='BASE':continue\n  for line","  for line").replace("('A5 ','F5 ','M5 ')","('A5 ','F5 ','M5 ','B6 ')")
s=rep(s," save(root/'table_IV.csv',table)",''' def avg6(m,sc,num,den):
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
  t['source']='D6' if idx not in (4,9) else 'historical evidence separate'
  t['paper_BASE']=[7,6.5,7.1,5.4,'NA','NA','NA',2,2,'NA'][idx]
  t['paper_Extra']=[4.2,2.8,11.4,4.4,'NA','NA','NA',.1,3.1,'NA'][idx]
  for key in ('BASE','Extra'):
   t['pct_'+key]=100*(t[key]/t['paper_'+key]-1) if isinstance(t[key],(float,int)) else 'NA'
 save(root/'table_IV.csv',table)
 save(root/'table_IV_primary.csv',table[::3])
 save(root/'event_audit.csv',[dict(mode=v['mode'],scene=v['scenario'],trial=v['trial'],base_alloc=v['ba']/v['bn'] if v['bn'] else 'NA',base_free=v['bf']/v['fn'] if v['fn'] else 'NA',new_slots=v['nslot'],fifo_returns=v['ordered'],normal_releases=v['norm6'],pid_checked=v['pidpass'],no_pid=v['oidmiss'],access_window=v['memspan']/v['memops'] if v['memops'] else 'NA',log=v['log']) for v in entries if v['kind']=='C'])
 save(root/'live253_diagnostic.csv',[next(csv.DictReader((root/m/'live253.csv').open(encoding='utf-8-sig'))) for m in modes])
''')
s=rep(s," execute('selftest'",''' history=list(csv.DictReader((e/'history.csv').open(encoding='utf-8-sig')))
 chosen=[v for v in history if v['bench']=='exp05_hfree_df_n1000' or v['bench'].endswith('_trap_n10000')]
 check(len(chosen)==5 and all(int(v['faults'])==int(v['n_ops']) and int(v['xz'])==0 for v in chosen),'historical counters')
 save(work/'historical_only.csv',chosen)
 execute('selftest' ''').replace("execute('selftest' ,","execute('selftest',")
s=s.replace("if stage=='selftest' and not ((m=='BASE' and i==0)","if stage=='selftest' and not ((m=='BASE' and i in (0,8))").replace('5 if stage==','6 if stage==')
wr('dispatch.py',s)
wr('wave.tcl',rd('wave.tcl').replace('pool_found_comb}', 'pool_found_comb /d3/dut/mc_hit /d3/dut/mc_stall /d3/dut/src_has_oid /d3/dut/snap /d3/dut/src_oid}'))

