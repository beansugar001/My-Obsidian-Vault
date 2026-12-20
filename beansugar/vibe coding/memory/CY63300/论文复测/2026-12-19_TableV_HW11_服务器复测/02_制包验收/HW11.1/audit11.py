import sys,zipfile,hashlib,subprocess as sp,os
from pathlib import Path as P
z=zipfile.ZipFile(sys.argv[1])
prefix='TV11/engine/'
names=set(z.namelist())
for line in z.read(prefix+'SHA256.txt').decode().splitlines():
 h,n=line.split('  ',1)
 assert hashlib.sha256(z.read('TV11/'+n)).hexdigest()==h
src=z.read(prefix+'main.py').decode()
exec('jobs='+src.split('jobs=')[1].splitlines()[0])
for j in jobs:
 s,k=j.split('.'); d=P(sys.argv[2]).resolve()/'TV11/engine'/s
 fs=(d/(k+'.lst')).read_text().split()
 for f in fs:assert prefix+s+'/'+f in names,f
 cmd=['iverilog','-g2005','-tnull','-s','soc_top' if k.endswith('SOC') else 'tinyriscv','-I','base' if k.startswith('BASE') else 'rtl']+['-D'+m for m in (d/'config.txt').read_text().split()]+fs
 a=sp.run(cmd,cwd=d,stdout=sp.PIPE,stderr=sp.STDOUT)
 print(j,a.returncode,a.stdout[:180] if a.returncode else '')
for k in ['no_debug','cut','compact','ram64']:
 print(k,[p.split('/full/')[-1] for p in names if '/full/' in p and z.read(p)!=z.read(p.replace('/full/',f'/{k}/'))])

