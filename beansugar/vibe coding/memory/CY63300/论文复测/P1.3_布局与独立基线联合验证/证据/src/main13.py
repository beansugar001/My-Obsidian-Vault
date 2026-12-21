from p13 import *
import traceback
for c in [256,64,128,512]:
 for t,w in [('M32',32),('BM32',0)]:
  for k,i,n in [('layout',2,128)]+([('ring',1,1024),('compact',1,1024)] if c==256 else []):
   a=t+'_'+str(c)+'_'+k
   if P(a).exists():continue
   if shutil.disk_usage('C:/').free<400000000 or shutil.disk_usage('.').free<5e9:raise SystemExit('disk')
   try:run(a,i,n,c,w,8,3,16,k)
   except Exception:traceback.print_exc()
