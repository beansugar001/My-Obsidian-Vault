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
 z=ret/f'RETURN_IV_D3_{backend}_{state}_{stamp}.zip'
 tmp=z.with_suffix('.tmp')
 with zipfile.ZipFile(tmp,'w',8) as w:
  w.writestr('status.txt',state+' | '+backend+' | review required')
  for base in [work,e,a/'docs']:
   for p in base.rglob('*'):
    if p.is_file() and not set(p.parts).intersection({'xsim.dir','__pycache__','.Xil'}) and p.suffix not in ['.sim','.wdb','.pb','.tmp']:w.write(p,p.relative_to(a))
  for p in [a/'seal.json',a/'00_README.md']:w.write(p,p.name)
 with zipfile.ZipFile(tmp) as w:check(not w.testzip(),'CRC')
 tmp.rename(z);say('SEND '+str(z))
def parse(log,m,i,n,w):
 txt=P(log).read_text(errors='replace')
 q={}
 for key in ['D3','TB','CHECK']:
  lines=[l for l in txt.splitlines() if l.startswith(key+' ')]
  check(len(lines)==1,log)
  q.update({k:int(v) for k,v in re.findall(r'(\w+)=(\S+)',lines[0])})
 check(q['ok']==1 and q['n']==n and q['faults']==0 and q['empty']==q['empty_tb']>0 and q['gross']-q['empty']==q['net'] and q['sec_begin']==q['sec0'] and q['stalls']==q['delta']==q['frozen'],q)
 if i==0:check(q['sink']==w+n,q)
 if i==1:check(q['sink']==36*(w+n//9)+sum(range(n%9)),q)
 if i in (2,3):
  b=9 if i==3 else 1;v=0
  for t in range((w*b+n)%(2*b)):v^=0x20000000+64*(t%b)
  check(q['sink']==v,q)
 if i==4:
  check(q['sink']==(q['xorptr'] if m!='BASE' else (0x20000000 if n%2 else 0)),q)
  if m!='BASE':check(q['alloc']==q['free']==n,q)
 elif m!='BASE':
  check(q['meta' if i in (2,3) else 'checked']==n,q)
  miss=i in (1,3,7)
  check(q['misses']==q['fills']==(n if miss else 0) and q['hits']==(0 if miss else n),q)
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
  for i,name in cases.items():
   if (m=='BASE' and i in (2,3)) or (m=='W8' and i!=4):continue
   if stage=='selftest' and not ((m=='BASE' and i==0) or (m=='SEHTAG' and i==1) or m=='W8'):continue
   k=compile_c(m=='BASE',i,n,w)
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
      if stage=='selftest' and not x:run(['vvp','-n',m+'.sim','+ROM='+k+'.hex','+TRACE','+LIMIT=50000'],log)
      else:sim(m,k,log,x)
     q=parse(log,m,i,n,w)
     done.write_text(json.dumps([signature,sha(log)]))
     entries.append(dict(stage=stage,mode=m,scenario=name,trial=r,warmup=(0 if i==4 else w*(9 if i in (1,3,7) else 1)),unit='cyc/pair' if i==4 else 'cyc/iteration',cost=q['net']/n,security=q['stalls']/n if m!='BASE' else 'NA',rom=rom,log=m+'/'+log.name,**q))
     save(root/'rounds.csv',entries)
    except Exception:
     errors.append(dict(mode=m,label=label,error=traceback.format_exc()))
     save(root/'errors.csv',errors)
     say(errors[-1]['error'])
     if stage=='selftest' or not audit:raise
 check(not errors and len(entries)==(3 if stage=='selftest' else 13*R),errors)
 if stage=='selftest':return
 rows=[]
 for m,name in dict.fromkeys((v['mode'],v['scenario']) for v in entries):
  g=[v for v in entries if v['mode']==m and v['scenario']==name]
  check(len(g)==R,'coverage')
  v=[t['cost'] for t in g]
  rows.append(dict(mode=m,scenario=name,N=n,rounds=R,mean=statistics.mean(v),sd=statistics.stdev(v) if R>1 else 'NA',security=statistics.mean(t['security'] for t in g) if m!='BASE' else 'NA',unit=g[0]['unit']))
 save(root/'summary.csv',rows)
 table=[]
 for j,name in enumerate(['halloc / free-pool','halloc / quarantine reuse','halloc / HAT near-full','hfree / normal','hfree / double-free','LDMeta / hit','LDMeta / miss','Checked load/store / hit','Checked load/store / miss','Bounds/UAF detection']):
  keys={5:['LDMetahit'],6:['LDMetamiss'],7:['LWhit','SWhit'],8:['LWmiss','SWmiss']}.get(j,[])
  def avg(m,t):
   return statistics.mean(z[t] for z in rows if z['scenario'] in keys and z['mode']==m) if keys else '未单测'
  b=avg('BASE','mean') if j not in (4,5,6,9) else 'N/A'
  s=avg('SEHTAG','mean')
  table.append({'Operation / Scenario':name,'BASE':b,'SEHTAG':s,'Extra':s-b if j in (7,8) else b,'Sec. stalls':avg('SEHTAG','security')})
 save(root/'table_IV.csv',table)
 save(root/'coverage.csv',[dict(scenario=t['Operation / Scenario'],scope='C loop' if j in (5,6,7,8) else 'pair only' if j<4 else 'not tested',rounds=R if j in (5,6,7,8) else 0) for j,t in enumerate(table)])
def main():
 if action=='recover':pack('RECOVER_UNVERIFIED');return
 check(action in ('start','resume','audit','manual') and backend in ('icarus','xsim'),'unknown mode')
 say(platform.platform()+' '+sys.version+' '+backend+' '+tag)
 for path,h in json.loads((a/'seal.json').read_text()).items():check(sha(a/path)==h,path)
 tools=['riscv-none-embed-'+v for v in ['gcc','objcopy','objdump']]+(['xvlog.bat','xelab.bat','xsim.bat'] if x else ['iverilog','vvp'])
 os.chdir(work)
 sig=[sys.version,sha(a/'seal.json')]
 for t in tools:
  p=shutil.which(t);check(p,t)
  f=work/(stamp+t+'.txt')
  run([p,'-version' if x and t.endswith('.bat') else '-V' if t in ['vvp','iverilog'] else '--version'],f)
  sig.extend([p,sha(p),sha(f)])
 if action in ('start','manual') and (work/'full').exists():raise ValueError('Use RESUME or new directory')
 execute('selftest',19,10,1,sig)
 if audit:execute('audit',37,12,1,sig)
 else:execute('full',100000,1000,20,sig)
 pack('AUDIT_ONLY' if audit else 'FULL_REVIEW')
try:main()
except Exception:
 say(traceback.format_exc());pack('FAILED_'+tag);sys.exit(1)

