from pathlib import Path as P
import shutil,os,sys,hashlib
a=P('TIV_D3').resolve();e=a/'engine'
os.chdir(e);sys.path.insert(0,str(e))
from build import *
p=a/'ROM_100k';p.mkdir(exist_ok=True)
os.chdir(p)
for n in ('bench.c','port.h','start.S','link.ld'):shutil.copy(e/n,p)
shutil.copytree(e/'reference',p/'reference',dirs_exist_ok=True)
for b in (False,True):
 for i in cases:
  if b and i in (2,3):continue
  k=compile_c(b,i,100000,1000)
  assert 'mcycle' in P(k+'.dis').read_text() and '0x7c3' in P(k+'.dis').read_text()
  assert len(P(k+'.bin').read_bytes())==4*len(P(k+'.hex').read_text().splitlines())
print('ROM',len(list(p.glob('*.hex'))))

