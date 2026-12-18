from pathlib import Path as P
import tempfile,zipfile,subprocess as sp,os,shutil
t=P('deliveryD1/TVII')
d=P(tempfile.mkdtemp(prefix='recTest'))
with zipfile.ZipFile(t/'TVII_D1.zip') as z:z.extractall(d)
a=d/'TVII'; run=a/'engine/out/run_12345';run.mkdir(parents=True)
(run/'status.txt').write_text('started')
(run/'example.log').write_text('TEST ONLY - interruption recovery test')
with (t/'recover-test.txt').open('w') as f:sp.run(['cmd','/c','03_RECOVER.cmd'],cwd=a,env=dict(os.environ,CY_BATCH='1'),stdout=f,check=True)
with zipfile.ZipFile(next((a/'RETURN').glob('*INCOMPLETE*.zip'))) as z:
 assert z.read('example.log').startswith(b'TEST ONLY')
print('interrupted fixture retained')

