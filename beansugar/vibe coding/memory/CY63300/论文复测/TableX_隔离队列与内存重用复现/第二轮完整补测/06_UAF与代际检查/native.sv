integer seq=0;
task step(input [2:0] cmd,input integer j);
begin
 do_op(cmd,cmd==1?0:A[j],cmd==1?16:0,1,lat,ok,err,ec,res);
 if(cmd==1)A[j]=res;
 ptr_query_en_i=1;ptr_query_addr_i=A[j];#1;
 seq=seq+1;
 $display("OBS,%0d,%0d,%0d,%h,%b,%b,%h,%0d,%b,%0d,%0d,%0d,%0d,%h",seq,cmd,j,A[j],ok,err,err?ec:0,lat,ptr_freed_o,ptr_gen_o,dut.quarantine_count,dut.quarantine_head,dut.quarantine_tail,dut.memory_pool_bitmap);
 if((^{ok,err,ptr_gen_o,ptr_freed_o})===1'bx || (ok===err)||lat==400)$fatal;
 ptr_query_en_i=0;
end endtask
initial begin
 $dumpfile("trace.vcd");$dumpvars(0,tb_table_x_suite);
 hard_reset();
 for(i=0;i<9;i=i+1)step(1,i);
 for(i=0;i<9;i=i+1)step(5,i);
 for(i=0;i<8;i=i+1)step(2,i);
 for(i=0;i<8;i=i+1)step(5,i);
 step(2,8);step(5,0);step(5,8);
 step(1,0);step(5,0);step(5,0);step(2,0);step(2,0);
 hard_reset();step(1,0);step(2,0);step(1,1);
 $finish;
end
endmodule
