from pathlib import Path
import sys,subprocess,datetime,hashlib
here=Path(__file__).resolve().parent
base=Path(sys.argv[1] if len(sys.argv)>1 else 'TableX_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')).resolve()
base.mkdir(parents=True,exist_ok=False)
def execute(script,*args):
 cmd=[sys.executable,'-B',str(here/(script+'.py')),*map(str,args)]
 print(subprocess.list2cmdline(cmd),flush=True)
 subprocess.run(cmd,check=True)
a,b,z=[base/k for k in ('roundA','roundB','audit')]
for p in (a,b):
 execute('run',p)
 execute('extra',p,'native0','native3','h3only','h4only','pair34','cpu','wrap')
 for name in ('r6','negative','span','mixed'):execute(name,p)
execute('audit',a,b,z)
execute('finalcheck',a,b,z)
(base/'SHA256.txt').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(base))+'\n' for p in sorted(base.rglob('*')) if p.is_file()),encoding='utf8')
print(base)
