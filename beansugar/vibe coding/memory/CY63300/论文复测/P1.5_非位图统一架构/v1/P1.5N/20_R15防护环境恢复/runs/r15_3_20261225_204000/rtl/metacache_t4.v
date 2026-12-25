`ifndef CAP
`define CAP 8
`endif
`ifndef POL
`define POL 4
`endif
`ifndef PIPE
`define PIPE 0
`endif
module metacache_t4 #(parameter N=`CAP,P=`POL,PIPE=`PIPE,W=1)(input wire [3:0] tag_in,
 input wire pid_ok, input wire [9:0] oid, new_oid, input wire [15:0] snapshot,new_gen,new_size,input wire [3:0] new_tag,
    input  wire        clk,
    input  wire        rst,
    input  wire        en_i,           /* 1 on LDMeta or checked load/store */
    input  wire        is_ldmeta_i,    /* 1 on LDMeta instruction */
    input  wire [31:0] query_addr_i,   /* effective address or pointer base */
    input  wire        inv_en_i,       /* 1 on hfree completion to mark cached line freed */
    input  wire [31:0] inv_addr_i,
    input  wire        realloc_inv_en_i,   /* 1 on halloc completion to invalidate stale freed line for reused addr */
    input  wire [31:0] realloc_inv_addr_i,

    /* Direct Eq. 4 / HAT lookup port from u_hat */
    input  wire        hat_found_i,
    input  wire [31:0] hat_base_i,
    input  wire [15:0] hat_size_i,
    input  wire [15:0] hat_gen_i,
    input  wire        hat_freed_i,
    input  wire        hat_life_i,

    output wire        mc_hit_o,
    output wire        mc_stall_o,
    output reg         mc_refill_done_o,
    output wire [31:0] mc_base_o,
    output wire [15:0] mc_size_o,
    output wire [15:0] mc_gen_o,
    output wire        mc_freed_o,
    output wire        mc_life_o,
    output reg  [31:0] mc_hit_cnt_o,
    output reg  [31:0] mc_miss_cnt_o
);
reg [N-1:0] valid;
reg [9:0] line_oid[0:N-1];
reg [9:0] saved_oid;
reg saved_pid;
reg [N-1:0] pidline;
integer install_count=0,pid_hits=0,no_pid=0;
reg [31:0] base[0:N-1];
reg [15:0] size[0:N-1],gen[0:N-1];
reg [3:0] tag[0:N-1],age[0:N-1];
reg [5:0] idle[0:N-1];
reg [N-1:0] life,freed;
reg [3:0] rr,victim;
reg [1:0] state;
reg [69:0] saved;
integer i,j;
reg [3:0] hitidx,sel;
reg hit;
reg [9:0] best,score;
always @* begin
 hit=0;hitidx=0;best=0;sel=0;score=0;
 for(i=0;i<N;i=i+1) begin
  if(valid[i] && pid_ok && pidline[i] && oid==line_oid[i] && gen[i]==snapshot && query_addr_i>=base[i] && query_addr_i-base[i]<size[i]) begin hit=1;hitidx=i;end
  score=128+age[i];
  if(P==1)score=(rr==i)?256:1;
  if(P==4)score=128+age[i]-W*(tag[i][1:0]+tag[i][2]);
  if(P==5)score=128+age[i]-16*(2*tag[i][1:0]+tag[i][2]);
  if(P==6)score=128+idle[i]-2*(tag[i][1:0]+tag[i][2]);
  if(!valid[i])score=512-i;
  if(score>best)begin best=score;sel=i;end
 end
end
assign mc_hit_o=hit;
assign mc_stall_o=en_i && (state!=0 || (!hit && hat_found_i && !mc_refill_done_o));
assign mc_base_o=hit?base[hitidx]:hat_base_i;
assign mc_size_o=hit?size[hitidx]:hat_size_i;
assign mc_gen_o=hit?gen[hitidx]:hat_gen_i;
assign mc_life_o=hit?life[hitidx]:hat_life_i;
assign mc_freed_o=hit?freed[hitidx]:hat_freed_i;
wire touch=en_i && state==0 && hit && !mc_refill_done_o;
wire install=state==2;
wire [3:0] updated=realloc_inv_en_i?sel:(install?victim:hitidx);
always @(posedge clk) begin
 if(!rst)begin
 pidline<=0;install_count<=0;pid_hits<=0;no_pid<=0;valid<=0;rr<=0;state<=0;life<=0;freed<=0;mc_hit_cnt_o<=0;mc_miss_cnt_o<=0;mc_refill_done_o<=0;victim<=0;saved<=0;
 for(j=0;j<N;j=j+1)begin age[j]<=j;idle[j]<=0;base[j]<=0;size[j]<=0;gen[j]<=0;tag[j]<=0;end
 end else begin
 mc_refill_done_o<=0;
 for(j=0;j<N;j=j+1)begin
 // P14d candidate: one resident line per base after refill.
 if(install && j!=victim && valid[j] && base[j]==saved[69:38])valid[j]<=0;
 if(inv_en_i && base[j]==inv_addr_i)begin life[j]<=0;freed[j]<=1;end
 if(realloc_inv_en_i && base[j]==realloc_inv_addr_i)valid[j]<=0;
 if(install||touch||realloc_inv_en_i)begin
 if(j==updated)idle[j]<=0;else if(idle[j]<63)idle[j]<=idle[j]+1'b1;
 if((install||P>2) && !(install && (&valid) && !saved[5]))begin
 if(j==updated)age[j]<=0;else if(age[j]<age[updated])age[j]<=age[j]+1'b1;
 end end end
 if(realloc_inv_en_i)begin
  valid[sel]<=1;pidline[sel]<=1;line_oid[sel]<=new_oid;gen[sel]<=new_gen;
  base[sel]<=realloc_inv_addr_i;size[sel]<=new_size;life[sel]<=1;freed[sel]<=0;tag[sel]<=new_tag;
  install_count<=install_count+1;
 end
 if(touch)pid_hits<=pid_hits+1;
 case(state)
 0:if(touch)mc_hit_cnt_o<=mc_hit_cnt_o+1'b1;
 else if(en_i && !hit && hat_found_i && !mc_refill_done_o)begin
 if(!pid_ok)no_pid<=no_pid+1; saved_oid<=oid;saved_pid<=pid_ok;mc_miss_cnt_o<=mc_miss_cnt_o+1'b1;
 if(!PIPE)victim<=sel;
 state<=1;end
 1:begin
 if(PIPE)victim<=sel;
 saved<={hat_base_i,hat_size_i,hat_gen_i,tag_in,hat_life_i,hat_freed_i};
 state<=2;end
 2:begin
 {base[victim],size[victim],gen[victim],tag[victim],life[victim],freed[victim]}<=saved;
 line_oid[victim]<=saved_oid;pidline[victim]<=saved_pid;valid[victim]<=1;rr<=(victim+1)%N;state<=0;mc_refill_done_o<=1;end
 endcase end end
endmodule
