from pathlib import Path as P
import json,os
import common_rv32im_tools as T
T.WORK=P.cwd()
for name,v in T.compile_dual_rtl_vvp().items():
 p=P(name+'.out')
 x=T.run_rtl(v,P('short.hex'),0,7168-12,550000,p,4096,2048)
 print(name,x,flush=True)
 P(name+'.json').write_text(json.dumps(x))
 assert x['ok'] and x['mb'][5]==1 and T.load_hex_dump_bytes(p)==P('reference.bin').read_bytes()

