from pathlib import Path
import shutil
p=Path('D:/CY_SIM/P15b01')
w=Path('D:/CY_SIM/P15dual')
w.mkdir(exist_ok=True)
shutil.copytree(p/'rtl',w/'rtl',dirs_exist_ok=True)
for f in ['top.v','run.tcl']:shutil.copy(p/f,w/f)
a=(p/'rtl/hat_core_param.v').read_text().splitlines()
assert 'ST_ALLOCATE:' in a[779]
def sub(i,j,s=''):
 a[i-1:j]=[s]+['']*(j-i)
sub(3,25,'// Fixed size double free-list allocator, one slot and one block per object.')
sub(77,78,'    output wire [3:0] quarantine_count_o')
sub(115,119)
sub(132,136)
sub(157,162)
sub(173,193)
sub(231,382)
sub(498,515,"""
wire [HAT_IDX_W-1:0] slot_head, block_head;
wire [LIVE_CNT_W-1:0] slots_left, blocks_left;
wire init_node = state==ST_INIT;
wire can_pop = slots_left!=0 && blocks_left!=0;
wire commit_alloc = state==ST_ALLOCATE && can_pop && free_index==slot_head &&
   (hat_table[slot_head][9:8]==@MEM_FREE || hat_table[slot_head][9:8]==@MEM_FREED);
wire recycle = state==ST_FREE && wr_found && ptr_magic_table[wr_slot]==`PTR_MAGIC &&
  verify_checksum_idx(wr_slot) && quarantine_count==@QUARANTINE_DEPTH;
wire [HAT_IDX_W-1:0] old_slot = quarantine_slot[quarantine_head];
wire [HAT_IDX_W-1:0] old_block = (quarantine_queue[quarantine_head]-heap_base_reg)>>POOL_SHIFT;
index_chain #(HAT_ENTRIES,HAT_IDX_W,LIVE_CNT_W) slots(
 .clk(clk),.rst_n(rst_n),.init(init_node),.idx(search_index),.pop(commit_alloc),
 .push(recycle),.returned(old_slot),.head(slot_head),.count(slots_left));
index_chain #(HAT_ENTRIES,HAT_IDX_W,LIVE_CNT_W) blocks(
 .clk(clk),.rst_n(rst_n),.init(init_node),.idx(search_index),.pop(commit_alloc),
 .push(recycle),.returned(old_block),.head(block_head),.count(blocks_left));
wire [HAT_IDX_W-1:0] wr_blk=block_head;""")
sub(528,528,' end else if (commit_alloc) begin')
for i,j in [(570,572),(578,580),(586,589),(592,593),(602,605),(617,620),(687,779),(791,792),(814,817),(879,879),(892,910)]:sub(i,j)
sub(644,657,""" if(size_i==0 || size_i>POOL_BLOCK_SIZE) begin
 state<=ST_ERROR; error_type_o<=@ERR_INVALID_OP; error_o<=1;
 end else if(!can_pop) begin
 state<=ST_ERROR; error_type_o<=@ERR_HAT_FULL; error_o<=1;
 end else begin
 search_groups_o<=0; free_index<=slot_head; state<=ST_ALLOCATE;
 end""")
sub(781,789,' chosen_blk=block_head; if(commit_alloc) begin')
a=a[:a.index('endmodule')+1]
a.append("""
module index_chain #(parameter N=64, W=6, CW=7)(
 input wire clk,rst_n,init,pop,push,
 input wire [W-1:0] idx,returned,
 output reg [W-1:0] head,
 output reg [CW-1:0] count
);
 // Recycled prefix in FIFO order, followed by never-used nodes.
 // Only the first count links are accessible. Pop and push are exclusive.
 reg [W-1:0] link [0:N-1];
 reg [W-1:0] tail;
 reg [CW-1:0] recycled;
 always @(posedge clk) begin
   if(!rst_n) begin head<=0; count<=0; recycled<=0; tail<=0; end
   else if(init) begin
     link[idx]<=idx+1'b1;
     if(idx==N-1) count<=N;
   end else if(pop) begin
     head<=link[head]; count<=count-1'b1;
     if(recycled!=0) recycled<=recycled-1'b1;
   end else if(push) begin
     if(recycled==0) begin link[returned]<=head; head<=returned; end
     else begin link[returned]<=link[tail]; link[tail]<=returned; end
     tail<=returned; count<=count+1'b1; recycled<=recycled+1'b1;
   end
 end
endmodule
""")
(w/'rtl/hat_core_param.v').write_text('\n'.join(l.replace('@MEM','`MEM').replace('@ERR','`ERR').replace('@QUAR','`QUAR') for l in a if l.strip())+'\n')
m=w/'rtl/mcu_memory_security.v'
m.write_text(m.read_text().replace(', .bitmap_consistent_o()',''))
base=(p/'all.v').read_text().replace('HAT_ALLOC_MODE 1','HAT_ALLOC_MODE 5')
(w/'all.v').write_text(base)
(w/'unit.v').write_text("""`timescale 1ns/1ps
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
""")
shutil.copy(p/'end.vh',w/'end.vh')

