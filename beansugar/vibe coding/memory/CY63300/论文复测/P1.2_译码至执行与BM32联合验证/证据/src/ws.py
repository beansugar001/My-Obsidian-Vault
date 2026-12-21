from extra import *
def make(num,mc,pol,name):
 os.mkdir(name);os.chdir(name)
 try:
  def cmd(*args):
   with open('console.log','a') as l:
    print(*args,file=l,flush=True);sp.run(args,stdout=l,stderr=sp.STDOUT,check=True,timeout=5400)
  fw='.option norvc\n.section .text\n.globl _start\n_start:\n li t0,300\n1: addi t0,t0,-1\n bnez t0,1b\n li x31,1\n li x26,32\n'
  for i in range(16):
   fw+=f' li x27,{15 if pol==4 and i<2 else 3}\n .insn r 0x0b,1,0,x{i+8},x26,x27\n li x6,{i}\n sw x6,0(x{i+8})\n'
  def code(n):
   def ins(i):
    j=i%16 if pol==3 else i//2%2 if i%2==0 else 2+i//2%14
    return f' lw x24,0(x{8+j})\n add x25,x25,x24\n'
   return f' li x5,{n//224}\n2:\n'+''.join(ins(i) for i in range(224))+' addi x5,x5,-1\n bnez x5,2b\n'+''.join(ins(i) for i in range(n%224))
  fw+=' li x25,0\n'+code(10000)+' li x25,0\n li x31,2\n'+code(num)+' li x31,99\n9: j 9b\n'
  P('fw.S').write_text(fw)
  gcc=next(x for x in ['riscv-none-embed-','riscv64-unknown-elf-','riscv-none-elf-'] if shutil.which(x+'gcc'))
  cmd(gcc+'gcc','-nostdlib','-march=rv32im','-mabi=ilp32','-Wl,-Ttext=0,-e,_start','-o','fw.elf','fw.S')
  cmd(gcc+'objcopy','-O','binary','fw.elf','fw.bin')
  P('fw.dis').write_bytes(sp.check_output([gcc+'objdump','-d','fw.elf']))
  P('fw.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',P('fw.bin').read_bytes())))
  P('top.v').write_bytes((S/'top.v').read_bytes().replace(b'end.vh',b'ws.vh'))
  rtl=S/'rtl'
  defs=f'LONG_N={num} CAP={mc} POL={pol} HAT_ENTRIES=256 HAT_BLOCK_SIZE=32 HAT_POOL_SHIFT=5 HAT_ALLOC_MODE=1 HAT_PARALLEL_WIDTH=4 HAT_MATCH_MODE=1 HAT_MATCH_WIDTH=4'
  files=[x for x in sorted(rtl.glob('*.v')) if x.name!='defines.v']+[P('top.v')]
  P('all.v').write_text('`timescale 1ns/1ps\n'+''.join('`define '+x.replace('=',' ')+'\n' for x in defs.split())+''.join('`include "'+x.as_posix()+'"\n' for x in files))
  cmd('xvlog.bat','-i',str(rtl),'-i',str(S),'all.v')
  cmd('xelab.bat','tb_table_x_fullcpu','-s','cpu','-mt','2','-debug','typical')
  P('run.tcl').write_text('log_wave /tb_table_x_fullcpu/loads /tb_table_x_fullcpu/hits /tb_table_x_fullcpu/misses\nrun 9 us\ncatch {close_wave_database}\nrun all\nquit\n')
  cmd('xsim.bat','cpu','-tclbatch','run.tcl')
  log=P('console.log').read_text(errors='replace')
  if 'PASS ' not in log or 'FAIL ' in log or 'ERROR:' in log:raise RuntimeError('see console.log')
  P('DONE').write_text(time.ctime())
 finally:os.chdir('..')
if __name__=='__main__':
 for cap,pol in [(8,4),(8,3),(4,4),(4,3),(16,4),(16,3)]:
  if shutil.disk_usage('C:/').free<90e6 or shutil.disk_usage('.').free<5e9:sys.exit(1)
  name=f'WS_{cap}_{pol}'
  if not P(name,'DONE').exists():make(1000000,cap,pol,name)

