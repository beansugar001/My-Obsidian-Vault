integer lap,j;
initial begin
 hard_reset();
 for(j=0;j<9;j=j+1)begin
 do_op(1,0,16,1,lat,ok,err,ec,res);
 if(ok!==1||res!==32'h20000000+j*256)$fatal;
 A[j]=res;
 end
 for(j=0;j<8;j=j+1)begin do_op(2,A[j],0,0,lat,ok,err,ec,res);if(ok!==1)$fatal;end
 for(lap=1;lap<=65536;lap=lap+1)begin
 for(j=0;j<9;j=j+1)begin
 do_op(2,A[(j+8)%9],0,0,lat,ok,err,ec,res);
 if(ok!==1||err!==0||dut.quarantine_count!==8)$fatal;
 do_op(1,0,16,1,lat,ok,err,ec,res);
 if(ok!==1||err!==0||res!==A[j]||dut.ptr_alloc_count[j]!==((lap+1)&65535))$fatal;
 end
 if(lap%1024==0||lap>=65533)begin
 $display("LAP,%d,%d,%d,%d,%h",lap,dut.ptr_alloc_count[0],dut.quarantine_head,dut.quarantine_count,dut.memory_pool_bitmap);$fflush();
 end
 end
 $finish;
end
endmodule
