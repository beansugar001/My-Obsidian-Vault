from pathlib import Path
import csv,zipfile,hashlib
root=next(p for p in Path(__file__).resolve().parents if p.name=='论文复测')
out=Path(__file__).parent
files=[]
def find(pattern):
 p,=root.glob(pattern);files.append(p);return p
def check(c,start,live):
 # Contiguous live prefix, no injected masks
 for g in range(c//4):
  for lane in range(4):
   idx=(start+4*g+lane)%c
   if idx>=live:return idx,g+1
 return None,c//4
rows=[]
for c in (64,128,256,512):
 base='P1.2*/证据/M32'+('_'+str(c) if c!=256 else '')+'_fill/'
 fw=find(base+'fw.S').read_text()
 assert 'li x18,16' in fw and 'li x19,5' in fw and '.insn' in fw
 ev=list(csv.DictReader(find(base+'events.csv').open()))
 assert len(ev)==c
 for j,r in enumerate(ev):
  assert int(r['addr'],16)==0x20000000+j*16 and int(r['live'])==j and int(r['q'])==0 and int(r['alloc'])==1
  assert check(c,0,j)==(j,1+j//4) and check(c,j,j)==(j,1)
 assert check(c,0,c)[0] is None
 for pct in [50,75,90,99]:
  j=min(c-1,(c*pct+50)//100)
  rows.append([c,pct,j,100*j/c,ev[j]['addr'],check(c,0,j)[1],check(c,j,j)[1]])
with (out/'预填推演.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow('capacity target_pct live actual_pct next_addr_history A_groups_model B_groups_model'.split());w.writerows(rows)
z=zipfile.ZipFile(find('P1.4f*/*.zip'))
def src(path):return z.read('merged/'+path).decode(errors='replace')
assert 'dut.sec_stall_cnt-tot0' in src('end.vh')
assert "12'hb00 ? u_csr_reg.cycle" in src('rtl/tinyriscv.v')
assert "cycle <= cycle + 1'b1" in src('rtl/csr_reg.v')
for c in (64,128,256,512):
 ev=list(csv.DictReader(z.read(f'{c}_layout/events.csv').decode().splitlines()))
 assert len(ev)==1540 and all(int(r['csr_delta'])==int(r['freeze'])==int(r['finish'])-int(r['start']) for r in ev)
for file in ['hat_exhaustion.c','perf_counter.h','quarantine_saturation.c']:
 find('2026-12-20_TableX*/01*/公开工程/**/'+file)
with (out/'证据SHA256.txt').open('w',encoding='utf8') as f:
 for p in files+[Path(__file__),out/'预填推演.csv']:
  h=hashlib.sha256()
  with p.open('rb') as b:
   for x in iter(lambda:b.read(1048576),b''):h.update(x)
  print(h.hexdigest(),p.relative_to(root),file=f)
print('OK',len(rows),[r[5] for r in rows])

