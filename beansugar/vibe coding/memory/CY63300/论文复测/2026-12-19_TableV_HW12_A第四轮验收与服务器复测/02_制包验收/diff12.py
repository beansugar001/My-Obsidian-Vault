from pathlib import Path as P
import subprocess as sp
e=P('HW12build/TV12/engine')
common="""input clk,rst, final_reg_we,alloc_ex,finish_op,hfailed,ldmeta_ex,mc_stall,hat_q_found,mc_hit,
input [4:0] final_reg_waddr, input [31:0] ie_inst_o,hresult,ie_reg1_rdata_o,mc_base,
input [15:0] issued,mc_gen,mc_size,input [9:0] slot,
output [74:0] payload"""
def extract(f,name,mode):
 s=f.read_text(encoding='latin1').replace('\r','')
 a=s.split('// Per-register shadow metadata')[1].split('\n',1)[1].split('// Real 8-entry')[0]
 if 'wire [4:0] source_reg' not in a:a='wire [4:0] source_reg = ie_inst_o[19:15];\n'+a
 if mode==0:
  b='integer jpid; always @(posedge clk) begin if(!rst) begin\n'+s[s.index('     has_pid <= 0;'):s.index('     fault_o <= 0;',s.index('     has_pid <= 0;'))]+'end else begin\n'+s[s.index('     if (final_reg_we && final_reg_waddr'):s.index('     fault_o <= fault_now;')]+'end end\n'
  data='snap,origin[source_reg],extent[source_reg],src_oid'
 else:
  b=s[s.index(' wire shadow_we'):s.index(' integer jpid;' if mode==1 else ' // HW12 end port')]
  data='snap,shadow_origin,shadow_extent,src_oid'
 return 'module '+name+'('+common+');\n'+a+'\nassign hat_last_slot=slot;\n'+b+'\nassign payload={src_has_oid,'+data+'};\nendmodule\n'
test="""module diff;
reg clk=0,rst=0,final_reg_we=0,alloc_ex,finish_op,hfailed,ldmeta_ex,mc_stall,hat_q_found,mc_hit;
reg [4:0] final_reg_waddr;
reg [31:0] ie_inst_o,hresult,ie_reg1_rdata_o,mc_base;
reg [15:0] issued,mc_gen,mc_size;
reg [9:0] slot;
wire [74:0] gold,other;
golden g(.payload(gold),.*);
candidate c(.payload(other),.*);
integer i,j,bad=0,live=0,vis=0;
task compare_row;
begin
#1;
if (^gold===1'bx || ^other===1'bx)$fatal(1,"unknown row");
if(gold!==other)begin
bad=bad+1;
if (gold[74]!==other[74] || gold[74]) live=live+1;
if(bad<3)$display("difference step=%d row=%d ref=%h test=%h",i,ie_inst_o[19:15],gold,other);
end
vis=vis+1;
end endtask
initial begin
ie_inst_o=0; #2;clk=1;#2;clk=0;
for(i=0;i<4096;i=i+1)begin
 rst=(i%257!=0);
 final_reg_we=(i%11!=0); final_reg_waddr=(i*7+i/32)%32;
 ie_inst_o=0;ie_inst_o[19:15]=(i%5==0)?final_reg_waddr:(i*7+i/32-7)%32;
 if(i%8==1 || i%8==2)ie_inst_o[6:0]=7'h13;
 alloc_ex=(i%8==0 || i%8==5); finish_op=1; hfailed=(i%8==5);
 ldmeta_ex=(i%8==3 || i%8==4 || i%8==7);mc_stall=(i%8==7);
 if(mc_stall)final_reg_we=0;
 hat_q_found=i%8==3 && i%16==3;mc_hit=i%8==3 && !hat_q_found;
 slot=(i/8)%256;hresult=32'h20000000+64*slot;issued=i+1;ie_reg1_rdata_o=i%64+1;
 mc_base=hresult;mc_size=16;mc_gen=i+5;
 compare_row;clk=1;#1;clk=0;
 for(j=0;j<32;j=j+1)begin ie_inst_o[19:15]=j;compare_row;end
end
$display("CHECK rows=%d differences=%d valid_differences=%d",vis,bad,live);
if(bad!=0)$fatal(1,"raw mismatch");
$display("SHADOW_OK");$finish;
end endmodule
"""
for left,right,mode,key in [('G01','G15',1,'historical'),('full','shadow',2,'serial'),('bram','both',2,'sync')]:
 def get(x):return (P('A12local')/x if x.startswith('G') else e/x/'rtl')/'tinyriscv.v'
 path=P('A12audit') if mode==1 else e
 f=path/(key+'.sv')
 f.write_text(extract(get(left),'golden',0)+extract(get(right),'candidate',mode)+test)
 v=P('A12local')/(key+'.vvp')
 sp.run(['iverilog','-g2012','-s','diff','-o',str(v),str(f)],check=True)
 a=sp.run(['vvp','-n',str(v)],stdout=sp.PIPE,stderr=sp.STDOUT)
 (P('A12audit')/(key+'.log')).write_bytes(a.stdout);print(key,a.stdout[:390])
 if mode==2:assert a.returncode==0

