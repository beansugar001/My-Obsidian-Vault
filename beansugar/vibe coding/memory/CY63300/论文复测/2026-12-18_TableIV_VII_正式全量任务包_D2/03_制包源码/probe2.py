from pathlib import Path as P
import zipfile,tempfile,subprocess as sp,os
d=P(tempfile.mkdtemp(prefix='probe'))
(d/'sitecustomize.py').write_text("""import sys,os
def record(kind,args):
 if kind=='subprocess.Popen' and sys.argv[-1:] == ['run'] and args[0]=='vvp' and '+ROM=' in args[1]:
  print('CONTROLLED STOP BEFORE FIRST FORMAL VVP',args[1],flush=True)
  raise RuntimeError('INTENTIONAL PROBE ONLY')
sys.addaudithook(record)
""")
for k in ['TIV','TVII']:
 with zipfile.ZipFile(k+'_D2.zip') as z:z.extractall(d)
 a=d/k/'engine'
 dst=P('evidence2')/k/'formal_dispatch_probe.txt'
 with dst.open('wb') as f:
  rc=sp.call(['python','-X','utf8','-B','-c',"""import sys,subprocess,runpy
real=subprocess.run
def gate(command,*a,**kw):
 if any(str(x).startswith('+ROM=') for x in command):
  print('CONTROLLED STOP BEFORE FIRST FORMAL VVP',command,flush=True)
  raise RuntimeError('INTENTIONAL PROBE ONLY')
 kw['timeout']=15
 return real(command,*a,**kw)
subprocess.run=gate
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
""",'main.py' if k=='TIV' else 'run.py','run'],cwd=a,stdout=f,stderr=sp.STDOUT)
 assert rc and 'CONTROLLED STOP' in dst.read_text()
 b=next((a/'out').glob('run_*'))
 if k=='TIV':
  s=(b/'SEHTAGLDMetahit.S').read_text()
  assert '100000' in s and '1000' in s
  with dst.open('a') as f:f.write(s)
 else:assert '+TARGET_IRQS=100000' in dst.read_text() and '+PERIOD=100000' in dst.read_text()
 print(k,'formal compile + dispatch inspected; no results produced')

