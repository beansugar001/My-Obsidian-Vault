from pathlib import Path as P
import ast,json,subprocess as sp
import common_rv32im_tools as T
T.WORK=P.cwd()
f=P('full.bin').read_bytes()
assert f.count(bytes.fromhex('1307a00f'))==2
b=f.replace(bytes.fromhex('1307a00f'),bytes.fromhex('13072000'))
assert [i for i in range(0,len(b),4) if f[i:i+4]!=b[i:i+4]]==[0x500,0x760]
T.write_hex_words(b,P('loop2.hex'),16384)
for name,v in T.compile_dual_rtl_vvp().items():
 p=P(name+'.pair.out')
 x=T.run_rtl(v,P('loop2.hex'),0,len(b)-12,1000000,p,4096,2048)
 print(name,x['ok'],x['ex'][0]/2,x['ex'][4]/2,flush=True)
 P(name+'.pair.json').write_text(json.dumps(x))
 assert x['ok'] and x['mb'][5]==1 and T.load_hex_dump_bytes(p)==P('reference.bin').read_bytes()
