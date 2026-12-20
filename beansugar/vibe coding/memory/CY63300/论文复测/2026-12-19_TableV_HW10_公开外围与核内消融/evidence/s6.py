from pathlib import Path as P
import os,shutil,subprocess as sp,struct,sys
os.chdir(P(__file__).parent)
os.environ['PATH']=r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin;D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin;'+os.environ['PATH']
os.environ['TMP']=os.environ['TEMP']=os.path.abspath('tmp')
for src in ['expand','nodbg']:
 d=P('fix'+src)
 if not d.exists():shutil.copytree(src,d)
 p=d/'soc/full.v'
 p.write_text((P(src)/'soc/full.v').read_text().replace('rib u_rib(',"rib #(.slave_1(4'h2),.slave_2(4'h1)) u_rib("))
if not P('fixlean').exists():
 shutil.copytree('fixexpand','fixlean')
 shutil.copy('cut/rtl/tinyriscv.v','fixlean/rtl/tinyriscv.v')
for name in sys.argv[1:]:
 d=P(name)
 for m in ['BASE','SEHTAG']:
  tag=m+'_SOC_s6'
  if m=='BASE' and name=='cleancut':continue
  path='base' if m=='BASE' else 'rtl'
  def run(cmd):
   with (d/(tag+'.testlog')).open('ab') as f:
    f.write((cmd+'\n').encode());f.flush()
    return sp.run(cmd.split(),cwd=d,stdout=f,stderr=f).returncode
  s=""".section .start,"ax"
.global _start
_start:
 li t0,80
1: addi t0,t0,-1
 bnez t0,1b
"""
  for i,(addr,x) in enumerate([(0x40000000,5),(0x30000008,432),(0x50000000,16),(0x10000008,312),(0x70000000,175),(0x20000000,81)]):
   if i==5 and m=='SEHTAG':s+=' li a0,32\n li a1,15\n .insn r 0x0b,1,0,s0,a0,a1\n'
   else:s+=' li s0,'+hex(addr)+'\n'
   s+=f' li a2,{x}\n sw a2,0(s0)\n lw a3,0(s0)\n bne a2,a3,fail\n'
  if m=='SEHTAG':s+=' .insn r 0x0b,2,0,x0,s0,x0\n'
  s+=' li x26,1\n2: j 2b\nfail: li x26,2\n3: j 3b\n'
  (d/(m+'.S')).write_text(s)
  assert not run(f'riscv-none-embed-gcc -march=rv32im -mabi=ilp32 -nostdlib -Wl,-T,link.ld,--no-relax {m}.S -o {m}.elf')
  assert not run(f'riscv-none-embed-objcopy -O binary {m}.elf {m}.bin')
  (d/(m+'.hex')).write_text(''.join('%08x\n'%v for v in struct.iter_unpack('<I',(d/(m+'.bin')).read_bytes())))
  (d/'cpu_test.v').write_text("""`timescale 1ns/1ps
module cpu_test;
reg clk=0,rst=0;always #5 clk=~clk;
wire [1:0] gpio;integer j,mask=0;
soc_top x(.clk(clk),.rst(rst),.gpio(gpio),.uart_debug_pin(1'b0),.uart_rx_pin(1'b1),.spi_miso(1'b0),.jtag_TCK(1'b0),.jtag_TMS(1'b1),.jtag_TDI(1'b0));
initial begin
for(j=0;j<4096;j=j+1)x.u_rom._rom[j]=19;
$readmemh("FW.hex",x.u_rom._rom);
repeat(6)@(negedge clk);rst=1;
repeat(3000)@(negedge clk);$fatal(1,"timeout pc=%h mask=%h",x.m1_addr_i,mask);
end
always @(posedge clk) if(rst)begin
if(x.fault_o)$fatal(1,"fault %h",x.fault_code_o);
if(x.m0_req_i) $display("BUS %h we=%b w=%h r=%h",x.m0_addr_i,x.m0_we_i,x.m0_data_i,x.m0_data_o);
if(x.m0_req_i && x.m0_we_i && x.m0_addr_i==32'h20000000 && x.s1_we_o!==1)$fatal(1,"heap not routed to RAM");
if(x.m0_req_i && x.m0_we_i && x.m0_addr_i==32'h10000008 && x.s2_we_o!==1)$fatal(1,"timer not routed to S2");
if(x.m0_req_i && !x.m0_we_i && ^x.m0_data_o===1'bx)$fatal(1,"unknown read");
if(x.s6_we_o===1 && !(x.m0_req_i && x.m0_we_i && x.m0_addr_i[31:28]==7))$fatal(1,"unexpected PLM write");
mask=mask|{x.s6_we_o,x.s5_we_o,x.s4_we_o,x.s3_we_o,x.s2_we_o,x.s1_we_o};
if(x.u_tinyriscv.u_regs.regs[26]===2)$fatal(1,"mismatch mask=%h",mask);
if(x.u_tinyriscv.u_regs.regs[26]===1)begin
 if(mask!==63)$fatal(1,"not all peripherals");
 $display("PASS SIX DEVICES");$finish;
end
end
endmodule""".replace('FW',m))
  rc=run('iverilog -g2012 -s cpu_test -I '+path+' '+' '.join('-D'+t for t in (d/'config.txt').read_text().split())+' -o '+m+'.vvp '+' '.join((d/(m+'_SOC.lst')).read_text().split())+' cpu_test.v')
  if not rc:rc=run('vvp -n '+m+'.vvp')
  print(name,m,rc,flush=True)
  shutil.copy(d/'cpu_test.v',d/(m+'_test.v'))

