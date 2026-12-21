integer i,f,j,refidx,expected,outer,loads,init,first,last,hs,ms,t0,t1,service,hits,misses,active,checked;
wire [63:0] tick=dut.u_csr_reg.cycle;
wire [31:0] mark=dut.u_regs.regs[31];
initial begin
 for(i=0;i<4096;i=i+1)rom[i]=32'h13;
 $readmemh("fw.hex",rom);
 f=$fopen("ws.csv","w");$fwrite(f,"loads,start,end_ex,hits,misses,service,checksum\n");
 repeat(5)@(negedge clk);rst=1;
 init=0;expected=0;loads=0;hits=0;misses=0;active=0;service=0;checked=0;
 while(mark!==99)begin
 @(posedge clk);
 if(tick>15000000 || (tick>5 && ((^{dut.freeze,s2_we,fault_o})===1'bx || fault_o)))begin $display("FAIL bus tick=%d",tick);$finish;end
 if(dut.finish_op)begin
 if(dut.hfailed!==0 || dut.hresult!==32'h20000000+init*32)begin $display("FAIL allocation");$finish;end
 init=init+1;
 end
 if(mark==2 && dut.checked_access)begin
 if(!active)begin
 if(loads==0)begin first=tick;hs=dut.mc_hit_cnt;ms=dut.mc_miss_cnt;end
 refidx=(`POL==3) ? loads%16 : ((loads%2==0)?(loads/2)%2:2+(loads/2)%14);
 if(dut.check_addr!==(32'h20000000+refidx*32) || dut.qtag!==((`POL==4 && refidx<2)?4'hf:4'h3) || dut.hat_q_size!==32)begin $display("FAIL address loads=%d addr=%h idx=%d tag=%h size=%d",loads,dut.check_addr,refidx,dut.qtag,dut.hat_q_size);$finish;end
 active=1;if(dut.mc_hit)hits=hits+1;else misses=misses+1;
 end
 service=service+1;
 if(!dut.mc_stall)begin
 if(dut.reject!==0 || m0_req!==1 || m0_we!==0 || m0_rdata!==refidx)begin $display("FAIL data loads=%d data=%h idx=%d",loads,m0_rdata,refidx);$finish;end
 expected=expected+refidx;active=0;loads=loads+1;last=tick+1;
 if(loads%10000==0 || loads==`LONG_N)begin $fwrite(f,"%0d,%0d,%0d,%0d,%0d,%0d,%0d\n",loads,first,last,hits,misses,service,expected);$fflush(f);end
 end end
 end
 if(init!=16 || loads!=`LONG_N || dut.u_regs.regs[25]!==expected || dut.mc_hit_cnt-hs!==hits || dut.mc_miss_cnt-ms!==misses)begin $display("FAIL count/sum %d %d %d %d %d",init,loads,dut.u_regs.regs[25],expected,hits);$finish;end
 $display("PASS loads=%d hits=%d misses=%d elapsed=%d",loads,hits,misses,last-first);$fclose(f);$finish;
end
endmodule
