from pathlib import Path as P
import zipfile,tempfile
root=P.cwd()
a=root/'V11recheck/TV11/engine/main.py'
exec(a.read_text().split('act=sys.argv')[0].replace('P(__file__)','a'))
ds=[p for p in P('D:/CYV19').glob('*_*') if (p/'synth.rpt').exists()]
for p in ds: print(p.name,parse(p))
assert len(ds)==9
with tempfile.TemporaryDirectory(dir=root) as tmp:
 W=P(tmp);d=W/'unit';d.mkdir()
 write(d/'synth.rpt',re.sub(r'(\| Block RAM Tile\s*\|)\s*\d+',r'\g<1> 0.5',read(E/'fixture/synth.rpt')))
 assert parse(d)[3]==0.5
 for f in ['synth.dcp','console.log','synth_h.rpt']:write(d/f,'TEST ONLY')
 mark=W/'unit.json';write(mark,json.dumps(dict(dir='unit',hash=key(d),sig='test')))
 assert valid(mark,'test')==d and not valid(mark,'other')
 write(d/'console.log','changed');assert not valid(mark,'test')
 write(mark,'{');assert not valid(mark,'test')
 print('BRAM decimal and resume unit tests OK')
for z in (R/'RETURN').glob('*.zip'):
 with zipfile.ZipFile(z) as zz:
  assert zz.testzip()==None
  for k,b,n in [('cpu.log',b'PASS SIX DEVICES',8),('codec.log',b'CODEC_OK',1),('depth.log',b'DEPTH_OK',2)]:
   assert sum(b in zz.read(x) for x in zz.namelist() if x.endswith(k))==n
  print('verified',z.name)
zipfile.ZipFile(root/'TV11_1.zip').extractall(root/'v11badtest')

