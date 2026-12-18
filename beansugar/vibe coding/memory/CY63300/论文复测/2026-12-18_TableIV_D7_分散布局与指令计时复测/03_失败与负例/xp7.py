from pathlib import Path as P
import shutil,os,sys,zipfile,tempfile
tmp=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D7.zip') as z:z.extractall(tmp)
a=tmp/'TIV_D7'
P('xprobe7').write_text(str(a))
e=a/'engine';sys.path.insert(0,str(e))
os.chdir(e)
from build import *
for m in ['W8','SEHTAG','W4','BASE']:
 print(m,flush=True);design(m,True)
 for i in ([14,9,11,0,6,12] if m=='SEHTAG' else [14,9]):
  for kind in (['C','ctrl','solo'] if i==11 else ['solo'] if i in (0,6,12) else ['C']):
   k=compile_c(m=='BASE',i,37,12,kind)
   log=P(m+k+'.log')
   sim(m,k,log,True)
   print(log,[v for v in log.read_text(errors='replace').splitlines() if v.startswith(('TB ','D3 ','FATAL','Fatal','BAD'))],flush=True)
