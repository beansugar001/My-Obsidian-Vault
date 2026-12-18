from pathlib import Path as P
import zipfile,json,hashlib,csv,io
d=P('IV9final')
sha=lambda x:hashlib.sha256(x).hexdigest()
z=next(d.glob('IV9*.zip'))
a=(d/'accept.log').read_text()
assert all(x+' 0' in a for x in ['CHECK','SMOKE','COLLECT']) and sha(z.read_bytes()) in a
with zipfile.ZipFile(z) as f:
 m=json.loads(f.read('manifest.json'))
 assert all(sha(f.read(n))==h for n,h in m.items())
with zipfile.ZipFile(next(d.glob('RETURN*.zip'))) as f:
 assert not f.testzip() and all(sha(f.read(n))==h for n,h in m.items())
 def rows(n):return list(csv.DictReader(io.StringIO(f.read(n+'.csv').decode('utf-8-sig'))))
 assert len(rows('rounds'))==22 and len(rows('continuous'))==6 and len(rows('anchors'))==12
 assert rows('table_IV')==rows('table_IV_serial')
 for x in rows('rounds')+rows('continuous'):
  assert 'T4F20_RESULT' in f.read(x['log']).decode()
 for x in rows('anchors'):
  assert float(x['net'])==(int(x['gross'])-int(x['empty']))/int(x['N'])
 for x in rows('continuous'):
  assert float(x['net_pair'])==(int(x['gross'])-int(x['empty']))/int(x['N'])
  if x['mode']!='BASE':
   for op in ['alloc','free']:
    v=[y for y in rows('service_hist') if y['op']==op and x['mode']==y['mode'] and x['pinned']==y['pins']]
    assert abs(sum(int(y['cycles'])*int(y['count']) for y in v)/int(x['N'])-float(x[op+'_service']))<1e-8
 print(z,len(m),'files checked; 22 single entries, 6 pairs; histogram matches; VCD',len([n for n in f.namelist() if n.endswith('.vcd')]))

