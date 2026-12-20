from pathlib import Path as P
import subprocess as sp,os,time,sys,shutil
os.chdir(P(__file__).parent)
jobs='cut_SEHTAG_CORE fixexpand_SEHTAG_SOC original_SEHTAG_CORE original_SEHTAG_SOC fixexpand_BASE_SOC fixlean_SEHTAG_SOC fixnodbg_BASE_SOC fixnodbg_SEHTAG_SOC expand_SEHTAG_SOC nodbg_SEHTAG_SOC lean_SEHTAG_SOC original_BASE_CORE original_BASE_SOC expand_BASE_SOC nodbg_BASE_SOC'.split()
def log(j):
 p=P(j)/'console.txt'
 return p.read_text(errors='ignore') if p.exists() else ''
def active():
 ps="@(Get-CimInstance Win32_Process -Filter 'Name=''python.exe''' | Where-Object { $_.CommandLine -match 'batch[.]py|control[.]py|recover[.]py' }).Count"
 return int(sp.check_output(['powershell.exe','-NoProfile','-Command',ps],text=True).strip())
while active():time.sleep(25)
time.sleep(180)
if P('recover.txt').stat().st_size or P('first_cut_SEHTAG_CORE').exists():sys.exit()
for cycle in range(500):
 if active()>0:
  time.sleep(25);continue
 time.sleep(10)
 if active()>0:continue
 missing=[j for j in jobs if 'SUCCESS ' not in log(j)]
 if not missing:break
 j=missing[0]
 if not log(j):time.sleep(20);continue
 if P('first_'+j).exists():print('SECOND FAILURE '+j,flush=True);jobs.remove(j);continue
 old=P(j)
 assert old.resolve().parent==P('D:/CYV19').resolve()
 old.rename(P('first_'+j))
 print('recover '+j,flush=True)
 sp.run([sys.executable,'batch.py',j.replace('_',':',1)])
 sp.run([sys.executable,'archive.py'])
print('end',[j for j in jobs if 'SUCCESS ' not in log(j)],flush=True)

if not P('recover.txt').stat().st_size and not P('clean_BASE_SOC').exists():
 exec(P('finalrun.py').read_text().split('time.sleep(20)')[1])
