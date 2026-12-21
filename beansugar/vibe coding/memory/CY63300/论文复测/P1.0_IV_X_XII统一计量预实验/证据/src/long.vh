integer n,err,f,i,h,pc0,begc,finish,loops,idx,faults,cal,rolls,steps,oldgen;
reg [31:0] expected;
wire [63:0] tick=dut.u_csr_reg.cycle;
wire [31:0] mark=dut.u_regs.regs[31];
`define H dut.u_hat.u_hat_par
task bad;
 input [255:0] why;
 begin $display("FAIL %s tick=%d step=%d fault=%d mark=%d addr=%h gen=%d",why,tick,steps,faults,mark,dut.hresult,dut.issued);$finish;end
endtask
initial begin
 n=0;steps=0;faults=0;rolls=0;
 for(i=0;i<4096;i=i+1)rom[i]=32'h13;
 $readmemh("fw.hex",rom);
 f=$fopen("long.csv","w");$fwrite(f,"pair,tick,head,address,generation,rollovers\n");
 repeat(5)@(negedge clk);rst=1;
 while(mark!==99)begin
 @(posedge clk);
 if(tick>40000000)bad("timeout");
 if(tick>10 && (^{dut.freeze,m0_we,fault_o,s2_we})===1'bx)bad("xz");
 if(dut.hat_enable && dut.alloc_ex && (dut.hat_size!==16 || dut.hat_tag!==15))bad("args");
 if(dut.finish_op)begin
 if(dut.hfailed!==0)bad("hardware error");
 if(dut.alloc_ex)begin
 idx=n%9;
 if(dut.hresult!==(32'h20000000+idx*16) || dut.issued!==((n/9+1)%65536))bad("address/gen");
 if(dut.issued==0)begin rolls=rolls+1;$display("GEN_WRAP n=%d tick=%d",n,tick);end
 n=n+1;
 end else begin
 if(dut.ie_reg1_rdata_o!==(32'h20000000+16*(steps%9)))bad("free order");
 steps=steps+1;
 if(steps>=9)begin
 if(`H.quarantine_count!==8 || `H.quarantine_head!==((steps-8)%8))bad("queue");
 for(i=0;i<8;i=i+1)if(`H.quarantine_queue[(steps+i)%8]!==(32'h20000000+16*((steps-8+i)%9)))bad("order");
 end
 if(steps==10 || (steps>10 && (steps-10)%10000==0))begin
 $fwrite(f,"%0d,%0d,%0d,%h,%0d,%0d\n",steps-10,tick,`H.quarantine_head,dut.ie_reg1_rdata_o,`H.ptr_alloc_count[(steps-1)%9],rolls);$fflush(f);end
 end end
 if(dut.checked_access && !dut.mc_stall)begin
 if(dut.reject!==1 || m0_req!==0 || s2_we!==0 || dut.check_addr!==(32'h20000000+16*(faults%9)))bad("stale read");
 pc0=dut.ie_inst_addr_o;
 #1;if(fault_o!==1 || fault_pc_o!==pc0 || fault_code_o!==(faults<9 ? `ERR_USE_AFTER_FREE : `ERR_GEN_MISMATCH))bad("code");
 faults=faults+1;
 end else if(dut.fault_now!==0)bad("unexpected");
 end
 if(steps!=10+`LONG_N || n!=steps || faults!=10 || dut.fault_cnt_r!=10)bad("end");
 $fclose(f);$display("PASS pairs=%d faults=%d rolls=%d tick=%d",steps-10,faults,rolls,tick);$finish;
end
endmodule
