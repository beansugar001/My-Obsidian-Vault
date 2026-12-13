`include "defines.v"
`ifndef FREE_PIPE
`define FREE_PIPE 1
`endif
module mcu_memory_security #(parameter STAGED=`FREE_PIPE) (output wire qready,
    input  wire                   clk,
    input  wire                   rst_n,
    input  wire                   enable_i,
    input  wire [2:0]             operation_i,
    input  wire [`ADDR_WIDTH-1:0] addr_i,
    input  wire [`SIZE_WIDTH-1:0] size_i,
    input  wire [`TAG_WIDTH-1:0]  tag_i,
    input  wire [`ADDR_WIDTH-1:0] stack_ptr_i,
    input  wire                   oid_valid_i,
    input  wire [9:0]             oid_i,
    output reg [`ADDR_WIDTH-1:0] alloc_addr_o,
    output reg                   valid_o,
    output reg                   error_o,
    output reg [3:0]             error_type_o,
    output reg                   stack_overflow_o,
    output wire                   life,
    output reg [15:0]            issued,
    output wire                   ptr_freed_o,
    output wire                   hat_q_found_o,
    output wire [`ADDR_WIDTH-1:0] hat_q_base_o,
    output wire [`SIZE_WIDTH-1:0] hat_q_size_o,
    output wire [`GEN_WIDTH-1:0]  ptr_gen_o,
    input  wire [`ADDR_WIDTH-1:0] ptr_query_addr_i,
    input  wire                   ptr_query_en_i,
    input  wire                   ptr_query_oid_en_i,
    input  wire [9:0]             ptr_query_oid_i,
    output wire [3:0] qtag,output reg [9:0]             last_slot_o
);
// Fixed 256 x 64 byte slots, one command at a time. All memory access is synchronous.
// Metadata is not reset via a wide asynchronous clear: init writes one word per cycle.
localparam INIT=0,IDLE=1,SELECT=2,ALLOC=3,FREE=4,RETIRE=5,CHECK=6;
reg [2:0] state;
reg [7:0] index,init_idx;
reg [255:0] avail;
reg [7:0] fifo[0:7];
reg [2:0] head;
reg [3:0] depth;
reg [6:0] amount;
reg [3:0] label_r;
reg [5:0] off;
reg address_ok;
function [3:0] first;
 input [15:0] x;
 integer i;
 begin first=0;for(i=15;i>=0;i=i-1)if(x[i]) first=i;end
endfunction
wire [15:0] group;
wire [3:0] local_id[0:15];
genvar t;
generate for(t=0;t<16;t=t+1) begin:encoder
 assign group[t]=|avail[t*16+:16];
 assign local_id[t]=first(avail[t*16+:16]);
end endgenerate
wire [3:0] hi=first(group);
wire [7:0] chosen={hi,local_id[hi]};
wire [7:0] cmd_id=oid_valid_i?oid_i[7:0]:addr_i[13:6];
wire [7:0] query_id=ptr_query_oid_en_i?ptr_query_oid_i[7:0]:ptr_query_addr_i[13:6];
wire [7:0] rd=state==SELECT?chosen:(enable_i?cmd_id:query_id);
wire [7:0] evicted=fifo[head];
reg [55:0] data,buf_free;
wire active=data[55];
wire [7:0] magic=data[54:47];
wire [15:0] gens=data[46:31],frees=data[30:15];
wire [6:0] length=data[14:8];
wire [3:0] label_d=data[7:4],crc=data[3:0];
wire [15:0] nextgen=gens+16'd1;
wire [3:0] new_crc=index[5:2]^amount[3:0]^label_r^nextgen[3:0];
wire [55:0] created={1'b1,`PTR_MAGIC,nextgen,frees,amount,label_r,new_crc};
wire [55:0] released={1'b0,`PTR_FREED_MAGIC,gens,frees+16'd1,data[14:0]};
wire [3:0] fault=!address_ok || off!=0 || length==0 ? `ERR_ADDR_NOT_FOUND :
 !active ? `ERR_DOUBLE_FREE : magic!=`PTR_MAGIC ? `ERR_MAGIC_MISMATCH :
 (index[5:2]^length[3:0]^label_d^gens[3:0])!=crc ? `ERR_CHECKSUM : 4'd0;
wire retire=(state==RETIRE)||(!STAGED && state==FREE && fault==0);
wire write_en=state==INIT || state==ALLOC || retire;
wire [7:0] wa=state==INIT?init_idx:index;
wire [55:0] wr=state==INIT?56'd0:(state==ALLOC?created:(STAGED?buf_free:released));
(* ramstyle = "M10K" *) reg [55:0] entries[0:255];
always @(posedge clk) begin
 if(write_en)entries[wa]<=wr;
 data<=entries[rd];
end
reg q_pending,q_ok;
reg [7:0] qid;
reg [5:0] qoff;
assign qready=q_pending && state==IDLE && !enable_i && ptr_query_en_i &&
 qid==query_id && qoff==ptr_query_addr_i[5:0] && q_ok==(ptr_query_addr_i[31:6]=={18'h08000,query_id} && (!ptr_query_oid_en_i||ptr_query_oid_i[9:8]==0));
assign hat_q_found_o=qready && q_ok && {1'b0,qoff}<length;
assign hat_q_base_o=hat_q_found_o?{18'h08000,qid,6'd0}:0;
assign hat_q_size_o=hat_q_found_o?{9'd0,length}:0;
assign ptr_gen_o=hat_q_found_o?gens:0;
assign qtag=hat_q_found_o?label_d:0;
assign life=hat_q_found_o && active && magic==`PTR_MAGIC && gens>frees;
assign ptr_freed_o=hat_q_found_o && !active;
always @(posedge clk) begin
 if(!rst_n)begin
 state<=INIT;init_idx<=0;avail<={256{1'b1}};head<=0;depth<=0;
 q_pending<=0;valid_o<=0;error_o<=0;error_type_o<=0;alloc_addr_o<=0;
 last_slot_o<=0;issued<=0;stack_overflow_o<=0;index<=0;
 end else begin
 valid_o<=0;error_o<=0;stack_overflow_o<=0;error_type_o<=0;
 q_pending<=state==IDLE && !enable_i && ptr_query_en_i;
 qid<=query_id;qoff<=ptr_query_addr_i[5:0];
 q_ok<=ptr_query_addr_i[31:6]=={18'h08000,query_id} && (!ptr_query_oid_en_i||ptr_query_oid_i[9:8]==0);
 case(state)
 INIT:begin init_idx<=init_idx+1'b1;if(init_idx==255)state<=IDLE;end
 IDLE:if(enable_i)begin
  index<=cmd_id;address_ok<=addr_i[31:6]=={18'h08000,cmd_id} && (!oid_valid_i||oid_i[9:8]==0);off<=addr_i[5:0];
  case(operation_i)
  `OP_HALLOC:if(size_i==0 || size_i>64)begin error_o<=1;error_type_o<=`ERR_INVALID_PTR;end
    else begin state<=SELECT;amount<=size_i[6:0];label_r<=tag_i;end
  `OP_HFREE:state<=FREE;
  `OP_VALIDATE_PTR:state<=CHECK;
  `OP_STACK_CHECK:if(stack_ptr_i<32'h20008000)begin stack_overflow_o<=1;error_o<=1;error_type_o<=`ERR_STACK_OVERFLOW;end else valid_o<=1;
  default:begin error_o<=1;error_type_o<=`ERR_INVALID_OP;end
  endcase end
 SELECT:if(!(|group))begin state<=IDLE;error_o<=1;error_type_o<=`ERR_HAT_FULL;end
  else begin index<=chosen;state<=ALLOC;end
 ALLOC:begin
  state<=IDLE;avail[index]<=0;alloc_addr_o<={18'h08000,index,6'd0};
  last_slot_o<=index;issued<=nextgen;valid_o<=1;
 end
 FREE:if(fault!=0)begin state<=IDLE;error_o<=1;error_type_o<=fault;end
  else if(STAGED)begin state<=RETIRE;buf_free<=released;end
 CHECK:begin
  state<=IDLE;
  if(!address_ok || off>=length)begin error_o<=1;error_type_o<=`ERR_INVALID_PTR;end
  else if(!active)begin error_o<=1;error_type_o<=`ERR_USE_AFTER_FREE;end
  else if(magic!=`PTR_MAGIC)begin error_o<=1;error_type_o<=`ERR_INVALID_PTR;end
  else begin valid_o<=1;last_slot_o<=index;end
 end
 RETIRE:state<=IDLE;
 default:state<=INIT;
 endcase
 if(retire)begin
  state<=IDLE;valid_o<=1;last_slot_o<=index;
  if(depth==8)begin avail[evicted]<=1;fifo[head]<=index;head<=head+1'b1;end
  else begin fifo[depth[2:0]]<=index;depth<=depth+1'b1;end
 end
 end
end
endmodule
