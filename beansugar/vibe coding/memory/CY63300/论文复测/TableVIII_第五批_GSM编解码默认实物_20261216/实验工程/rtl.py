import common_rv32im_tools as T
from pathlib import Path as P
import json,os
os.chdir(P(__file__).resolve().parent)
T.WORK=P.cwd()
T.TB_DUAL_RTL_V=T.TB_DUAL_RTL_V.replace('rom_mem [0:4095]','rom_mem [0:16383]').replace("32'h4000)","32'h10000)").replace('4096; i = i + 1) rom_mem','16384; i = i + 1) rom_mem')
for k,v in T.compile_dual_rtl_vvp().items():
 p=P(k+'.out')
 j=T.run_rtl(v,P('short.hex'),0,53760-12,1300000,p,4096,1104)
 print(k,j,flush=True)
 b=T.load_hex_dump_bytes(p)
 assert j['ok'] and j['mb'][5]==1 and b[:33]==P('lib22_50f_enc_gsm.bin').read_bytes()[:33] and b[4096:]==P('lib22_50f_dec_pcm.bin').read_bytes()[:320]
 P(k+'.json').write_text(json.dumps(j))

