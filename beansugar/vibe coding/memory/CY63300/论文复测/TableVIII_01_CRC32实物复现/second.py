from pathlib import Path as P
import os,subprocess as sp,sys,json,time
os.chdir(P(__file__).resolve().parent)
first=P('board_runs/20261214_143750_428778')
def run(*args):
 sp.run([sys.executable,*args],check=True)
if __name__=='__main__':
 if not (first/'restore_completed.json').is_file():raise RuntimeError('First recovery not complete')
 run('audit.py')
 if len(list(P('board_runs').iterdir()))!=1:raise RuntimeError('Second run exists')
 for line in P('offline.sha256').read_text(encoding='utf-8-sig').splitlines():
  import hashlib
  h,name=line.split(' ',1)
  if hashlib.sha256(P(name).read_bytes()).hexdigest()!=h.lower():raise RuntimeError(name)
 run('device.py','preflight')
 r,=[x for x in P('board_runs').iterdir() if x!=first]
 if (r/'preflight_flash/readback.bin').read_bytes()!=(first/'preflight_flash/readback.bin').read_bytes():raise RuntimeError('backup changed')
 run('device.py','program',r.name)
