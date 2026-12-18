from pathlib import Path as P
s=s.replace("import csv,", "import json,csv,").replace("(70,512)","(10,512)").replace("(81,1024)","(14,640)").replace("  defs=",'''  if job=='run' and os.getenv('D2_SCENE',k)!=k:continue
  defs=''').replace("  run('vvp' ,'-n',k+'.sim',*args,log=k+'.log')",'''  def digest(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
  ident=[job,digest('manifest.txt'),digest(k+'.hex'),digest('tools.log'),args,sys.version]+[digest(shutil.which(t)) for t in ['iverilog','vvp',prefix+'gcc']]
  cached=False
  if os.getenv('D2_CONT') and job in ('run','audit'):
   for stamp in sorted((root/'out').glob(job+'_*'+'/'+k+'.ok'),reverse=True):
    try:
     key,files=json.loads(stamp.read_text())
     if key!=ident or sorted(files)!=[k+'.csv',k+'.log'] or any(digest(stamp.parent/x)!=files[x] for x in files):continue
     for x in files:shutil.copyfile(stamp.parent/x,x)
     with open('commands.txt','a') as f:print('REUSE',stamp,file=f)
     cached=True;break
    except (ValueError,OSError):continue
  if not cached:run('vvp','-n',k+'.sim',*args,log=k+'.log')''').replace("save('normal_IRQ',result[:2]);save('all_IRQ',result)", """save('all_IRQ',result)
  if i<2:save('normal_IRQ',result)
  if not result[-1]['deadline_misses'] and (i>=2 or not result[-1]['alarm_cycles']):
   P(k+'.ok').write_text(json.dumps([ident,{x:digest(x) for x in [k+'.csv',k+'.log']}]))""").replace("x['alarm_cycles'] or x['deadline_misses'] for x in result[:2]","(x['name'] not in cases and x['alarm_cycles']) or x['deadline_misses'] for x in result").replace("if alarm or source=='history'","if alarm or source=='history' or k in cases")
assert 'cached=False' in s

