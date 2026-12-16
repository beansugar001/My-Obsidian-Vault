# Isolated in-memory test of the actual 3-page erasure and restoration control flow.
import ast,hashlib
from pathlib import Path as P
os=None
src=ast.parse(P('device.py').read_text('utf8'))
orig=next(P('../VIII14/board_runs').glob('*/preflight_flash/readback.bin')).read_bytes()
assert hashlib.sha256(orig).hexdigest()=='08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a'
assert orig[512:1536]==b'\xff'*1024
image=P('r140_16384.bin')
page=image.read_bytes()
run=tcl=single=journal=image
class Recovery:
 def restore(self,original,template):
  assert cur[512:]==original[512:]
  cur[:512]=original[:512]
class Mock:
 recovery=Recovery()
 def run_phase(self,folder,tcl,image,label,phase,length,trigger=0,sentinel=None):
  if phase=='snapshot':return bytes(cur)
  assert phase=='erase' and trigger in [0,512,1024]
  k,w=sentinel
  assert trigger<=k<trigger+512 and cur[k:k+4]==w.to_bytes(4,'little')
  cur[trigger:trigger+512]=b'\xff'*512
  return bytes(cur[:length])
hw=cold=Mock()
for fn in src.body:
 if isinstance(fn,ast.FunctionDef) and fn.name in ['check','snapshot','erase','restore']:
  exec(compile(ast.Module(body=[fn],type_ignores=[]),'device.py','exec'))
cur=bytearray(orig)
assert erase(run,0,orig[:1536])==b'\xff'*1536
for n in range(0,len(page)+1,4):
 cur=bytearray(page[:n]+b'\xff'*(1536-n)+orig[1536:])
 restore()
 assert cur==orig
print('PASS simulation only, 384 interrupted/complete word-aligned program lengths: backup fully matched')
cur[1536]^=1
try:restore()
except RuntimeError:print('PASS outside range anomaly stopped restore')
else:raise AssertionError()
