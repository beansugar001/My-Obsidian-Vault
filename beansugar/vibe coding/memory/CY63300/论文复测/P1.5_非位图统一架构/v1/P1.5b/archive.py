from pathlib import Path
import zipfile,csv
d=Path(__file__).parent
p=Path('D:/CY_SIM/P15b01')
with zipfile.ZipFile(d/'XSim.zip','w',8) as z:
 for f in p.rglob('*'):
  if f.is_file() and (f.parent==p or f.parent.name in ('rtl','fail01')):z.write(f,f.relative_to(p))
with zipfile.ZipFile(d/'XSim.zip') as z:
 assert z.testzip()==None
 rows=[x.split() for x in z.read('sim.txt').decode(errors='ignore').splitlines() if x.startswith('OBS')]
 assert len(rows)==128
 with (d/'pairs.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow('live addr empty raw net freeze'.split())
  for i,(a,b) in enumerate(zip(rows[::2],rows[1::2])):
   delta=lambda r:int(r[5])-int(r[4])
   assert a[2:4]==a[4:6] and b[2:4]==b[4:6] and int(b[9],16)==0x20000000+i*16
   w.writerow([i,b[9],delta(a),delta(b),delta(b)-delta(a),b[6]])
