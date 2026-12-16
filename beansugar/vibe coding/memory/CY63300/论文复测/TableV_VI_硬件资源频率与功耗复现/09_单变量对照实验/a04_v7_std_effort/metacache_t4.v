`ifndef CAP
`define CAP 8
`endif
`ifndef POL
`define POL 4
`endif
`ifndef PIPE
`define PIPE 0
`endif
module metacache_t4 #(parameter N=`CAP,P=`POL,PIPE=`PIPE,W=1)(input wire ready_in,input wire [3:0] tag_in,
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
reg [31:0] base[0:N-1];
reg [15:0] size[0:N-1],gen[0:N-1];
reg [3:0] tag[0:N-1],age[0:N-1];
reg [5:0] idle[0:N-1];
reg [N-1:0] life,freed;
reg [3:0] rr,victim;
reg [1:0] state;
reg [69:0] saved;
integer i,j;
// Fixed 8-way P4 W=1. Aligned non-overlapping objects of 1..64 bytes.
wire [7:0] match8,win;
wire [69:0] lane[0:7];
reg [5:0] rank8[0:7];
genvar k,m;
generate for(k=0;k<8;k=k+1) begin:ways
 assign match8[k]=valid[k] && query_addr_i[31:6]==base[k][31:6] && {1'b0,query_addr_i[5:0]}<size[k][6:0];
 assign lane[k]={70{match8[k]}} & {base[k],size[k],gen[k],life[k],freed[k]};
 // rank captured on miss, winner selected in existing refill state 1.
 always @(posedge clk) rank8[k]<=!valid[k]?6'd32:6'd8+age[k]-tag[k][1:0]-tag[k][2];
 wire [7:0] dominates;
 for(m=0;m<8;m=m+1) begin:duel
  assign dominates[m]=(k==m)?1'b1:(k<m)?rank8[k]>=rank8[m]:rank8[k]>rank8[m];
 end
 assign win[k]=&dominates;
end endgenerate
function [3:0] encode;
 input [7:0] x;
 begin encode={1'b0,|x[7:4],|(x&8'hcc),|(x&8'haa)};end
endfunction
wire [3:0] hitidx=encode(match8),sel=encode(win);
wire hit=|match8;
wire [69:0] selected=lane[0]|lane[1]|lane[2]|lane[3]|lane[4]|lane[5]|lane[6]|lane[7];
assign mc_hit_o=hit;
assign mc_stall_o=en_i && (state!=0 || (!hit && (!ready_in || hat_found_i)));
assign {mc_base_o,mc_size_o,mc_gen_o,mc_life_o,mc_freed_o}=hit?selected:{hat_base_i,hat_size_i,hat_gen_i,hat_life_i,hat_freed_i};

wire touch=en_i && state==0 && hit && !mc_refill_done_o;
wire install=state==2;
wire [3:0] updated=install?victim:hitidx;
always @(posedge clk) begin
 if(!rst)begin
 valid<=0;rr<=0;state<=0;life<=0;freed<=0;mc_hit_cnt_o<=0;mc_miss_cnt_o<=0;mc_refill_done_o<=0;victim<=0;saved<=0;
 for(j=0;j<N;j=j+1)begin age[j]<=j;idle[j]<=0;base[j]<=0;size[j]<=0;gen[j]<=0;tag[j]<=0;end
 end else begin
 mc_refill_done_o<=0;
 for(j=0;j<N;j=j+1)begin
 if(inv_en_i && base[j]==inv_addr_i)begin life[j]<=0;freed[j]<=1;end
 if(realloc_inv_en_i && base[j]==realloc_inv_addr_i)valid[j]<=0;
 if(install||touch)begin
 if(j==updated)idle[j]<=0;else if(idle[j]<63)idle[j]<=idle[j]+1'b1;
 if(install||P>2)begin
 if(j==updated)age[j]<=0;else if(age[j]<age[updated])age[j]<=age[j]+1'b1;
 end end end
 case(state)
 0:if(touch)mc_hit_cnt_o<=mc_hit_cnt_o+1'b1;
 else if(en_i && !hit && hat_found_i)begin
 mc_miss_cnt_o<=mc_miss_cnt_o+1'b1;
 
 state<=1;end
 1:begin
 victim<=sel;
 saved<={hat_base_i,hat_size_i,hat_gen_i,tag_in,hat_life_i,hat_freed_i};
 state<=2;end
 2:begin
 {base[victim],size[victim],gen[victim],tag[victim],life[victim],freed[victim]}<=saved;
 valid[victim]<=1;rr<=(victim+1)%N;state<=0;mc_refill_done_o<=1;end
 endcase end end
endmodule
