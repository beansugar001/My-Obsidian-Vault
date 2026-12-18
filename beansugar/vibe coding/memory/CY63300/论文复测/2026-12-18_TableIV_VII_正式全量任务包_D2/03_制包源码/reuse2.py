from pathlib import Path as P
import sys,os,subprocess as sp,shutil,tempfile,zipfile
d=P(P('validatedPath').read_text().strip())
for k in sys.argv[1:]:
 a=P(tempfile.mkdtemp(prefix='reuse'))/k
 with zipfile.ZipFile(k+'_D2.zip') as z:z.extractall(a.parent)
 src=next((d/k/'engine/out').glob('audit_*'))
 assert (src/'status.txt').read_text().startswith('audit completed')
 e=a/'engine';b=e/'out'/src.name;shutil.copytree(src,b)
 marker=next(b.glob('*.ok'));log=b/(marker.stem if k=='TIV' else marker.stem+'.log')
 log.write_text('corrupted')
 env=dict(os.environ,D2_CONT='1',PYTHONUTF8='1')
 sp.run([sys.executable,'-B','main.py' if k=='TIV' else 'run.py','audit'],cwd=e,env=env,check=True)
 y=next(p for p in (e/'out').glob('audit_*') if p!=b)
 cmds=(y/'commands.txt').read_text()
 assert cmds.count('REUSE')>0 and (y/log.name).read_text()!='corrupted'
 assert not any(log.name+'.ok' in x or str(marker) in x for x in cmds.splitlines() if x.startswith('REUSE'))
 f='continuous.csv' if k=='TIV' else 'all_IRQ.csv'
 assert (src/f).read_bytes()==(y/f).read_bytes()
 (P('evidence2')/k/'reuse.txt').write_text('AUDIT ONLY | reused=%d | invalidated=%s | summary identical\n'%(cmds.count('REUSE'),log.name)+cmds)
 print(k,cmds.count('REUSE'),log.name)

