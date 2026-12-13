`timescale 1ns/1ps
module tb;
 reg clk=0,rst=0;
 always #5 clk=~clk;
 wire [31:0] pc,addr,wd,rd,excpc;
 wire req,we,fault,tagwe;
 wire [3:0] ec,tag,tagout;
 reg [31:0] rom[0:1023];
 wire [31:0] instr=rom[pc[11:2]];
 wire [31:0] local_addr=addr-32'h20000000;
 wire write_en=req && we;
 ram mem(.clk(clk),.rst(rst),.we_i(write_en),.addr_i(local_addr),.data_i(wd),.data_o(rd),.tag_we_i(tagwe && req),.tag_i(tag),.tag_o(tagout));
 tinyriscv dut(.clk(clk),.rst(rst),.rib_pc_addr_o(pc),.rib_pc_data_i(instr),
 .rib_ex_data_i(rd),.rib_ex_tag_i(tagout),.rib_ex_tag_we_o(tagwe),.rib_ex_tag_o(tag),
 .rib_ex_addr_o(addr),.rib_ex_req_o(req),.rib_ex_we_o(we),.rib_ex_data_o(wd),
 .jtag_reg_addr_i(5'b0),.jtag_reg_data_i(32'b0),.jtag_reg_we_i(1'b0),.rib_hold_flag_i(1'b0),.jtag_halt_flag_i(1'b0),.jtag_reset_flag_i(1'b0),.int_i(8'b0),
 .fault_o(fault),.fault_code_o(ec),.fault_pc_o(excpc));
 wire [31:0] ex_pc=dut.ie_inst_addr_o,ins=dut.ie_inst_o;
 wire [15:0] snap=dut.snap,gen=dut.hat_ptr_gen;
 wire reject=dut.reject,mismatch=dut.mismatch,en=dut.hat_enable,hv=dut.hat_valid,err=dut.hat_error;
 wire [2:0] op=dut.hat_operation;
 wire [31:0] word0=mem._ram[0];
 wire [3:0] qc=dut.u_hat.quarantine_count;
 wire [31:0] bitmap=dut.u_hat.memory_pool_bitmap;
 wire [31:0] target=mem._ram[local_addr[13:2]];
 wire [31:0] wbdata=dut.final_reg_wdata;
 wire wb=dut.final_reg_we,start=dut.start,finish_op=dut.finish_op,done=dut.hdone,freeze=dut.freeze;
 wire [4:0] dest=dut.final_reg_waddr;
 integer t,n,rounds,limit,roundno,cycle;
 reg [31:0] before_word;
 reg [4:0] saved_rd;
 reg [31:0] saved_pc;
 reg [31:0] before_rd;
 reg [31:0] saved_index;
 initial begin
 if(!$value$plusargs("N=%d",n) || !$value$plusargs("R=%d",rounds))$fatal;
 for(t=0;t<1024;t=t+1)rom[t]=32'h13;
 $readmemh("rom.hex",rom,0,n-1);
 if($test$plusargs("WAVE"))begin $dumpfile("cpu.vcd");$dumpvars(1,tb);$dumpvars(1,dut.u_hat);end
 for(roundno=0;roundno<rounds;roundno=roundno+1)begin
 rst=0;repeat(4)@(negedge clk);rst=1;
 begin:program_loop
 for(cycle=1;cycle<=4000;cycle=cycle+1)begin
 @(posedge clk);
 if(ex_pc==4*n)disable program_loop;
 if((^{req,we,wb,freeze,en,fault})===1'bx)$fatal(1,"unknown controls %d",cycle);
 if(req && (!dut.is_ls || !dut.checked_access))$fatal(1,"unexpected request");
 if(reject && (req!==0 || we!==0 || wb!==0 || tagwe!==0 || wbdata!==0))$fatal(1,"suppression error");
 if(en)$display("ISSUE,%0d,%0d,%0d,%0d,%h,%h,%h",roundno,cycle,ex_pc,op,dut.hat_addr,dut.hat_size,dut.hat_tag);
 if(start)$display("START,%0d,%0d,%0d,%h",roundno,cycle,ex_pc,ins);
 if((hv||err)&&dut.pending)$display("HAT,%0d,%0d,%0d,%b,%b,%h,%h,%h",roundno,cycle-1,ex_pc,hv,err,dut.hat_error_type,qc,bitmap);
 if(finish_op)$display("END,%0d,%0d,%0d,%h,%b,%h,%h,%h,%h,%h,%h,%h",roundno,cycle,ex_pc,ins,wb,dest,wbdata,dut.issued,qc,bitmap,dut.u_hat.quarantine_head,dut.u_hat.quarantine_tail);
 if(dut.is_ls)begin
  before_word=target;saved_rd=ins[11:7];before_rd=dut.u_regs.regs[saved_rd];saved_pc=ex_pc;saved_index=local_addr[13:2];
  $write("MEM,%0d,%0d,%0d,%h,%h,%h,%h,%b,%b,%b,%b,%b,%b,%h,%h,%h,%h,%h",roundno,cycle,ex_pc,ins,addr,snap,gen,dut.hat_ptr_freed,mismatch,reject,req,we,wb,wd,rd,before_word,before_rd,wbdata);
  #1;$display(",%b,%h,%h,%h,%h",fault,ec,excpc,mem._ram[saved_index],dut.u_regs.regs[saved_rd]);
 end else if(finish_op)begin
  saved_rd=ins[11:7];saved_pc=ex_pc;#1;
  $display("RET,%0d,%0d,%0d,%b,%h,%h,%h",roundno,cycle,saved_pc,fault,ec,dut.u_regs.regs[saved_rd],dut.version[saved_rd]);
 end
 end
 $fatal(1,"timeout");
 end
 $display("HALT,%0d,%0d,%h,%h,%h",roundno,cycle,qc,bitmap,dut.u_regs.regs[31]);
 @(negedge clk);
 end
 $finish;
 end
endmodule
