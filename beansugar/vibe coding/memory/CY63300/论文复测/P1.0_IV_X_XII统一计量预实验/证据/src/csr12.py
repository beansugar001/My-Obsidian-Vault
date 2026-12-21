from go import *
import importlib.util
dst=P.cwd()/'counter12'
dst.mkdir(exist_ok=True)
for p in ('go.py','top.v','end.vh','old.S','mask.vh','alloc.S'):shutil.copy(S/p,dst/p)
shutil.copytree(S/'rtl',dst/'rtl',dirs_exist_ok=True)
p=dst/'alloc.S'
b=p.read_text().replace('    .insn r','    csrr x21,0xc00\n    .insn r').replace('    addi x28','    csrr x22,0xc00\n    addi x28')
p.write_text(b)
p=dst/'top.v'
p.write_text(p.read_text().replace('[0:4095]','[0:8191]').replace('s0_addr[13:2]','s0_addr[14:2]'))
p=dst/'go.py'
p.write_text(p.read_text().replace(' .insn r 0x0b,3,0,x7,x5,x0',r' csrr x21,0xc00\n .insn r 0x0b,3,0,x7,x5,x0\n csrr x22,0xc00'))
p=dst/'end.vh'
b=p.read_text().replace('i < 4096','i < 8192').replace('i<4096','i<8192').replace('lastop=-1;ops=0;','lastop=-1;ops=0;').replace('integer h,lastmark','integer brackets;integer h,lastmark')
b=b.replace('round,id,start,next_edge,marker_visible','id,csr_start,csr_stop,csr_delta').replace('rst=0;repeat(5)','brackets=0;rst=0;repeat(5)')
b=b.replace(' if(dut.start)begin',""" if(dut.final_reg_we && dut.final_reg_waddr==22)begin
 if((^{dut.u_regs.regs[21],dut.final_reg_wdata})===1'bx || dut.final_reg_wdata<=dut.u_regs.regs[21])fail("csr register");
 $fwrite(h,"%0d,%0d,%0d,%0d\\n",brackets,dut.u_regs.regs[21],dut.final_reg_wdata,dut.final_reg_wdata-dut.u_regs.regs[21]);brackets=brackets+1;
 end
 if(dut.start)begin""").replace('$display("PASS layouts','if(brackets!=nops)fail("csr count");$display("PASS layouts').replace('if(kind==3 && (loads','if(brackets!=nops)fail("csr count");if(kind==3 && (loads')
p.write_text(b)
spec=importlib.util.spec_from_file_location('ctr12',dst/'go.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
for cap in [64,128,256,512]:
 for kind in [2,3]:
  name='CSR_'+('random' if kind==2 else 'lookup')+'_'+str(cap)
  if not P(name,'DONE').exists():m.run(name,kind,1000 if kind==2 else 32768,cap,4,8,4,64,'random')

