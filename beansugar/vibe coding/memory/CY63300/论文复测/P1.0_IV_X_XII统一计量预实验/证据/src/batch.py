from go import run
from pathlib import Path
import os,sys,traceback,shutil,time,json,ctypes
def jobs(stage):
 small=stage=='smoke'
 n=2 if small else 1000
 yield ('X_fixed',0,n)
 yield ('X_ring',1,20 if small else 1000)
 for cap in ([256] if small else [256,64,128,512]):
  yield (f'XII_fill_{cap}',4,1,cap)
  yield (f'XII_random_{cap}',2,n,cap,4,8,4,16,'random')
  yield (f'XII_lookup_{cap}',3,1024 if small else 32768,cap,4,8,4,64,'random')
 for mc in ([8] if small else [8,4,16]):
  for scenario,pol in [('b',4),('a',3)]:
   for ws in ([16] if small else [16,4,8,32,1,64]):
    yield (f'XIV_{scenario}_{mc}_{ws}',3,512 if small else 102060,256,4,mc,pol,ws,scenario)
 if small:return
 for cap in [64,128,256,512]:
  for layout in ['linear','spread']:
   yield (f'XII_{layout}_{cap}',2,n,cap,4,8,4,16,layout)
 for w in (1,8):
  yield (f'X_w{w}',0,n,256,w)
  for cap in (64,128,256,512):
   yield (f'XII_w{w}_{cap}',2,n,cap,w,8,4,16,'random')
 for mc in [4,8,16]:
  for scenario,pol in [('b',3),('a',4),('random',4)]:
   for ws in [16,4,8,32]:
    yield (f'CTRL_{scenario}_{mc}_{ws}',3,32768,256,4,mc,pol,ws,scenario)
if __name__=='__main__':
 if os.name=='nt':ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
 start=time.time()
 for job in jobs(sys.argv[1]):
  p=Path(job[0])
  if (p/'DONE').exists():continue
  if p.exists():p.rename(p.with_name('failed_'+p.name+'_'+str(time.time_ns())))
  if shutil.disk_usage('.').free<5e9 or shutil.disk_usage('C:/').free<90e6 or time.time()-start>24500:print('PAUSE',flush=True);break
  try:run(*job)
  except Exception:traceback.print_exc()
  with open('progress.jsonl','a') as f:print(json.dumps([time.ctime(),job,(p/'DONE').exists(),shutil.disk_usage('C:/').free]),file=f)

