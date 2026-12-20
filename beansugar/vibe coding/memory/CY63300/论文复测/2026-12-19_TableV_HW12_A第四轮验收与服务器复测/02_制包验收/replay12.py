from pathlib import Path as P
import subprocess as sp,json,re
for g in ['G01','G15','both']:
 d=P('A12local')/g
 if g=='both':
  import shutil
  shutil.copytree(d.parent/'G01',d,dirs_exist_ok=True)
  shutil.copy('HW12build/TV12/engine/both/rtl/tinyriscv.v',d)
 cmd=json.loads((d/'args.txt').read_text())
 with (d/'replay.log').open('w') as f:
  def run(args):
   s=sp.run(args,cwd=d,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=200);f.write(str(args)+'\n'+s.stdout.decode(errors='replace'));f.flush();assert s.returncode==0
   return s.stdout.decode(errors='replace')
  run(cmd)
  for wl in ['hat_sehtag','mc_sehtag','crc32','aes128']:
   s=run(['vvp','-n','reg.vvp','+ROM='+wl+'.hex','+VER='+g,'+WL='+wl,'+HALF_NS=10','+MAXCYC=300000'])
   print(g,[x for x in s.splitlines() if 'SUMMARY' in x],flush=True)

