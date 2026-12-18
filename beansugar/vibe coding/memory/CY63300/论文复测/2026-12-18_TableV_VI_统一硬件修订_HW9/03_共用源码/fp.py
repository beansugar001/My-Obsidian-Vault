from pathlib import Path as P
import shutil,re,os,json,zipfile,hashlib
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def need(x,msg):
 if not x:raise ValueError(msg)
def read(p):return P(p).read_text(errors='replace')
def val(s,k):
 m=re.search(r'(?m)^\s*\|\s*'+k+r'\s*\*?\s*\|\s*([-+.\d,]+)',s)
 need(m,k);return float(m[1].replace(',',''))
def util(p):
 s=read(p)
 return {k:val(s,k) for k in ['Slice LUTs','Slice Registers','LUT as Logic','LUT as Memory','Register as Flip Flop','Block RAM Tile','DSPs']}
def test(run,save,role,job,root):
 v=shutil.which('vivado.bat')
 need(v,'Vivado settings64.bat required')
 ids=['BASE_CORE','SEHTAG_CORE']+(['BASE_SOC','SEHTAG_SOC'] if role=='V' else [])
 def call(i,t):
  for attempt in range(3):
   try:
    run(v,'-mode','batch','-source','build.tcl','-tclargs',i,t,log=t+'.log')
    break
   except Exception:
    if attempt==2 or t=='route' or not re.search("couldn't read file .*(scripts/rt/|realtime).*tcl",read(t+'.log')):raise
    P(t+'.log').rename(t+'.failed'+str(attempt)+'.log')
  s=read(t+'.log')
  need(('DEVICE_OK' if t=='probe' else 'SUCCESS '+i+' '+t) in s and not re.search('^ERROR:',s,re.M),t)
  return s
 s=call(ids[0],'probe')
 ver=re.search(r'Vivado v[^\n]+',s)[0]
 key=dict(version=ver,part='xc7z020clg400-1',top='tinyriscv',stage='route',id=read('release_id'),inputs={str(x):sha(x) for x in sorted(P('.').rglob('*')) if x.parts[0] not in ids and (x.suffix in ['.lst','.v','.tcl','.xdc'] or x.name=='config.txt')})
 save('scope',[dict(id=i,top='soc_top' if 'SOC' in i else 'tinyriscv',mode='OOC',files=read(i+'.lst').split(),defs=read('config.txt'),part='xc7z020clg400-1') for i in ids])
 for i in ids:
  need(all(P(f).is_file() for f in read(i+'.lst').split()),i)
 if job=='check':return
 if job=='smoke':
  from report import parse
  samples=[]
  for k in ('BASE_CORE','SEHTAG_CORE'):
   h=P('history')/k
   result=parse(h)
   need(result['routable']==result['fully_routed']>0 and result['routing_errors']==0,'bad history')
   samples.append(dict(source='R7 Quick history ONLY',id=k,**result,**util(h/'routed.rpt')))
  save('historical_parser_test',samples)
 hand=root/'core_handoff.zip'
 def verify(z):
  a=json.loads(z.read('handoff.json'))
  need(a['key']==key,'implementation key mismatch')
  expected={i+'/'+f for i in ids[:2] for f in files}
  need(set(a['hash'])==expected,'file set')
  for n in expected:need(hashlib.sha256(z.read(n)).hexdigest()==a['hash'][n],n)
  for i in ids[:2]:
   log=z.read(i+'/route.log').decode(errors='replace')
   need(ver in log and 'SUCCESS '+i+' route' in log,'version or stage')
   need(z.read(i+'/core.xdc')==P('core.xdc').read_bytes(),'XDC')
   need('xc7z020' in log and 'route_design' in log,'part or routing evidence')
  for n in expected:z.extract(n)
  return a['counts']
 files='core.dcp core.xdc synth.rpt synth_h.rpt routed.rpt hierarchy.rpt route.rpt drc.rpt paths.rpt timing.rpt check.rpt vectorless.rpt route.log'.split()
 imp=role=='VI' and job=='run' and hand.exists()
 if imp:
  with zipfile.ZipFile(hand) as z:reference=verify(z)
 if role=='VI' and job=='smoke':
  with zipfile.ZipFile('negative.zip','w') as z:z.writestr('handoff.json','{"key":{}}')
  try:
   with zipfile.ZipFile('negative.zip') as z:verify(z)
  except ValueError as ex:need(str(ex)=='implementation key mismatch','negative')
  else:raise ValueError('bad import accepted')
  P('rejected.txt').write_text('mismatched key rejected')
 rows=[];tim=[];powr=[];hier=[];summary=[];home=P.cwd()
 for i in ids:
  if not imp:
   P(i).mkdir(exist_ok=True)
   for p in list(home.iterdir()):
    if p.is_file() and p.suffix in ['.xdc','.txt','.lst','.tcl']:shutil.copy(p,i)
   for p in ['rtl','soc','base']:shutil.copytree(p,i+'/'+p,dirs_exist_ok=True)
  os.chdir(i)
  if job=='smoke':
   call(i,'elab')
   if i!=ids[0] or role=='VI':os.chdir(home);continue
   call(i,'synth')
  elif not imp:call(i,'route')
  rows.append(dict(id=i,stage='synth',**util('synth.rpt')))
  save('../resources_by_stage',rows)
  if job=='run':
   need('SUCCESS '+i+' route' in read('route.log'),'wrong stage or scope')
   need(read('core.xdc')==read('../core.xdc'),'XDC mismatch')
   need(all(P(f).stat().st_size for f in files),'missing report')
   rows.append(dict(id=i,stage='route',**util('routed.rpt')))
   from report import parse
   info=parse('.')
   tim.append(dict(id=i,**info,setup=info['WNS']>=0))
   powr.append(dict(id=i,total=float(info['total']),dynamic=float(info['dynamic']),static=float(info['static']),ambient=info['ambient_C'],Vccint=info['Vccint'],confidence=info['confidence'],settings='vectorless defaults'))
   need(info['routable']==info['fully_routed']>0 and info['routing_errors']==0,'routing errors')
   P('audit.txt').write_text(chr(10).join(line for line in read('route.log').splitlines() if re.search(r'WARNING:|BLACKBOX_COUNT|removed|unconnected|undriven',line,re.I)),encoding='utf8')
   for line in read('hierarchy.rpt').splitlines():
    if '|' in line:hier.append(dict(id=i,raw=line))
  os.chdir(home)
  if job=='run':
   save('resources_by_stage',rows);save('timing',tim);save('power_settings',powr)
   if role=='V' and i=='SEHTAG_CORE':
    export(ids,files,key,rows)

 if not rows:
  P('unverified.txt').write_text('Elaboration and rejection; timing/power parser verified with historical R7 reports only.')
  return
 save('resources_by_stage',rows)
 if job=='smoke':return
 save('timing',tim);save('power_settings',powr);save('hierarchy_map',hier)
 lut='Slice LUTs';ff='Register as Flip Flop';rr=rows[1::2]
 if role=='V':
  for j in range(2):summary.append(dict(mode=['Before expansion','SEHTAG'][j],Core_LUT=rr[j][lut],Core_FF=rr[j][ff],Whole_System_LUT=rr[j+2][lut],Whole_System_FF=rr[j+2][ff]))
  save('table_V',summary)
  save('delta',[dict(field=k,delta=summary[1][k]-summary[0][k],percent=100*(summary[1][k]/summary[0][k]-1)) for k in list(summary[0])[1:]])

 else:
  for j,k in enumerate(['Baseline core','TCU','SIEU','HAT manager','MetaCache','MetaIndex','Quarantine','Others','Whole core']):
   x=int(j==8);core=j in [0,8]
   summary.append(dict(Module=k,LUT=rr[x][lut] if core else 'review',FF=rr[x][ff] if core else 'review',Fmax='review' if core else 'N/A',Slack=tim[x]['WNS'] if core else 'N/A',Power=powr[x]['total'] if core else 'review'))
  for j,mod in [(1,'tcu'),(2,'seu'),(3,'mcu_memory_security'),(4,'metacache_t4')]:
   matches=[x['raw'].split('|') for x in hier if x['id']=='SEHTAG_CORE' and len(x['raw'].split('|'))>=9 and x['raw'].split('|')[2].strip()==mod]
   if len(matches)==1:
    summary[j]['LUT']=matches[0][3].strip()
    summary[j]['FF']=matches[0][7].strip()
  for j,x in [(0,0),(8,1)]:
   if tim[x]['all_IO_delays']:summary[j]['Fmax']=tim[x]['internal_only_MHz']
  power=read('SEHTAG_CORE/vectorless.rpt').split('3.1 By Hierarchy')[-1]
  mapping=[]
  for j,n in [(1,'u_tcu'),(2,'u_seu'),(3,'u_hat'),(4,'u_mc_t4')]:
   m=re.findall(r'^\|\s*'+n+r'\s*\|\s*([\d.]+)\s*\|',power,re.M)
   mapping.append(dict(module=summary[j]['Module'],path=n,reported_dynamic_W=m[0] if len(m)==1 else 'review',note='hierarchical dynamic only; not isolated delta'))
  save('module_power',mapping)
  save('table_VI',summary)
  checks=[]
  for x in range(2):
   if imp:need(reference[x]==rr[x],'V resource mismatch')
   checks.append(dict(id=rr[x]['id'],verification='matched V export' if imp else 'pending V',LUT=rr[x][lut],FF=rr[x][ff],delta_W=round(powr[1]['total']-powr[0]['total'],6)))
  save('crosscheck_V',checks)

def export(ids,files,key,rows):
 h={i+'/'+f:sha(i+'/'+f) for i in ids[:2] for f in files}
 with zipfile.ZipFile('core_handoff.tmp','w',8) as z:
  z.writestr('handoff.json',json.dumps(dict(key=key,hash=h,counts=rows[1:4:2])))
  for n in h:z.write(n)
 P('core_handoff.tmp').replace('core_handoff.zip')



