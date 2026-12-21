from go import S,P,sp,os,sys,shutil,struct,time
def extra(name,num=1000000,mc=0,pol=0):
 root=P.cwd();dest=root/name;dest.mkdir(exist_ok=True);os.chdir(dest)
 try:
  rtl=S/'rtl'
  def cmd(*args):
   with open('console.log','a') as l:
    print(*args,file=l,flush=True);sp.run(args,stdout=l,stderr=sp.STDOUT,check=True,timeout=10500)
  if not mc:
   fw=(S/'old.S').read_text().split('    li t1,')[0].replace('a0','x18').replace('a1','x19').replace('li x19, 5','li x19, 15')
   fw+=' li x31,10\n'+''.join(f' .insn r 0x0b,2,0,x0,x{i},x0\n' for i in range(8,17))+' li x31,19\n'+''.join(f' lbu x24,0(x{i})\n' for i in range(8,17))
   fw+=f''' li x31,30
 .insn r 0x0b,1,0,x25,x18,x19
 li x31,31
 lbu x24,0(x8)
 .insn r 0x0b,2,0,x0,x25,x0
 li x31,40
 li x20,{num}
 li x22,0
2: .insn r 0x0b,1,0,x25,x18,x19
 xor x22,x22,x25
 .insn r 0x0b,2,0,x0,x25,x0
 addi x20,x20,-1
 bnez x20,2b
 li x31,99
9: j 9b
'''
   P('fw.S').write_text(fw)
   gcc=next(x for x in ['riscv-none-embed-','riscv64-unknown-elf-','riscv-none-elf-'] if shutil.which(x+'gcc'))
   cmd(gcc+'gcc','-nostdlib','-march=rv32im','-mabi=ilp32','-Wl,-Ttext=0,-e,_start','-o','fw.elf','fw.S')
   cmd(gcc+'objcopy','-O','binary','fw.elf','fw.bin')
   P('fw.dis').write_bytes(sp.check_output([gcc+'objdump','-d','fw.elf']))
   P('fw.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',P('fw.bin').read_bytes())))
   P('top.v').write_bytes((S/'top.v').read_bytes().replace(b'end.vh',b'long.vh'))
   defs=f'LONG_N={num} CAP=8 POL=4 HAT_ENTRIES=256 HAT_BLOCK_SIZE=16 HAT_POOL_SHIFT=4 HAT_ALLOC_MODE=1 HAT_PARALLEL_WIDTH=4 HAT_MATCH_MODE=1 HAT_MATCH_WIDTH=4'
   files=[x for x in sorted(rtl.glob('*.v')) if x.name!='defines.v']+[P('top.v')]
  else:
   defs=f'LONG_N={num} CAP={mc} POL={pol}'
   files=[rtl/'metacache_t4.v',S/'mc.v']
  P('all.v').write_text('`timescale 1ns/1ps\n'+''.join('`define '+x.replace('=',' ')+'\n' for x in defs.split())+''.join('`include "'+x.as_posix()+'"\n' for x in files))
  cmd('xvlog.bat','-i',str(rtl),'-i',str(S),'all.v')
  cmd('xelab.bat','tb_table_x_fullcpu','-s','cpu','-mt','2','-debug','typical')
  P('run.tcl').write_text('log_wave /tb_table_x_fullcpu/*\nrun 9 us\ncatch {close_wave_database}\nrun all\nquit\n')
  cmd('xsim.bat','cpu','-tclbatch','run.tcl')
  log=P('console.log').read_text(errors='replace')
  if 'PASS ' not in log or 'FAIL ' in log or 'ERROR:' in log:raise RuntimeError('see console.log')
  P('DONE').write_text(time.ctime())
 finally:os.chdir(root)

