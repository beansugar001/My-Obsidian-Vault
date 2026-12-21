from pathlib import Path
import zipfile
z=zipfile.ZipFile(next(Path().glob('P1.4f*/*.zip')))
names=z.namelist()
def lines(f):return z.read(f).decode(errors='replace').splitlines()
def show(f,keys):print('\n'.join(str(i)+' '+l.strip() for i,l in enumerate(lines(f),1) if any(k in l.lower() for k in keys)))
w=Path('D:/CY_SIM/P15b01');w.mkdir();(w/'rtl').mkdir()
for x in names:
 if x.startswith('merged/rtl/') or x=='merged/top.v': (w/x[7:]).write_bytes(z.read(x))
(w/'all.v').write_text('\n'.join(lines('64_layout/all.v')).replace('D:/CY_SIM/P14f/merged/','')+'\n')
fw=lines('64_layout/fw.hex')[:6]
def snap(rd):return [f'{(csr<<20)|(2<<12)|((rd+i)<<7)|115:08x}' for i,csr in enumerate([0xb80,0xb00,0xb80])]
for i in range(128):
 fw+=snap(12)+(['00b5140b'] if i%2 else [])+snap(15)+['00000013']*4+['001e0e13']+['00000013']*3
fw+=['0000006f']
(w/'fw.hex').write_text('\n'.join(fw+['00000013']*(4096-len(fw)))+'\n')
(w/'run.tcl').write_text('run all\nquit\n')
(w/'end.vh').write_text("""wire [63:0] ticks=dut.u_csr_reg.cycle;
wire [31:0] mark=dut.u_regs.regs[28];
integer n=0, f, lo1,lo2,fr=0,fin=0,ct=0;
integer last=0;
initial begin
$readmemh("fw.hex",rom);
f=$fopen("trace.csv","w");
$fdisplay(f,"n,tick,idpc,inst,freeze,finish,live,addr,csr");
repeat(5) @(negedge clk); rst=1;
end
always @(posedge clk) if(rst) begin
if(ticks!==last || ticks>10000 || fault_o!==0)$fatal(1,"clock fault %d %h",ticks,fault_o);
last=last+1;
if(ticks>1100)$fdisplay(f,"%0d,%0d,%h,%h,%b,%b,%d,%h,%h",n,ticks,dut.id_inst_addr_o,dut.id_inst_o,dut.freeze,dut.finish_op,dut.u_hat.u_hat_par.live_count,dut.hresult,dut.d3_data);
if(!dut.u_id_ex.freeze && !dut.u_id_ex.hold_en && dut.id_inst_o[6:0]==7'h73)begin
ct=ct+1;
if(dut.id_inst_o[11:7]==13)lo1=ticks;
if(dut.id_inst_o[11:7]==16)lo2=ticks;
end
if(dut.freeze)fr=fr+1;
if(dut.finish_op && dut.alloc_ex)fin=fin+1;
if(mark===n+1)begin
$display("OBS %0d %0d %0d %0d %0d %0d %0d %0d %h",n,lo1,lo2,dut.u_regs.regs[13],dut.u_regs.regs[16],fr,fin,ct,dut.u_regs.regs[8]);
if({dut.u_regs.regs[12],dut.u_regs.regs[14],dut.u_regs.regs[15],dut.u_regs.regs[17]}!==128'd0 || dut.u_regs.regs[13]!==lo1 || dut.u_regs.regs[16]!==lo2 || ct!=6 || fin!=n%2 || dut.u_hat.u_hat_par.live_count!==((n+1)/2) || (n%2 && dut.u_regs.regs[8]!==32'h20000000+(n/2)*16))$fatal(1,"sample %d",n);
n=n+1;fr=0;fin=0;ct=0;
if(n==128)begin $fclose(f);$display("PASS 128");$finish;end
end
end
endmodule
""")


