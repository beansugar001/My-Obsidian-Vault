from go import run
import shutil,traceback,sys,os
from pathlib import Path as P
root=P.cwd()
def one(name,*args):
 if shutil.disk_usage('C:/').free<900000000 or shutil.disk_usage('.').free<6e9:raise SystemExit('disk')
 if P(name).exists():return
 try:run(name,*args)
 except Exception:traceback.print_exc()
if __name__=='__main__':
 for w in [4,16,32,0,8,1]:
  tag='W'+str(w) if w else 'B16'
  one(tag+'_X',0,32,256,w)
  if not P(tag+'_X/DONE').exists():continue
  one(tag+'_ring',1,64,256,w)
  one(tag+'_random',2,128,256,w,8,4,16,'random')
  one(tag+'_query',3,2048,256,w,8,4,64,'random')
  one(tag+'_fill',4,1,256,w)
