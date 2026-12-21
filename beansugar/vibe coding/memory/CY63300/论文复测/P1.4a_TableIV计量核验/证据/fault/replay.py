from pathlib import Path as P
import os,shutil,subprocess as sp,re
root=P(__file__).resolve().parent
os.chdir(root)
for key in ('TEMP','TMP'):os.environ[key]=str(root/'temp')
(root/'temp').mkdir(exist_ok=True)
def run(app,opt,log):
 with open(log,'wb') as fh:
  sp.run([str(P('D:/Xilinx/Vivado/2022.2/bin')/(app+'.bat')),'-f',opt],stdout=fh,stderr=sp.STDOUT,check=True)
for app in ['xvlog','xelab']:run(app,'SEHTAG_'+app+'.f',app+'.log')
for f in sorted(P('.').glob('*.hex')):
 k=f.stem
 print(k,flush=True)
 P(k+'.tcl').write_text('open_vcd '+k+'.vcd\nlog_vcd [get_objects {/d3/clk /d3/rst /d3/dut/freeze /d3/dut/sec_stall_cnt /d3/dut/trap_take /d3/dut/trap_flush_rem /d3/dut/finish_op /d3/dut/mc_stall /d3/dut/mc_hit /d3/dut/hat_valid /d3/dut/start}]\nrun all\nclose_vcd\nquit\n')
 P(k+'.f').write_text('SEHTAG -testplusarg ROM='+f.name+' -testplusarg MODE='+str(8 if k=='df' else 10 if 'bounds' in k else 9)+' -tclbatch '+k+'.tcl\n')
 run('xsim',k+'.f',k+'.log')
 for n in ['decode']:
  P(n+'.csv').replace(k+'_'+n+'.csv')
 assert 'VERIFIED code=' in P(k+'.log').read_text(errors='replace')

