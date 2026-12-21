from pathlib import Path as P
s=P('src/p13.py').read_text()
s=s.replace('  if kind==2:',r'''   if trace=='rotate':
    assert n==1024
    def unit(reg):
     return ' li x31,40\n .insn r 0x0b,2,0,x0,x25,x0\n'+alloc+f' li x31,41\n sw t4,0(x{reg})\n li x31,42\n sw t3,0(x25)\n lw x26,0(x25)\n sw t5,0(x25)\n lw x27,0(x25)\n addi x20,x20,-1\n mv x{reg},x25\n'
    regs=[9,10,11,12,13,14,15,16,8]
    fw=fw.split(' li x20,1023')[0]+' mv x8,x25\n li x20,1017\n2:\n'+''.join(unit(i) for i in regs)+' bnez x20,2b\n li x20,6\n'+''.join(unit(i) for i in regs[:6])+end
  if kind==2:''')
P('src/rotate.py').write_text(s)
import sys
sys.path.insert(0,'src')
from rotate import run
for name,w in [('M32',32),('BM32',0)]:
 if not P(name+'_256_rotate').exists():run(name+'_256_rotate',1,1024,256,w,8,3,16,'rotate')
