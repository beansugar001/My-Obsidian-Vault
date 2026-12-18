from pathlib import Path as P
import zipfile,tempfile,subprocess as sp,os,sys
a=P(tempfile.mkdtemp())
with zipfile.ZipFile('TIV_D7_release.zip') as z:z.extractall(a)
a=a/'TIV_D7'
P('tested7i').write_text(str(a))
sys.exit(sp.call([sys.executable,'-B','-X','utf8','engine/dispatch.py','audit','icarus'],cwd=a))
