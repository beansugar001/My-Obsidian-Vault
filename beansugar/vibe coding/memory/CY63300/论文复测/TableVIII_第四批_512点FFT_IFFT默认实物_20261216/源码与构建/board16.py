from pathlib import Path as P
import sys,json,hashlib
sys.dont_write_bytecode=True
import batch3_board_runner as br
br.WORK=P('D:/Temp/FFTboard16')
base=P(__file__).resolve().parent
im=base/'full.bin'
assert br.sha256_bytes(im.read_bytes())=='650c8c29d4867bb3099a2d3fc6aa2fc334049fcba23f48f5535bb73cb36cda24'
br.TASKS={'fft':dict(bin=im,size=7680,pages=15,magic=0x46541211,park_off=7668,extra_dumps=[('OUTS',0x20004000,2048,'outputs.bin'),('ITERS',0x20006000,1000,'iters.bin')])}
a=sys.argv[1]
runs=br.WORK/'fft/board_runs'
if a in ['program','preflight']:
 assert json.loads((base/'full.json').read_text())['all_ok']
 for k in ['tinyriscv_std','fanglongrui_tag']:
  rr=json.loads((base/(k+'.json')).read_text())
  assert rr['ok'] and rr['mb']['5']==1
if a=='program':
 ids=sorted(x for x in runs.iterdir() if x.is_dir())
 assert len(ids)>=2 and ids[-1].name==sys.argv[3]
 for x in ids[-2:]:
  assert br.sha256_bytes((x/'preflight_flash/readback.bin').read_bytes())==br.EXPECTED_V2C_SHA
  assert json.loads((x/'batch3_preflight_meta.json').read_text())['extra_pages_blank_ff']
br.main()
