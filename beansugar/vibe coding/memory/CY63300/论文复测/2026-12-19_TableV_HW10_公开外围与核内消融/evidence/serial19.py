from pathlib import Path as P
import subprocess as sp,sys,shutil,time,os
os.chdir('D:/CYV19')
def log(t):
 with open('serial19.log','a') as f:print(time.ctime(),t,file=f)
def run(*args):return sp.run([sys.executable,*args]).returncode
jobs='clean_BASE_SOC cut_SEHTAG_CORE clean_SEHTAG_SOC cleancut_SEHTAG_SOC fixexpand_SEHTAG_SOC fixlean_SEHTAG_SOC fixnodbg_SEHTAG_SOC expand_SEHTAG_SOC nodbg_SEHTAG_SOC lean_SEHTAG_SOC'.split()
def ok(p):
 f=p/'console.txt'
 if not f.exists():return False
 s=f.read_text(errors='ignore')
 return 'SUCCESS ' in s and 'BLACKBOX_COUNT 0' in s and (p/'synth.rpt').exists()
if not P('lean').exists():
 shutil.copytree('expand','lean')
 shutil.copy('cut/rtl/tinyriscv.v','lean/rtl/tinyriscv.v')
for j in jobs:
 p=P(j)
 if p.exists() and not ok(p) and not P('first_'+j).exists():p.rename('first_'+j)
for j in jobs:
 if P(j).exists():continue
 log('start '+j)
 proc=sp.Popen([sys.executable,'batch.py',j.replace('_',':',1)])
 time.sleep(3)
 run('archive.py')
 proc.wait()
 log(('success ' if ok(P(j)) else 'incomplete ')+j)
 run('archive.py')
log('end')
