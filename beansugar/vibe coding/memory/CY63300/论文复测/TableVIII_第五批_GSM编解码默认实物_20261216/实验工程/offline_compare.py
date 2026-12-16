from pathlib import Path as P
import os,sys,shutil,json,ast
os.chdir(P(__file__).resolve().parent)
sys.path.insert(0,str(P.cwd()))
import common_rv32im_tools as T
s=P("build.py").read_text(encoding="utf-8-sig")
for mode in ['unmodified_access','store_only','word_O2']:
 d=P(mode);d.mkdir(exist_ok=True)
 for n in ['libgsm_port','common_rv32im_tools.py','gsm_vectors_50f.h','lib22_50f_enc_gsm.bin','lib22_50f_dec_pcm.bin']:
  p=P(n)
  if p.is_dir():shutil.copytree(n,d/n,dirs_exist_ok=True)
  else:shutil.copy(n,d/n)
 a=s.replace("for base in [0,0x80000,0x100000]","for base in [0]").replace("assert a['all_ok']","assert a['tail_ok']")
 if mode=='unmodified_access':a=a.replace("ops=[f'addi t3","return m[0]\n  ops=[f'addi t3")
 if mode=='store_only':a=a.replace("ops=[f'addi t3","if op.startswith('l'):return m[0]\n  ops=[f'addi t3")
 if mode=='word_O2':a=a.replace("'-Os'","'-O2'")
 (d/'build.py').write_text(a,encoding='utf8')
 import subprocess
 with (d/'run.log').open('w') as f:r=subprocess.run([sys.executable,'-X','utf8','build.py'],cwd=d,stdout=f,stderr=subprocess.STDOUT)
 print(mode,r.returncode,flush=True)
 if r.returncode==0:
  x=json.loads((d/'full0.iss').read_text())
  print([x['ex'][k]/400 for k in ('0','4')],flush=True)
