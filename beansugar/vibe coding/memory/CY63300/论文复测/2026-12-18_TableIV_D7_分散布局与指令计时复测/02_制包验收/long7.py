from pathlib import Path as P
import os,sys,zipfile,tempfile
p=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D7_release.zip') as z:z.extractall(p)
a=p/'TIV_D7'
P('long7where').write_text(str(a))
e=a/'engine';sys.path.insert(0,str(e))
__file__=str(e/'dispatch.py')
sys.argv=['dispatch.py','audit','xsim']
exec((e/'dispatch.py').read_text(encoding='utf8').split('try:main()')[0])
os.chdir(e)
design('SEHTAG',True)
for i in [11,6]:
 k=compile_c(False,i,100000,1000,'solo')
 check(sha(k+'.hex')==sha(a/'ROM_100k'/(k+'.hex')),k)
 log=P(k+'.log')
 sim('SEHTAG',k,log,True)
 q=parse(log,'SEHTAG',i,100000,1000,'solo')
 print(k,q['net']/100000,q['stalls']/100000,q['misses'],q['hits'],flush=True)
