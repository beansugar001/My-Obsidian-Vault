module tb_table_x_fullcpu;
reg clk=0,rst=0,en=0;
always #5 clk=~clk;
integer ws,i,j,k,idx,cyc,h,m,f,begc,hi,lo,total,check,hit0,miss0;
wire [31:0] a=32'h20000000+(idx<<5);
wire [3:0] t=(`POL==4 && idx<2)?4'hf:4'h3;
wire hit,stall;
wire [31:0] hc,mc,base;
metacache_t4 dut(.clk(clk),.rst(rst),.en_i(en),.is_ldmeta_i(1'b0),.query_addr_i(a),.inv_en_i(1'b0),.inv_addr_i(0),.realloc_inv_en_i(1'b0),.realloc_inv_addr_i(0),.tag_in(t),.hat_found_i(1'b1),.hat_base_i(a),.hat_size_i(16'd32),.hat_gen_i(16'd1),.hat_freed_i(1'b0),.hat_life_i(1'b1),.mc_hit_o(hit),.mc_stall_o(stall),.mc_base_o(base),.mc_hit_cnt_o(hc),.mc_miss_cnt_o(mc));
task access1;
 input integer o;
 begin
 idx=o;en=1;
 @(posedge clk);
 if((^{hit,stall})===1'bx)begin $display("FAIL XZ");$finish;end
 if(hit)begin h=h+1;if(idx<2)hi=hi+1;else lo=lo+1;end else m=m+1;
 check=0;
 while(stall)begin @(posedge clk);check=check+1;if(check>10)begin $display("FAIL timeout");$finish;end end
 if(hit!==1 || base!==a)begin $display("FAIL wrong base");$finish;end
 cyc=cyc+1+check;
 @(negedge clk);en=0;
 end
endtask
function integer seq;
 input integer x;
 begin
 if(`POL==3 || ws==1)seq=x%ws;
 else if(x%2==0)seq=(x/2)%2;
 else seq=2+(x/2)%(ws-2);
 end
endfunction
initial begin
 f=$fopen("mc.csv","w");
 $fwrite(f,"mc,policy,ws,n,hits,misses,first_two_hits,other_hits,active_cycles\n");
 for(k=0;k<7;k=k+1)begin
 case(k)
 0:ws=4;1:ws=8;2:ws=16;3:ws=32;4:ws=1;5:ws=64;6:ws=9;
 endcase
 rst=0;repeat(3)@(negedge clk);rst=1;
 for(i=0;i<ws;i=i+1)access1(i);
 for(i=0;i<10000;i=i+1)access1(seq(i));
 hit0=hc;miss0=mc;cyc=0;h=0;m=0;hi=0;lo=0;
 for(i=0;i<`LONG_N;i=i+1)begin
 access1(seq(i));
 if((i+1)%100000==0 || i+1==`LONG_N)begin
 if(hc-hit0!==h || mc-miss0!==m || h+m!=i+1)begin $display("FAIL count");$finish;end
 $fwrite(f,"%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d\n",`CAP,`POL,ws,i+1,h,m,hi,lo,cyc);$fflush(f);
 end end end
 $fclose(f);$display("PASS 7 ws");$finish;
end
endmodule
