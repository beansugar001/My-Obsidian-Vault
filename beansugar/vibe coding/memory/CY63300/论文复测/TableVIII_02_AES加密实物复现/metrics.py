from pathlib import Path as P
import re,json,csv,os,hashlib,struct
os.chdir(P(__file__).resolve().parent)
r=P('board_runs/20261214_153138_208341')
B=16384*140
sha=lambda b:hashlib.sha256(b).hexdigest()
rows=[]
def record(source,size,n,t,condition):
 u=t/(size*n) if t else None
 rows.append(dict(source=source,bytes_per_pass=size,passes=n,cycles=t,cycles_per_byte=u,MB_s_16MHz=16/u if u else None,delta_pct=(u/24-1)*100 if u else None,condition=condition))
record('Table VIII',16384,140,B*24,'implied')
for x in csv.DictReader(open('compiler.csv')):
 record(x['version'],128,1,int(x['cycles']),'suite RTL')
for core in ['std','tag']:
 times=[]
 for n,size in [(1,16),(1,32),(1,128),(1,16384),(2,16384),(3,16384)]:
  log=P(f'r{n}_{size}{core}.log').read_text()
  t=int(re.search(r'PASS cycles=(\d+)',log)[1])
  record(core,size,n,t,'RTL full ciphertext')
  if size==16384:times.append(t)
 x,y,z=times
 assert y-x==z-y
 predict=x+139*(y-x)
 record(core,16384,140,predict,'extrapolation only')
 for size in [16,128]:
  t=int(re.search(r'PASS cycles=(\d+)',P(f'r1_{size}{core}_ports.log').read_text())[1])
  record(core+' independent ports',size,1,t,'RTL alternate testbench')
if (r/'restore_completed.json').exists():
 orig=(r/'preflight_flash/readback.bin').read_bytes()
 fw=P('r140_16384.bin').read_bytes()
 assert len(orig)==65536 and orig==(r/'restore/restored_image/readback.bin').read_bytes()
 assert (r/'diagnostic_image/readback.bin').read_bytes()==fw+orig[len(fw):]==(r/'before_restore_flash/readback.bin').read_bytes()
 restore=json.loads((r/'restore/result.json').read_text())
 assert restore['runtime_baseline'] and len(restore['samples'])==2
 if (r/'measurement.json').exists():
  m=json.loads((r/'measurement.json').read_text())
  print(m['checks'])
  record('CY63300',16384,140,m['delta'] if m['accepted'] else None,'PASS' if m['accepted'] else 'INVALID')
 else:record('CY63300',16384,140,None,'capture incomplete')
with open('result.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
P('result.json').write_text(json.dumps(rows,indent=2))
print(rows[-1])
