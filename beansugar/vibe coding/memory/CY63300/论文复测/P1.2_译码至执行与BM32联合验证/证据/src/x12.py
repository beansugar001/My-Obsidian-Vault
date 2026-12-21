from pid import run
import shutil,traceback
from pathlib import Path as P
for cap in [256,64,128,512]:
 for t,w in [('BM32',0),('M32',32)]:
  a=t if cap==256 else t+'_'+str(cap)
  for k,i,n,ws in ([('X',0,32,16),('ring',1,64,16),('fill',4,1,16)] if cap==256 else [])+[('random',2,128,16),('pid',3,2048,64)]:
   if shutil.disk_usage('C:/').free<400000000 or shutil.disk_usage('.').free<5e9:raise SystemExit('disk')
   if P(a+'_'+k).exists():continue
   try:run(a+'_'+k,i,n,cap,w,8,3,ws,'random')
   except Exception:traceback.print_exc();raise
