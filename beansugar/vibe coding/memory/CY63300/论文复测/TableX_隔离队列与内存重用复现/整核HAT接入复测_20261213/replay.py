import sys,subprocess,os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
if not __debug__:raise RuntimeError('Run without -O')
if Path('C').exists() or Path('D').exists():raise RuntimeError('Please use a fresh copy without C and D')
for args in [('go.py','C','1000'),('go.py','D','1000'),('depth.py','C','D'),('check.py','C','D')]:
 subprocess.run([sys.executable,'-B',*args],check=True)
for name in ['stats.csv','access.csv','timing.csv']:
 assert (Path('A')/name).read_bytes()==(Path('C')/name).read_bytes(),name
print('Archived results verified')
