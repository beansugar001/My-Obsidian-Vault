from pathlib import Path as P
import re,zipfile,csv,shutil,hashlib
a=P('waveD4');d=P('D4_wave_evidence');d.mkdir(exist_ok=True)
for p in [P('waveD4.py'),P('vcdD4.py'),a/'TIV_D4/engine/tb.v',a/'TIV_D4/engine/commands.txt',a/'windows.csv']:shutil.copy(p,d)
for r in csv.DictReader((a/'windows.csv').open()):
 p=a/(r['case']+r['N']+'.log')
 for f in [p,p.with_suffix('.zip')]:shutil.copy(f,d)
 t=p.read_text();start,end=map(int,re.findall(r'STALL\s+(\d+)',t))
 names={};values={};c=0;counts=[0,0,0];ticks=[]
 with zipfile.ZipFile(p.with_suffix('.zip')) as z:
  for line in z.read('micro.vcd').decode().splitlines():
   if line.startswith('$var'):
    f=line.split();names[f[3]]=f[4]
   elif line and line[0] in '01xz':
    k=names[line[1:]]
    if line[0]=='1' and k=='clk' and values.get('rst')=='1':
     c+=1
     if values['freeze']=='1':
      counts[int(c>=start)+int(c>=end)]+=1;ticks.append(c)
    values[k]=line[0]
 assert counts==[int(r[x]) for x in ('pre','loop','tail')],(p,c,counts)
 print(p.name,counts,ticks[:12])
 (d/(p.stem+'_ticks.txt')).write_text(str(ticks))
src=P(P('where_single4').read_text())/'engine/SEHTAGLWhit_C.log'
shutil.copy(src,d/'XSim_D4_100000.log')
assert 'pre=10 ' in src.read_text() and 'n=100000 ' in src.read_text() and 'stalls=0 ' in src.read_text()

