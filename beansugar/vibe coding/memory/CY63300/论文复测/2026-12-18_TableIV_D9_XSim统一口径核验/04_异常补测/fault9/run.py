from pathlib import Path as P
import os,sys,shutil,subprocess as sp,struct,concurrent.futures
a=P(__file__).resolve().parent
os.environ['PATH']=r'D:\Xilinx\Vivado\2022.2\bin;D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin;'+os.environ['PATH']
cases=[('df',8,0),('bounds_read',10,0),('bounds_write',10,1),('uaf_read',9,0),('uaf_write',9,1)]
def job(case):
 name,mode,store=case
 d=a/sys.argv[1]/name
 shutil.copytree(a.parent/'engine',d)
 def run(cmd,log='build.log'):
  with (d/'commands.txt').open('a') as f:print(cmd,file=f)
  with (d/log).open('wb' if log=='test.dis' else 'ab') as f:sp.run(cmd.split(),cwd=d,stdout=f,stderr=sp.STDOUT,check=True)
 t=d/'tb.v';t.write_text(t.read_text(errors='ignore').split('reg [31:0] ticks')[0]+(a/'monitor.vh').read_text())
 shutil.copy(a/'test.S',d)
 run(f'riscv-none-embed-gcc -march=rv32im -mabi=ilp32 -O2 -nostdlib -Wl,-T,link.ld,--no-relax -DMODE={mode} -DSTORE={store} test.S -o test.elf')
 run('riscv-none-embed-objdump -d test.elf','test.dis')
 run('riscv-none-embed-objcopy -O binary test.elf test.bin')
 (d/'test.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',(d/'test.bin').read_bytes())))
 (d/'compile.f').write_text('-d TRAP_HANDLER '+(a.parent/'audit9/W8/W8_xvlog.f').read_text())
 run('xvlog.bat -f compile.f');run('xelab.bat d3 -debug typical -relax -s T')
 (d/'go.tcl').write_text('open_vcd first.vcd\nlog_vcd [get_objects {/d3/clk /d3/dut/ie_inst_addr_o /d3/dut/fault_now /d3/fault_o /d3/fault_code_o /d3/dut/trap_take /d3/dut/freeze /d3/m0_req /d3/s2_we /d3/dut/final_reg_waddr /d3/dut/sec_stall_cnt}]\nrun 10 us\nclose_vcd\nrun all\nquit\n')
 (d/'run.f').write_text(f'T -testplusarg ROM=test.hex -testplusarg MODE={mode} -tclbatch go.tcl\n')
 run('xsim.bat -f run.f','sim.log')
 assert 'VERIFIED code=' in (d/'sim.log').read_text(errors='ignore'),name
 print(name,'PASS',flush=True)
with concurrent.futures.ThreadPoolExecutor(3) as ex:list(ex.map(job,cases))
