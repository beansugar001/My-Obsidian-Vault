module golden(input clk,rst, final_reg_we,alloc_ex,finish_op,hfailed,ldmeta_ex,mc_stall,hat_q_found,mc_hit,
input [4:0] final_reg_waddr, input [31:0] ie_inst_o,hresult,ie_reg1_rdata_o,mc_base,
input [15:0] issued,mc_gen,mc_size,input [9:0] slot,
output [74:0] payload);
 reg [31:0] has_pid;
 reg [15:0] version [0:31];
 reg [31:0] origin  [0:31];
 reg [15:0] extent  [0:31];
 reg [9:0]  slot_id [0:31];
 wire [9:0] hat_last_slot;
 wire       src_has_oid = has_pid[source_reg];
 wire [9:0] src_oid     = slot_id[source_reg];
 wire [4:0] source_reg = ie_inst_o[19:15];
 wire [15:0] snap      = version[source_reg];
 wire copy_pid = (ie_inst_o[6:0]==7'h13 && ie_inst_o[14:12]==3'd0 && has_pid[source_reg]);

 
assign hat_last_slot=slot;
integer jpid; always @(posedge clk) begin if(!rst) begin
     has_pid <= 0;
     for (jpid = 0; jpid < 32; jpid = jpid + 1) begin
       version[jpid] <= 0; origin[jpid] <= 0; extent[jpid] <= 0; slot_id[jpid] <= 10'd0;
     end
end else begin
     if (final_reg_we && final_reg_waddr != 5'd0) begin
       if (alloc_ex && finish_op && !hfailed) begin
         has_pid[final_reg_waddr] <= 1'b1;
         version[final_reg_waddr] <= issued;
         origin[final_reg_waddr]  <= hresult;
         extent[final_reg_waddr]  <= ie_reg1_rdata_o[15:0];
         slot_id[final_reg_waddr] <= hat_last_slot;
       end else if (ldmeta_ex && !mc_stall) begin
         has_pid[final_reg_waddr] <= hat_q_found || mc_hit;
         version[final_reg_waddr] <= mc_gen;
         origin[final_reg_waddr]  <= mc_base;
         extent[final_reg_waddr]  <= mc_size;
         slot_id[final_reg_waddr] <= src_oid;
       end else if (copy_pid) begin
         has_pid[final_reg_waddr] <= 1'b1;
         version[final_reg_waddr] <= snap;
         origin[final_reg_waddr]  <= origin[source_reg];
         extent[final_reg_waddr]  <= extent[source_reg];
         slot_id[final_reg_waddr] <= slot_id[source_reg];
       end else begin
         has_pid[final_reg_waddr] <= 1'b0;
         version[final_reg_waddr] <= 16'h0;
         origin[final_reg_waddr]  <= 32'h0;
         extent[final_reg_waddr]  <= 16'h0;
         slot_id[final_reg_waddr] <= 10'd0;
       end
     end

end end

assign payload={src_has_oid,snap,origin[source_reg],extent[source_reg],src_oid};
endmodule
module candidate(input clk,rst, final_reg_we,alloc_ex,finish_op,hfailed,ldmeta_ex,mc_stall,hat_q_found,mc_hit,
input [4:0] final_reg_waddr, input [31:0] ie_inst_o,hresult,ie_reg1_rdata_o,mc_base,
input [15:0] issued,mc_gen,mc_size,input [9:0] slot,
output [74:0] payload);
 // Single write port shared by allocation, metadata load and register copy.
 wire [9:0] hat_last_slot;
 wire [4:0] source_reg = ie_inst_o[19:15];
 reg [31:0] has_pid;
 wire src_has_oid = has_pid[source_reg];
 wire copy_pid = ie_inst_o[6:0]==7'h13 && ie_inst_o[14:12]==3'd0 && src_has_oid;
 wire [15:0] snap;
 wire [31:0] shadow_origin;
 wire [15:0] shadow_extent;
 wire [9:0] src_oid;
 
assign hat_last_slot=slot;
 wire shadow_we = rst && final_reg_we && final_reg_waddr != 0;
 wire take_alloc = alloc_ex && finish_op && !hfailed;
 wire take_meta = !take_alloc && ldmeta_ex && !mc_stall;
 wire next_valid = take_alloc || (take_meta ? (hat_q_found || mc_hit) : copy_pid);
 wire [72-1:0] shadow_data;
 wire [72-1:0] shadow_in =
     take_alloc ? {issued[15:0], hresult[31:0], ie_reg1_rdata_o[15:0], hat_last_slot[8-1:0]} :
     take_meta ? {mc_gen, mc_base, mc_size, src_oid[8-1:0]} :
     copy_pid ? shadow_data : 0;
 always @(posedge clk)
   if (!rst) has_pid <= 0;
   else if (shadow_we) has_pid[final_reg_waddr] <= next_valid;
 wire [8-1:0] short_oid;
 assign {snap,shadow_origin,shadow_extent,short_oid} = shadow_data;
 assign src_oid = short_oid;
 (* ram_style="distributed" *) reg [72-1:0] shadow_mem [0:31];
 always @(posedge clk)
   if (shadow_we && next_valid) shadow_mem[final_reg_waddr] <= shadow_in;
 assign shadow_data = src_has_oid ? shadow_mem[source_reg] : 0;

assign payload={src_has_oid,snap,shadow_origin,shadow_extent,src_oid};
endmodule
module diff;
reg clk=0,rst=0,final_reg_we=0,alloc_ex,finish_op,hfailed,ldmeta_ex,mc_stall,hat_q_found,mc_hit;
reg [4:0] final_reg_waddr;
reg [31:0] ie_inst_o,hresult,ie_reg1_rdata_o,mc_base;
reg [15:0] issued,mc_gen,mc_size;
reg [9:0] slot;
wire [74:0] gold,other;
golden g(.payload(gold),.*);
candidate c(.payload(other),.*);
integer i,j,bad=0,live=0,vis=0;
task compare_row;
begin
#1;
if (^gold===1'bx || ^other===1'bx)$fatal(1,"unknown row");
if(gold!==other)begin
bad=bad+1;
if (gold[74]!==other[74] || gold[74]) live=live+1;
if(bad<3)$display("difference step=%d row=%d ref=%h test=%h",i,ie_inst_o[19:15],gold,other);
end
vis=vis+1;
end endtask
initial begin
ie_inst_o=0; #2;clk=1;#2;clk=0;
for(i=0;i<4096;i=i+1)begin
 rst=(i%257!=0);
 final_reg_we=(i%11!=0); final_reg_waddr=(i*7+i/32)%32;
 ie_inst_o=0;ie_inst_o[19:15]=(i%5==0)?final_reg_waddr:(i*7+i/32-7)%32;
 if(i%8==1 || i%8==2)ie_inst_o[6:0]=7'h13;
 alloc_ex=(i%8==0 || i%8==5); finish_op=1; hfailed=(i%8==5);
 ldmeta_ex=(i%8==3 || i%8==4 || i%8==7);mc_stall=(i%8==7);
 if(mc_stall)final_reg_we=0;
 hat_q_found=i%8==3 && i%16==3;mc_hit=i%8==3 && !hat_q_found;
 slot=(i/8)%256;hresult=32'h20000000+64*slot;issued=i+1;ie_reg1_rdata_o=i%64+1;
 mc_base=hresult;mc_size=16;mc_gen=i+5;
 compare_row;clk=1;#1;clk=0;
 for(j=0;j<32;j=j+1)begin ie_inst_o[19:15]=j;compare_row;end
end
$display("CHECK rows=%d differences=%d valid_differences=%d",vis,bad,live);
if(bad!=0)$fatal(1,"raw mismatch");
$display("SHADOW_OK");$finish;
end endmodule
