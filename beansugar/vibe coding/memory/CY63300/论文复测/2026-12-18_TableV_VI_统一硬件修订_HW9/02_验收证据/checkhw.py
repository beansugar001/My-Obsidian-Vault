from pathlib import Path as P
import hashlib,zipfile,json,csv,io
d=P('hwtest')
sha=lambda b:hashlib.sha256(b).hexdigest()
common=[]
for role in ['VI','V']:
 t=d/role;p=next(t.glob('Table*.zip'));q=next(t.glob('RETURN*.zip'))
 a=(t/'accept.log').read_text()
 assert sha(p.read_bytes()) in a and all(c+' 0' in a for c in ['CHECK','SMOKE','COLLECT'])
 with zipfile.ZipFile(p) as z,zipfile.ZipFile(q) as f:
  assert not z.testzip() and not f.testzip()
  m=json.loads(z.read('manifest.json'))
  assert all(sha(z.read(k))==sha(f.read(k))==v for k,v in m.items())
  common.append({k:v for k,v in m.items() if k not in ['role','TASK.md']})
  assert f.read('status.txt').startswith(b'smoke completed')
  ids=['BASE_CORE','SEHTAG_CORE']+(['BASE_SOC','SEHTAG_SOC'] if role=='V' else [])
  for i in ids:assert ('SUCCESS '+i+' elab').encode() in f.read(i+'/elab.log')
  if role=='V':
   assert b'BLACKBOX_COUNT 0' in f.read('BASE_CORE/synth.log')
   print(f.read('resources_by_stage.csv').decode('utf-8-sig'))
  else: assert b'rejected' in f.read('rejected.txt')
  print(p.name,sha(p.read_bytes()),len(m),len(ids),'PASS')
assert common[0]==common[1]
print('Common entries',len(common[0]))
assert len((d/'regression/result.txt').read_text().splitlines())==7
for n in ('BASE_CORE','SEHTAG_CORE'):
 for x in P('HW9/'+n+'.lst').read_text().split():
  assert P('HW9/'+x).read_bytes()==P('V7/'+x).read_bytes()
assert P('HW9/config.txt').read_bytes()==P('IV9/config.txt').read_bytes()
print('Core files match R7 and config matches IV9')

