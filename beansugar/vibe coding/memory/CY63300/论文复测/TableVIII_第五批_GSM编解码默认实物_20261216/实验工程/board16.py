from pathlib import Path as P
import sys,json,hashlib
sys.dont_write_bytecode=True
import gsm_runner as br
br.WORK=P('D:/Temp/GSM16')
base=P(__file__).resolve().parent
im=base/'full.bin'
assert br.sha256_bytes(im.read_bytes())=='c556b9709e603fd8c948ec7dc0d679b1900392b18b1c2fc9dcb58e1453d36e84'
br.TASKS={'gsm':dict(bin=im,size=54272,pages=106,magic=0x47534d16,park_off=54260,extra_dumps=[('ENC',0x20004000,413,'enc.bin'),('DEC',0x20005000,4000,'dec.bin'),('ITERS',0x20009000,1600,'iters.bin')])}
a=sys.argv[1]
runs=br.WORK/'gsm/board_runs'
if a in ['program','preflight']:
 assert json.loads((base/'full.json').read_text())['all_ok']
 for k in ['tinyriscv_std','fanglongrui_tag']:
  rr=json.loads((base/(k+'.json')).read_text())
  assert rr['ok'] and rr['mb']['5']==1
 for b in [0,524288,1048576]:
  z=json.loads((base/('full'+str(b)+'.iss')).read_text())
  assert z['err']==0 and z['mb']['5']==1 and z['ex']['2']==z['ex']['6']==400
  raw=(base/('full'+str(b)+'.out')).read_bytes()
  assert raw[:1650]==(base/'lib22_50f_enc_gsm.bin').read_bytes() and raw[4096:20096]==(base/'lib22_50f_dec_pcm.bin').read_bytes()
if a=='program':
 ids=sorted(x for x in runs.iterdir() if x.is_dir())
 assert len(ids)>=2 and ids[-1].name==sys.argv[3]
 for x in ids[-2:]:
  assert br.sha256_bytes((x/'preflight_flash/readback.bin').read_bytes())==br.EXPECTED_V2C_SHA
  assert json.loads((x/'batch3_preflight_meta.json').read_text())['extra_pages_blank_ff']
br.main()
