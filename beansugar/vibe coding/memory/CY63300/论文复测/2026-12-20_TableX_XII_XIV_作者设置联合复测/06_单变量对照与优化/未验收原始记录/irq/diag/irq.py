from pathlib import Path as P
import struct,subprocess as sp,shutil,re,sys,csv,os,time
root=P.cwd();rtl=root/'rtl'
def init():
 f=rtl/'tinyriscv.v'
 b=f.read_bytes()
 if b'// Sim declarations' not in b:
  b=b.replace(b'    assign final_reg_we = mul_wait',b'    // Sim declarations\n    wire [31:0] mc_base,trap_pc_target;wire trap_take;\n    assign final_reg_we = mul_wait')
  for x in [b'wire [31:0] mc_base  =',b'wire   trap_take     =',b'wire trap_take =',b'wire [31:0] trap_pc_target =']:
   b=b.replace(x,b'assign '+x.split()[-2]+b' =')
  b=b.replace(b'wire [31:0] mc_base, mc_hit_cnt',b'wire [31:0] mc_hit_cnt').replace(b'wire [4:0] source_reg = ie_inst_o[19:15];',b'').replace(b'wire       src_has_oid',b'wire [4:0] source_reg = ie_inst_o[19:15];\n wire       src_has_oid')
  f.write_bytes(b)
def one(base,mini,n):
 dest=root/f'irq_{base}_{mini}_{n}'
 if (dest/'DONE').exists():return
 dest.mkdir(exist_ok=True);os.chdir(dest)
 def cmd(*args):
  with open('console.log','a') as f:
   print(*args,file=f,flush=True);sp.run(args,stdout=f,stderr=sp.STDOUT,check=True,timeout=2200)
 try:
  fw=(root/'t7_joint_fw.S').read_text(encoding='utf8')
  if mini:
   a,rest=fw.split('isr_entry:',1);b,c=rest.split('isr_mret:',1)
   b=re.sub(r'^    (sw|lw) (t[1-4]|a[0-3]|ra),.*\(sp\).*$','',b,flags=re.M).replace('sp, sp, -48','sp, sp, -16').replace('sp, sp, 48','sp, sp, 16').replace('10-register ISR prologue','t0 only ISR prologue')
   fw=a+'isr_entry:'+b+'isr_mret:'+c
  P('fw.S').write_text(fw,encoding='utf8')
  g='riscv-none-embed-'
  cmd(g+'gcc','-nostdlib','-march=rv32im','-mabi=ilp32','-Wl,-Ttext=0,-e,_start,--no-relax','-DFAULT_CASE=0','-DHANDLER_MODE=2',*(['-DBASE_MODE'] if base else []),'-o','fw.elf','fw.S')
  cmd(g+'objcopy','-O','binary','fw.elf','fw.bin')
  dis=sp.check_output([g+'objdump','-d','fw.elf']).decode();P('fw.dis').write_text(dis)
  P('fw.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',P('fw.bin').read_bytes())))
  syms=dict((b,a) for a,b in re.findall(r'^([0-9a-fA-F]+) <(\w+)>:',dis,re.M))
  defs='CAP=8 POL=4 HAT_ALLOC_MODE=3 HAT_MATCH_MODE=2 HAT_MATCH_WIDTH=16 FREE_PIPE=1 '+('BASE_MODE' if base else 'TRAP_HANDLER')
  files=[x for x in sorted(rtl.glob('*.v')) if x.name!='defines.v']+[root/'tb_table7_joint.v']
  P('all.v').write_text('`timescale 1ns/1ps\n'+''.join('`define '+x.replace('=',' ')+'\n' for x in defs.split())+''.join('`include "'+x.as_posix()+'"\n' for x in files))
  cmd('xvlog.bat','-i',str(rtl),'all.v')
  cmd('xelab.bat','tb_table7_joint','-s','irq','-mt','2')
  args=['ROM=fw.hex','CSV=irq.csv','CFG='+('base' if base else 'sehtag_v7'),'SCENE=normal','PERIOD=100000','JITTER=0','SEED=10001','TARGET_IRQS='+str(n)]+[s.upper()+'='+syms[s] for s in ('isr_entry','isr_body','isr_mret')]
  P('simulate.cmd').write_text('call xsim.bat irq '+ ' '.join('-testplusarg "' + a + '"' for a in args)+' -runall\n')
  cmd(str(P('simulate.cmd').absolute()))
  log=P('console.log').read_text(errors='replace')
  if not ('fw_pass=1' in log and len(P('irq.csv').read_text().splitlines())==n+1):raise RuntimeError('see log')
  P('DONE').write_text(time.ctime())
 finally:os.chdir(root)
if __name__=='__main__':
 init()
 for b in [1,0]:
  for m in [0,1]:one(b,m,int(sys.argv[1]))

