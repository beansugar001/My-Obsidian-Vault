`timescale 1ns/1ps
`include "defines.v"
module burst8;
reg clk=0,rst=0,en=0;always #5 clk=~clk;
reg [2:0] op;reg [31:0] addr;
wire [31:0] outaddr;wire valid,err;
hat_core_param #(.POOL_BLOCK_SIZE(64),.POOL_SHIFT(6),.ALLOC_MODE(`HAT_ALLOC_MODE),.PARALLEL_WIDTH(8)) u(
.clk(clk),.rst_n(rst),.enable_i(en),.operation_i(op),.addr_i(addr),.size_i(16'd32),.tag_i(4'hf),.stack_ptr_i(0),
.oid_valid_i(1'b0),.oid_i(10'd0),.alloc_addr_o(outaddr),.valid_o(valid),.error_o(err),
.ptr_query_addr_i(0),.ptr_query_en_i(1'b0),.ptr_query_oid_en_i(1'b0),.ptr_query_oid_i(10'd0));
integer pops=0,skip=0,i,j,idx;
always @(posedge clk)begin
 if(u.fpop8)pops=pops+1;
 if(u.fskip8)skip=skip+1;
end
task request(input [2:0] kind,input integer block);
begin
 @(negedge clk);en=1;op=kind;addr=32'h20000000+64*block;
 @(negedge clk);en=0;
 while(valid!==1)begin if(err!==0)$fatal(1,"error");@(negedge clk);end
 if(err!==0)$fatal(1,"error response");
 if(kind==`OP_HALLOC && outaddr!==addr)$fatal(1,"block %d got %h",block,outaddr);
end endtask
initial begin
 repeat(4)@(negedge clk);rst=1;repeat(260)@(negedge clk);
 for(i=0;i<32;i=i+1)request(`OP_HALLOC,i);
 for(i=0;i<20;i=i+1)begin
  request(`OP_HFREE,i);
  if(u.fcount8!==((i<8)?0:(i<16)?i-7:8))$fatal(1,"occupancy");
 end
 if(skip!=4)$fatal(1,"overflow");
 for(i=0;i<12;i=i+1)begin
  request(`OP_HALLOC,i);
  if(u.ptr_alloc_count[i]!==2)$fatal(1,"generation");
 end
 if(pops!=8 || u.fcount8!==0)$fatal(1,"drain");
 for(i=12;i<20;i=i+1)if(u.hat_table[i][9:8]!==`MEM_QUARANTINE)$fatal(1,"quarantine");
 for(j=0;j<3;j=j+1)begin
  for(i=0;i<8;i=i+1)request(`OP_HFREE,(j==0?20:j==1?0:12)+((i*3)%8));
  for(i=0;i<8;i=i+1)begin
   idx=j==0?12+i:(j==1?20:0)+((i*3)%8);
   request(`OP_HALLOC,idx);
  end
 end
 if(pops!=32 || skip!=4 || u.fcount8!==0)$fatal(1,"wrap");
 $display("BURST_PASS pops=%0d full_skip=%0d",pops,skip);$finish;
end
initial #2000000 $fatal(1,"timeout");
endmodule
