from pathlib import Path as P
import shutil,subprocess as sp,sys,os
root=P('cost4_evidence');root.mkdir(exist_ok=True)
f=P(r'D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\sehtag_experiment_starter')
for n in ('common','microbench','configs','scripts'):
 shutil.copytree(f/n,root/'author'/n,dirs_exist_ok=True)
shutil.copy(f/'Makefile',root/'author');shutil.copy(f.parent/'README.md',root/'author')
p=root/'author'
flags=next(l for l in (p/'Makefile').read_text().splitlines() if l.startswith('CFLAGS')).split('?=')[1].split()
k='riscv-none-embed-'
for cnt in (0,1):
 stem='original'+str(cnt)
 cmd=[k+'gcc',*flags,'-DSEHTAG_COUNTERS_AVAILABLE='+str(cnt),'-c','microbench/instruction_latency.c','-o',stem+'.o']
 (p/(stem+'.cmd.txt')).write_text(sp.list2cmdline(cmd))
 sp.run(cmd,cwd=p,check=True)
 with (p/(stem+'.dis')).open('wb') as h:sp.run([k+'objdump','-dr',stem+'.o'],cwd=p,stdout=h,check=True)
src=P('counter4.py').read_text()
src=src.replace("('cost_path_'+sys.argv[1])","'cost_path_flags'").replace('[100,1000]','[1000]').replace("if isx and name=='assign':continue","if name not in ('read','orig','control'):continue").replace("k=compile_c(False,6 if name=='store' else 0,n,1000)",'''k='SEHTAGLWhit'
  from build import run
  cmd=['riscv-none-embed-gcc',*flags,'-msmall-data-limit=0','-nostdlib','-nostartfiles','-Wl,-T,link.ld,--no-relax,--gc-sections','-DBENCH_SCENARIO=0','-DITERATIONS=1000','-DWARMUP=1000','start.S','bench.c','-o',k+'.elf']
  run(cmd);run(['riscv-none-embed-objdump','-d',k+'.elf'],k+'.dis')
  run(['riscv-none-embed-objcopy','-O','binary',k+'.elf',k+'.bin'])
  P(k+'.hex').write_text(''.join('%08x\\\\n'%x for x in struct.iter_unpack('<I',P(k+'.bin').read_bytes())))''').replace(" c=c+1;\n"," c=c+1;\n if(mc>0 && mc<4)$display(\"TRACE c=%0d pc=%h inst=%h bus=%b we=%b hold=%b freeze=%b\",c,dut.ie_inst_addr_o,dut.ie_inst_o,m0_req,m0_we,rib_hold,dut.freeze);\n")
exec(src)


