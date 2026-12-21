from go import *
import importlib.util,re
dst=P.cwd()/'counter_src'
dst.mkdir(exist_ok=True)
for p in ('go.py','top.v','end.vh','old.S','mask.vh'):shutil.copy(S/p,dst/p)
shutil.copytree(S/'rtl',dst/'rtl',dirs_exist_ok=True)
p=dst/'old.S'
fw=p.read_text()
fw,n=re.subn(r'(?m)^(    \.insn [^\n]+)\n    addi x28',r'    csrr x21,0xc00\n\1\n    csrr x22,0xc00\n    addi x28',fw)
assert n==10
p.write_text(fw)
p=dst/'end.vh'
b=p.read_text().replace('next_edge,marker_visible','next_edge,marker_visible,csr_start,csr_stop,csr_delta').replace('"%0d,%0d,%0d,%0d,%0d\\n",r,lastop,lastbeg,lasttick,ticks','"%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d\\n",r,lastop,lastbeg,lasttick,ticks,dut.u_regs.regs[21],dut.u_regs.regs[22],dut.u_regs.regs[22]-dut.u_regs.regs[21]')
assert 'regs[22]-' in b
p.write_text(b)
spec=importlib.util.spec_from_file_location('ctr',dst/'go.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.run('c00',0,1000)

