`timescale 1ns/1ps
module unit;
reg clk=0,rst=0,en=0;
always #5 clk=~clk;
reg [2:0] op;
reg [31:0] addr;
wire [31:0] result;
wire valid,err;
wire [3:0] code;
hat_core_param #(.HAT_ENTRIES(64),.POOL_BLOCK_SIZE(16),.POOL_SHIFT(4),.MATCH_MODE(1),.MATCH_WIDTH(32),.ALLOC_MODE(5)) h(
 .clk(clk),.rst_n(rst),.enable_i(en),.operation_i(op),.addr_i(addr),.size_i(16'd16),.tag_i(4'h5),
 .stack_ptr_i(32'd0),.oid_valid_i(1'b0),.oid_i(10'b0),.ahead(32'd0),.ptr_query_en_i(1'b0),
 .ptr_query_addr_i(32'd0),.ptr_query_oid_en_i(1'b0),.ptr_query_oid_i(10'b0),
 .alloc_addr_o(result),.valid_o(valid),.error_o(err),.error_type_o(code));
integer i,n=0;
task check_lists;
integer j,s,b,k;
reg [63:0] seen_s,seen_b;
begin
if(h.slots_left!==h.blocks_left || h.live_count+h.quarantine_count+h.slots_left!==64)$fatal(1,"count");
s=h.slot_head;b=h.block_head;seen_s=0;seen_b=0;
for(j=0;j<h.slots_left;j=j+1) begin
 if(seen_s[s]!==0 || seen_b[b]!==0 || h.hat_table[s][8]!==0)$fatal(1,"chain");
 seen_s[s]=1;seen_b[b]=1;s=h.slots.link[s];b=h.blocks.link[b];
end
for(j=0;j<64;j=j+1) if(h.hat_table[j][8]) begin
 k=h.hat_table[j][35:30];
 if(seen_b[k]!==0 || seen_s[j]!==0)$fatal(1,"ownership");
 seen_b[k]=1;seen_s[j]=1;
end
if(!(&seen_s && &seen_b))$fatal(1,"missing");
end endtask
task tx(input integer action,input integer idx,input integer expected);
begin
@(negedge clk);en=1;op=action;addr=32'h20000000+idx*16;
@(negedge clk);en=0;
while(!valid && !err) @(negedge clk);
$display("TX %d %d %d %h %h %d %d",n,action,idx,result,code,h.live_count,h.quarantine_count);
if(expected==0) begin
 if(valid!==1 || err!==0 || (action==1 && result!==addr))$fatal(1,"return");
end else if(err!==1 || code!==expected[3:0])$fatal(1,"fault");
while(h.state!=0) @(negedge clk);
check_lists;n=n+1;
end endtask
initial begin #100000;$fatal(1,"timeout");end
initial begin
repeat(5) @(negedge clk);rst=1;repeat(66) @(negedge clk);
for(i=0;i<9;i=i+1)tx(1,i,0);
for(i=0;i<9;i=i+1)tx(2,i,0);
tx(2,8,8);tx(1,0,0);
if(h.issued!==2 || h.quarantine_queue[h.quarantine_head]!==32'h20000010)$fatal(1,"reuse");
for(i=9;i<64;i=i+1)tx(1,i,0);
tx(1,0,2);
for(i=9;i<25;i=i+1)tx(2,i,0);
for(i=1;i<17;i=i+1)tx(1,i,0);
tx(1,0,2);
$display("PASS UNIT %d",n);$finish;
end
endmodule
