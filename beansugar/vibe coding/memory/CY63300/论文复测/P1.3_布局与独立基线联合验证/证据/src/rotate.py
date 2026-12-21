from pathlib import Path as P
import subprocess as sp,os,sys,random,math,shutil,time,struct
S=P(__file__).resolve().parent
def run(name,kind,n=1,cap=256,w=4,mc=8,pol=3,ws=16,trace='a',sim='xs'):
 root=P.cwd();out=root/name;out.mkdir(exist_ok=True);os.chdir(out)
 def cmd(*args):
  with open('console.log','a') as l:
   print(*args,file=l,flush=True);sp.run(args,stdout=l,stderr=sp.STDOUT,check=True,timeout=2400)
 try:
  print(name,time.ctime(),flush=True)
  rng=random.Random(63300)
  fw=(S/'old.S').read_text().replace('_start:', '_start:\n li x31,0').replace('a0','x18').replace('a1','x19')
  # preserve hex words and comments
  aux=9;ops=10;rounds=n
  intro='.option norvc\n.section .text\n.globl _start\n_start:\n li t0,300\n1: addi t0,t0,-1\n bnez t0,1b\n li x18,16\n li x19,5\n'
  end=' li x31,99\n9: j 9b\n'
  alloc=' .insn r 0x0b,1,0,x25,x18,x19\n'
  if kind==1:
   rounds=1;ops=8+2*n
   fw=fw.split('    li x31, 99')[0] + f' li x20,{n-1}\n beqz x20,9f\n2:\n li x31,40\n .insn r 0x0b,2,0,x0,x25,x0\n mv x8,x9\n'+''.join(f' mv x{i},x{i+1}\n' for i in range(9,16))+' mv x16,x25\n'+alloc+' li x31,41\n sw t4,0(x8)\n li x31,42\n sw t3,0(x25)\n lw x26,0(x25)\n sw t5,0(x25)\n lw x27,0(x25)\n addi x20,x20,-1\n bnez x20,2b\n9:\n'+end
   if trace=='compact':
    fw=fw.replace(' li x31,40\n .insn r 0x0b,2,0,x0,x25,x0\n',' li x31,40\n').replace(' mv x16,x25\n',' mv x16,x25\n .insn r 0x0b,2,0,x0,x25,x0\n')
   if trace=='rotate':
    assert n==1024
    def unit(reg):
     return ' li x31,40\n .insn r 0x0b,2,0,x0,x25,x0\n'+alloc+f' li x31,41\n sw t4,0(x{reg})\n li x31,42\n sw t3,0(x25)\n lw x26,0(x25)\n sw t5,0(x25)\n lw x27,0(x25)\n addi x20,x20,-1\n mv x{reg},x25\n'
    regs=[9,10,11,12,13,14,15,16,8]
    fw=fw.split(' li x20,1023')[0]+' mv x8,x25\n li x20,1017\n2:\n'+''.join(unit(i) for i in regs)+' bnez x20,2b\n li x20,6\n'+''.join(unit(i) for i in regs[:6])+end
  if kind==2:
   rounds=1;fw=(S/'alloc.S').read_text();masks=[]
   for pct in (50,75,90,99):
    live=min(cap-1,int(cap*pct/100+.5))
    count=cap-live
    for j in range(385):
     phase=((j%128)*cap)//128
     if j<128:holes=rng.sample(range(cap),count)
     elif j<256:holes=[(phase+i)%cap for i in range(count)]
     elif j<384:holes=[(phase+i*cap//count)%cap for i in range(count)]
     else:holes=range(live,cap)
     masks.append((1<<cap)-1-sum(1<<x for x in holes))
   P('masks.hex').write_text(''.join(f'{x:0128x}\n' for x in masks));ops=len(masks)
  if kind==4:
   aux=ops=cap;fw=intro+f' li x20,{cap}\n2:\n'+alloc+' addi x20,x20,-1\n bnez x20,2b\n'+end
  if kind==3:
   aux=ws;rounds=1
   fw=intro+' li x6,0x20008000\n'+''.join(f' li x19,{7 if j<2 else 4}\n'+alloc+f' sw x25,{4*j}(x6)\n' for j in range(ws))+' li x6,0x20008000\n'
   length=1024 if trace=='random' else (ws if trace=='a' or ws==1 else math.lcm(4,2*(ws-2)))
   seq=[rng.randrange(ws) if trace=='random' else j%ws if trace=='a' or ws==1 else (j//2)%2 if j%2==0 else 2+(j//2)%(ws-2) for j in range(length)]
   reps=math.ceil(n/length);ops=length*reps
   fw+=f' li x20,{reps}\n2:\n'+''.join(f' lw x5,{j*4}(x6)\n .insn r 0x0b,3,0,x7,x5,x0\n' for j in seq)+' addi x20,x20,-1\n beqz x20,3f\n j 2b\n3:\n'+end
   P('trace.hex').write_text(''.join(f'{0x20000000+16*j:08x}\n' for j in seq*reps))
  P('config.txt').write_text(f'{kind} {rounds} {ops} {aux}\n')
  P('fw.S').write_text(fw)
  gcc=next(x for x in ['riscv-none-embed-','riscv64-unknown-elf-','riscv-none-elf-'] if shutil.which(x+'gcc'))
  cmd(gcc+'gcc','-nostdlib','-march=rv32im','-mabi=ilp32','-Wl,-Ttext=0,-e,_start','-o','fw.elf','fw.S')
  cmd(gcc+'objcopy','-O','binary','fw.elf','fw.bin')
  P('fw.dis').write_bytes(sp.check_output([gcc+'objdump','-d','fw.elf']))
  P('fw.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',P('fw.bin').read_bytes())))
  defs=f'CAP={mc} POL={pol} HAT_ENTRIES={cap} HAT_BLOCK_SIZE=16 HAT_POOL_SHIFT=4 HAT_ALLOC_MODE={3 if w==0 else int(w>1)} HAT_PARALLEL_WIDTH={w or 32} HAT_MATCH_MODE={int(w!=1)} HAT_MATCH_WIDTH={w or 32}'.split()
  rtl=S/'rtl';files=[str(x) for x in sorted(rtl.glob('*.v')) if x.name!='defines.v']+[str(S/'top.v')]
  if sim=='iv':
   cmd('iverilog','-g2012','-s','tb_table_x_fullcpu','-o','test','-I',str(rtl),'-I',str(S),*['-D'+x for x in defs],*files);cmd('vvp','test')
  else:
   P('all.v').write_text('`timescale 1ns/1ps\n'+''.join('`define '+x.replace('=',' ')+'\n' for x in defs)+''.join('`include "'+P(x).as_posix()+'"\n' for x in files))
   import hashlib
   key=hashlib.sha256(P('all.v').read_bytes()+b''.join(x.read_bytes() for x in [*sorted(rtl.glob('*.v')),S/'top.v',S/'end.vh',S/'mask.vh'])).hexdigest()
   cache=root/'_cache'/key
   P('snapshot.sha256').write_text(key)
   if cache.exists():
    shutil.copytree(cache,'xsim.dir')
   else:
    cmd('xvlog.bat','-i',str(rtl),'-i',str(S),'all.v')
    cmd('xelab.bat','tb_table_x_fullcpu','-s','cpu','-debug','typical','-mt','2')
    shutil.copytree('xsim.dir',cache)
   P('run.tcl').write_text('log_wave /tb_table_x_fullcpu/clk /tb_table_x_fullcpu/ticks /tb_table_x_fullcpu/pc /tb_table_x_fullcpu/mark /tb_table_x_fullcpu/s2_we /tb_table_x_fullcpu/fault* /tb_table_x_fullcpu/dut/hat_* /tb_table_x_fullcpu/dut/mc_* /tb_table_x_fullcpu/dut/finish_op /tb_table_x_fullcpu/dut/u_hat/u_hat_par/quarantine*\nlog_wave /tb_table_x_fullcpu/dut/start /tb_table_x_fullcpu/dut/freeze /tb_table_x_fullcpu/dut/sec_stall_cnt /tb_table_x_fullcpu/dut/u_hat/u_hat_par/state\nrun 5 us\nif {[current_time] ne ""} {catch {close_wave_database}}\nrun all\nquit\n')
   cmd('xsim.bat','cpu','-tclbatch','run.tcl')
  log=P('console.log').read_text(errors='replace')
  if 'PASS ' not in log or 'FAIL ' in log or 'ERROR:' in log:raise RuntimeError('see console.log')
  P('DONE').write_text(time.ctime())
 finally:os.chdir(root)




