import subprocess as sp,zipfile,tempfile,os,shutil,sys
from pathlib import Path as P
d=P(tempfile.mkdtemp(prefix='d2final'))
P('validatedPath').write_text(str(d))
jobs=[]
for k in ['TVII','TIV']:
 with zipfile.ZipFile(k+'_D2.zip') as z:z.extractall(d)
 a=d/k
 jobs.append((k,sp.Popen(['cmd','/c','01_START.cmd','--audit'],cwd=a,stdout=(d/(k+'.log')).open('wb'),stderr=sp.STDOUT)))
for k,j in jobs:
 rc=j.wait();print(k,rc,flush=True)
 if rc:continue
 a=d/k
 dest=P('evidence2')/k
 f=next((a/'RETURN').glob('*AUDIT_ONLY*.zip'))
 with zipfile.ZipFile(f) as z:assert not z.testzip()
 shutil.copy(f,dest)
 sp.run(['cmd','/c','03_RECOVER.cmd'],cwd=a,check=True)
 with zipfile.ZipFile(next((a/'RETURN').glob('*RECOVER*.zip'))) as z:assert not z.testzip() and any('audit_' in x for x in z.namelist())
 print(k,'verified')

