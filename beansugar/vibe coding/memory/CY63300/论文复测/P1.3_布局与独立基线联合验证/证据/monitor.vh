integer start13,det13,flag13,entry13,jump13,cs13,returned13=0;
integer mode,n=0,ts=-1,td=-1,handlers=0,flags=0,cs=0,waits=0,resp=0,whole=0,held=0;
reg [31:0] pc;
initial begin
 if(!$value$plusargs("MODE=%d",mode))$fatal(1,"mode");
 if(!$value$plusargs("ROM=%s",romfile))$fatal(1,"rom");
 for(i=0;i<4096;i=i+1)rom[i]=19;
 $readmemh(romfile,rom);
 repeat(4) @(negedge clk);rst=1;
end
always @(posedge clk) if(rst)begin
 c=c+1; pc=dut.ie_inst_addr_o;
 if(c>2500000)$fatal(1,"timeout");
 if(pc===32'h80)begin
  if(ts<0)begin
   start13=c;cs13=dut.sec_stall_cnt;ts=c;if(n>=1000)record12;
   if(n==1000)cs=dut.sec_stall_cnt;
  end
  if(m0_req!==0 || s2_we!==0 || (dut.final_reg_we!==0 && dut.final_reg_waddr!==30))$fatal(1,"commit %h %b %b %d",pc,m0_req,s2_we,dut.final_reg_waddr);
 end
 if(ts>=0 && n>=1000 && dut.freeze)held=held+1;
 if(ts>=0 && mode!=10 && dut.u_hat.u_hat_par.quarantine_count!==1)$fatal(1,"queue");
 if(dut.fault_now)begin
  if(ts<0 || td>=0 || pc!==128 || dut.trap_take!==1 || dut.final_reg_waddr!==30 || dut.final_reg_wdata!==128)$fatal(1,"trap %h %h",pc,dut.csr_mtvec_val);
  td=c;det13=c;
 end
 if(fault_o)begin
  if(fault_code_o!==mode[3:0] || fault_pc_o!==128 || c!=td+1)$fatal(1,"code %h pc %h",fault_code_o,fault_pc_o);
  flag13=c;flags=flags+1;
 end
 if(pc===256)begin entry13=c;
  if(ts<0 || td<ts || flags!=n+1)$fatal(1,"handler");
  if(n==1000 || n==100999 || n<2)$display("EVENT n=%d request=%d detect=%d handler=%d",n,ts,td,c);
  if(n>=1000)begin waits=waits+td-ts;resp=resp+c-td;whole=whole+c-ts;end
  n=n+1;ts=-1;td=-1;
 end
 if(pc===260)jump13=c;
 if(pc===132)begin
 if(n!==returned13+1 || jump13<entry13 || entry13<=flag13 || jump13>=c || ^dut.sec_stall_cnt===1'bx)$fatal(1,"return");
 returned13=returned13+1;
 if(n>1000)$display("RETURN %0d %0d %0d %0d %0d %0d %0d %0d",n,start13,det13,flag13,entry13,jump13,c,dut.sec_stall_cnt-cs13);
 end
 if(pc===288)begin
 if(returned13!=n)$fatal(1,"resume count");
  if(n!=101000 || flags!=n || ^dut.sec_stall_cnt===1'bx || dut.sec_stall_cnt-cs!=held+300000)$fatal(1,"count %d %d %d %d",n,flags,held,dut.sec_stall_cnt-cs);
  $display("VERIFIED code=%d flags=%d N=100000 wait=%d response=%d whole=%d csr=%d held=%d",mode,flags,waits,resp,whole,dut.sec_stall_cnt-cs,held);
  $finish;
 end
end
endmodule
