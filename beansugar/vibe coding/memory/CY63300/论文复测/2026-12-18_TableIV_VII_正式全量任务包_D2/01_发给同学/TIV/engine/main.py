from pathlib import Path as P
import os,sys,hashlib,json,csv,subprocess as sp,shutil,time,traceback,zipfile
root=P(__file__).resolve().parent
os.chdir(root)
role=P('role').read_text().strip();job=sys.argv[1]
def sha(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def save(n,rows):
 with open(n+'.csv','w',encoding='utf-8-sig',newline='') as f:
  c=csv.DictWriter(f,fieldnames=rows[0]);c.writeheader();c.writerows(rows)
def run(*cmd,log='tools.log'):
 route='route' in cmd
 artifacts=[P(log)]
 cacheable=cmd[0]=='vvp' and any(x.startswith('+ROM=') for x in cmd) and job in ('run','audit') and not any(x.startswith('+VCD=') for x in cmd)
 if cacheable:
  marker=P(log+'.ok')
  key=[sys.version,sha('manifest.json'),sha('tools.log'),list(cmd),sha(next(x[5:] for x in cmd if x.startswith('+ROM='))),sha(shutil.which('vvp')),sha(shutil.which('iverilog'))]
  if os.getenv('D2_CONT'):
   for prev in sorted((root/'out').glob(job+'_*'+'/'+marker.name),reverse=True):
    try:
     if json.loads(prev.read_text())==[key,sha(prev.parent/log)]:
      shutil.copyfile(prev.parent/log,log);shutil.copyfile(prev,marker)
      with open('commands.txt','a') as f:print('REUSE',prev,file=f)
      return
    except (ValueError,OSError):continue
 if route:artifacts += [P(n) for n in 'core.dcp synth.rpt synth_h.rpt routed.rpt hierarchy.rpt route.rpt drc.rpt paths.rpt timing.rpt check.rpt vectorless.rpt'.split()]
 if cmd[0]=='vvp':artifacts += [P(a.split('=',1)[1]) for a in cmd if a.startswith('+ROM=')]
 def digest():return json.dumps({str(a):sha(a) for a in artifacts})
 stamp=P(hashlib.sha256(repr((cmd,os.getcwd(),log)).encode()).hexdigest()+'.done')
 skip=job=='run' and stamp.exists() and all(a.is_file() for a in artifacts) and digest()==stamp.read_text()
 with open('commands.txt','a') as f:print('REUSE' if skip else 'EXEC',sp.list2cmdline(cmd),file=f)
 if skip:return
 if route:
  for a in P('.').glob('*.dcp'):a.rename(a.with_suffix('.old'+str(time.time_ns())))
 with open(log,'wb' if log!='tools.log' else 'ab') as f:sp.run(cmd,stdout=f,stderr=sp.STDOUT,check=True)
 if cacheable and 'pass=1' in P(log).read_text(errors='replace'):marker.write_text(json.dumps([key,sha(log)]))
 if job=='run' and (cmd[0]=='vvp' or 'route' in cmd):stamp.write_text(digest())
resume=job=='run' and os.getenv('CY_RESUME')
if resume and not (resume.startswith('run_') and resume[4:].isdigit()):raise ValueError('invalid resume directory')
if not resume and job=='run' and any(P('out').glob('run_*')) and not os.getenv('CY_NEW_RUN'):
 raise SystemExit('Existing run; archive first and set CY_NEW_RUN=1 for intentional new run')
if job=='collect':
 d=P(P('last').read_text());z=P('RETURN_'+role+'_'+d.name+'.zip')
 if z.exists():z=z.with_name(z.stem+'_'+str(time.time_ns())+'.zip')
 with zipfile.ZipFile(z,'w',8) as a:
  for p in d.rglob('*'):
   if p.is_file() and p.name!='sim' and p.suffix!='.sim':a.write(p,p.relative_to(d))
 print(z);sys.exit()
d=root/'out'/(resume or (job+'_'+str(time.time_ns())))
if resume:
 if not (d/'manifest.json').is_file() or sha(d/'manifest.json')!=sha('manifest.json') or (d/'status.txt').read_text(errors='ignore').startswith('run completed'):raise ValueError('not a matching failed run')
 shutil.copytree(d,root/('backup_'+str(time.time_ns())))
else:d.mkdir(parents=True)
(d/'status.txt').write_text('started')
P('last').write_text(str(d.relative_to(root)))
try:
 for n,v in json.loads(P('manifest.json').read_text(encoding='utf8')).items():
  if sha(n)!=v:raise ValueError(n)
  dest=d/n;dest.parent.mkdir(exist_ok=True,parents=True);shutil.copy(n,dest)
 shutil.copy('manifest.json',d);os.chdir(d)
 if role=='IV':
  for t in ['iverilog','vvp','riscv-none-embed-gcc','riscv-none-embed-objcopy','riscv-none-embed-objdump']:run(t,'-V' if t in ['iverilog','vvp'] else '--version')
  if job!='check':
   import iv
   iv.test(run,save,job=='run')
 else:
  import fp
  fp.test(run,save,role,job,root)
 (d/'status.txt').write_text(job+' completed; diagnostic only; see README')
except Exception:
 (d/'status.txt').write_text(traceback.format_exc(),encoding='utf8');raise

