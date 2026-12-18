import os,zipfile,tempfile,subprocess as sp,sys
from pathlib import Path as P
ps=[]
for m in sys.argv[1:]:
 d=P(tempfile.mkdtemp())/'TIV_D6'
 with zipfile.ZipFile('TIV_D6.zip') as z:
  assert not z.testzip()
  z.extractall(d.parent)
 P('d6_'+m).write_text(str(d))
 with open('d6_'+m+'.txt','wb') as f:ps.append(sp.Popen([sys.executable,'-B','-X','utf8','engine/dispatch.py','audit',m],stdout=f,stderr=sp.STDOUT,cwd=d))
for p in ps:print(p.wait())


