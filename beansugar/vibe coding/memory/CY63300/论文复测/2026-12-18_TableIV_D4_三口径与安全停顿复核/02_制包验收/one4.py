from pathlib import Path as P
import tempfile,zipfile,sys,os
d=P(tempfile.mkdtemp())/'TIV_D4'
with zipfile.ZipFile('TIV_D4.zip') as f:f.extractall(d.parent)
P('where_single4').write_text(str(d))
os.chdir(d/'engine')
sys.path.insert(0,str(d/'engine'))
from build import *
design('SEHTAG',True)
for kind in ['C','ctrl','solo']:
 k=compile_c(False,0,100000,1000,kind)
 assert P(k+'.hex').read_bytes()==(d/'ROM_100k'/(k+'.hex')).read_bytes()
 sim('SEHTAG',k,k+'.log',True)
 print(P(k+'.log').read_text(errors='ignore')[-560:],flush=True)

