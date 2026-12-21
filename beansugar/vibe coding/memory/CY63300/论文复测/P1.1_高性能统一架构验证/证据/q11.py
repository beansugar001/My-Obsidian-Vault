from pathlib import Path as P
import time,traceback
s=P('src/go.py').read_text()
s=s.replace("fw=intro+''.join",r"fw=intro+' li x6,0x20008000\n'+''.join").replace('+alloc for j in range(ws)',r"+alloc+f' sw x25,{4*j}(x6)\n' for j in range(ws)").replace('li x6,0x20000000','li x6,0x20008000').replace('addi x5,x6,{j*16}','lw x5,{j*4}(x6)')
P('src/pid.py').write_text(s)
import sys
sys.path.insert(0,'src')
from pid import run
for c in [256,64,128,512]:
 for t,w in [('M4',4),('M16',16),('M32',32),('BM16',0)]:
  a=t if c==256 else t+'_'+str(c)
  for i in range(900):
   if P(a+'_random/DONE').exists():break
   time.sleep(1)
  if P(a+'_pid').exists():continue
  try:run(a+'_pid',3,2048,c,w,8,3,64,'random')
  except Exception:
   traceback.print_exc()
   if t=='M4':break
