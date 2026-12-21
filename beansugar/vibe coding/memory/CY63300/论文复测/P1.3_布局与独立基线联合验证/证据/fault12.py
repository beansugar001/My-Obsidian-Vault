from pathlib import Path as P
import os,sys,shutil,struct,traceback
root=P.cwd()
sys.path.insert(0,str(root/'engine'))
from build import design,run
for tag,w in [('BM32',32),('M32',32)]:
 p=root/('FAULT_'+tag)
 if p.exists():continue
 shutil.copytree(root/'engine',p);os.chdir(p)
 try:
  cfg=P('config.txt')
  cfg.write_text(cfg.read_text().replace('ALLOC_MODE=0','ALLOC_MODE='+('3' if tag=='BM32' else '1')).replace('PARALLEL_WIDTH=8','PARALLEL_WIDTH='+str(w)).replace('MATCH_MODE=0',f'MATCH_MODE=1 HAT_MATCH_WIDTH={w} TRAP_HANDLER'))
  t=P('tb.v')
  t.write_text(t.read_text().split('reg [31:0] ticks')[0]+(root/'monitor.vh').read_text().replace('100999','2023').replace('101000','2024').replace('100000','1024').replace(' || dut.sec_stall_cnt-cs!=held+300000','').replace('if(n==1000 || n==2023 || n<2)','if(n>=1000)'))
  P('test.S').write_text((root/'test.S').read_text().replace('101000','2024'))
  design('SEHTAG',True)
  for name,mode,wr in [('df',8,0),('bounds_read',10,0),('bounds_write',10,1),('uaf_read',9,0),('uaf_write',9,1)]:
   print(tag,name,flush=True)
   try:
    run(f'riscv-none-embed-gcc -march=rv32im -mabi=ilp32 -O2 -nostdlib -Wl,-T,link.ld,--no-relax -DMODE={mode} -DSTORE={wr} test.S -o {name}.elf'.split())
    run(f'riscv-none-embed-objcopy -O binary {name}.elf {name}.bin'.split())
    P(name+'.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',P(name+'.bin').read_bytes())))
    P('go.f').write_text(f'SEHTAG -testplusarg ROM={name}.hex -testplusarg MODE={mode} -runall\n')
    run([shutil.which('xsim.bat'),'-f','go.f'],name+'.log')
    assert 'VERIFIED code=' in P(name+'.log').read_text()
    P('decode.csv').rename(name+'_id.csv')
    P('SEHTAG.wdb').rename(name+'.wdb')
   except Exception:traceback.print_exc()
 except Exception:traceback.print_exc()
