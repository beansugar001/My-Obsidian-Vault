import os,sys,json,csv,random,subprocess as sp,gzip,struct,statistics,hashlib
from pathlib import Path as P
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
os.chdir(P(__file__).resolve().parent)
from cases import *
def compile_cmd(s,log):
 with P(log).open('w') as f:
  print(s,file=f,flush=True);sp.run(s.split(),stdout=f,stderr=sp.STDOUT,check=True,timeout=120)
regs=[8,9]+list(range(12,26))
def fw(key,b):
 src=P('B10080.S').read_text().split(' li t0,24')[0]
 body=''.join(f'    LDMETA t2,x{regs[i]}\n' for i in b)
 s=src+f""" li t0,{warm//len(b)}
11:
{body}
 addi t0,t0,-1
 bnez t0,11b
 li t0,{N//len(b)}
 li x31,1
10: addi t0,t0,-1
 bnez t0,10b
 li x31,2
 li t0,{N//len(b)}
 li x31,3
20:
{body}
 addi t0,t0,-1
 bnez t0,20b
 li x31,4
 li x29,0
 bne t2,x{regs[b[-1]]},28f
 li x29,1
28: li x28,{N}
 mv x27,t2
 li x31,5
99: j 99b
"""
 a='cpu/'+key;P(a+'.S').write_text(s)
 compile_cmd(f'riscv-none-embed-gcc -nostdlib -march=rv32im -mabi=ilp32 -Wl,-Ttext=0,-e,_start -o {a}.elf {a}.S',a+'.gcc')
 compile_cmd(f'riscv-none-embed-objcopy -O binary {a}.elf {a}.bin',a+'.obj')
 compile_cmd(f'riscv-none-embed-objdump -d {a}.elf',a+'.dis')
 P(a+'.hex').write_text(''.join('%08x\n'%x for x, in struct.iter_unpack('<I',P(a+'.bin').read_bytes())))

if __name__=="__main__":
 P("cpu").mkdir(exist_ok=True)
 for k,b in make(16).items():fw(k,b)
