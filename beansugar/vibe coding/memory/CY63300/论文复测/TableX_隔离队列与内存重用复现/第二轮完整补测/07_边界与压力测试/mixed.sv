integer fd,cmd,idx,old,size,seq,k;
reg [31:0] val,address;
initial begin
 fd=$fopen("ops.txt","r");if(!fd)$fatal;
 seq=0;
 $dumpfile("trace.vcd");$dumpvars(0,tb_table_x_suite);
 while($fscanf(fd,"%d %d %d %d %h",cmd,idx,old,size,val)==5)begin
 seq=seq+1;if(seq==90)$dumpoff;
 address=32'h20000000+idx*256;
 if(cmd==0)begin hard_reset();ok=1;err=0;lat=0;ec=0;res=0;end
 else do_op(cmd>2?5:cmd,cmd==1?0:address,cmd==1?size:0,cmd==1?1+old:0,lat,ok,err,ec,res);
 $write("M,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",seq,cmd,idx,ok,err,err?ec:0,lat,cmd==1?res:0,dut.quarantine_count,dut.quarantine_head,dut.quarantine_tail,dut.memory_pool_bitmap,dut.last_freed_ptr);
 for(k=0;k<8;k=k+1)$write(",%0d",dut.quarantine_queue[k]);
 for(k=0;k<4;k=k+1)$write(",%0d",dut.last_freed_addrs[k]);
 for(k=0;k<12;k=k+1)$write(",%0d,%0d,%0d",dut.hat_table[k],dut.ptr_alloc_count[k],dut.ptr_magic_table[k]);
 $display("");
 end
 $finish;
end
endmodule
