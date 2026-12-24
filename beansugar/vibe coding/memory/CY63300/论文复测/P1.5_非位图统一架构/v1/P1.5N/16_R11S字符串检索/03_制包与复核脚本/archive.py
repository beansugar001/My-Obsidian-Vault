from pathlib import Path
import time,sys,shutil,os,hashlib,json,zipfile,subprocess,re
from datetime import datetime
assert __debug__
here=Path(__file__).resolve().parent
# Installed under Obsidian/16_R11S字符串检索/03_制包与复核脚本
base=here.parent
pkg=base/'01_发给Gemini/R11S_Stringsearch.zip'
loc=Path('D:/sim/R11S')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def copy(f,d):
    if not d.exists():
        with d.open('xb') as fp:fp.write(f.read_bytes())
    if sha(f)!=sha(d):raise RuntimeError('copy conflict: '+str(d))
if len(sys.argv)!=3:raise SystemExit('usage: archive.py RETURN_ZIP CONSOLE_LOG')
ret,log=map(lambda v:Path(v).resolve(),sys.argv[1:])
if ret.parent!=loc/'RETURN' or not re.fullmatch(r'RETURN_R11S_[A-Z_]+_\d{8}_\d{6}_\d+\.zip',ret.name):
    raise SystemExit('unexpected return path')
if log.parent!=loc.parent or not re.fullmatch(r'R11S_run_\d{8}_\d{6}\.log',log.name):
    raise SystemExit('unexpected log path')
assert sha(pkg)==(pkg.parent/'SHA256SUMS.txt').read_text().split()[0]
out=base/'05_正式回传'/ret.stem.replace('RETURN_R11S_','')
out.mkdir(parents=True,exist_ok=True)
for f in (ret,log):copy(f,out/f.name)
print('RETURN',out/ret.name,sha(ret),flush=True)
status=subprocess.run([sys.executable,'-B',str(here/'review_return.py'),str(pkg),str(out/ret.name)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
txt=status.stdout.decode('utf-8',errors='replace')
print(txt)
with (out/('replay_'+str(time.time_ns())+'.txt')).open('x',encoding='utf8') as h:h.write(txt)
if status.returncode:raise SystemExit('raw files archived, not accepted as FULL_DONE')
for n in ['metrics.csv','summary.json','comparison.csv']:
    with zipfile.ZipFile(ret) as a:raw=a.read(ret.stem+'/'+n)
    if not (out/n).exists():
        with (out/n).open('xb') as fp:fp.write(raw)
    assert (out/n).read_bytes()==raw
print('FULL_DONE and replay PASS')
