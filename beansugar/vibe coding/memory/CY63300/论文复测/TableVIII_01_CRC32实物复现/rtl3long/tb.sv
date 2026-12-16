module tb;
reg clk=0,rst=0;
always #5 clk=~clk;
reg [31:0] rom[0:127],ram[0:16383];
wire [31:0] pc,addr,data,ra;
wire req,we;
wire [31:0] rd=ram[addr[15:2]];
wire [31:0] inst=req ? 32'h1 : rom[pc[8:2]];
tinyriscv dut(.clk(clk),.rst(rst),.rib_ex_req_o(req),.rib_ex_we_o(we),.rib_ex_addr_o(addr),
.rib_ex_data_i(rd),.rib_ex_data_o(data),.rib_pc_addr_o(pc),.rib_pc_data_i(inst),
`ifdef TAGGED
.rib_ex_tag_i(4'b0),
`endif
.jtag_reg_addr_i(5'd1),.jtag_reg_data_i(32'b0),.jtag_reg_we_i(1'b0),.jtag_reg_data_o(ra),
.rib_hold_flag_i(req),.jtag_halt_flag_i(1'b0),.jtag_reset_flag_i(1'b0),.int_i(8'b0));
integer i,t=0,wr=0,dwell=0;reg [31:0] park;
initial begin
 $readmemh("firmware.hex",rom);
 if(!$value$plusargs("park=%h",park))$fatal;
 repeat(6) @(negedge clk);rst=1;
end
always @(posedge clk)if(rst)begin
 t=t+1;
 if(t>1200000 || (^pc)===1'bx || pc>=512 || (^req)===1'bx)$fatal(1,"pc/t %h %d",pc,t);
 if(req)begin
  if((^{addr,we})===1'bx || addr[31:16]!=16'h2000 || addr[1:0]!=0)$fatal;
  if(we)begin
   if(dwell!=0 || (^data)===1'bx)$fatal;
   if(!((addr>=32'h20000400 && addr<32'h20000800)||(addr>=32'h20001000 && addr<32'h20009000)||(addr>=32'h2000f000 && addr<=32'h2000f020)))$fatal;
   ram[addr[15:2]]<=data;wr=wr+1;
   if(addr==32'h2000f000 && data==32'h43524331)dwell=1;
  end
 end
 if(dwell>0)begin
  dwell=dwell+1;
  if(dwell>12 && (ra!==park||pc<park||pc>park+8))$fatal;
  if(dwell==115)begin
   for(i=0;i<9;i=i+1)$display("MB %0d %08x",i,ram[15360+i]);
   $display("DONE %d %d RA %h",t,wr,ra);$finish;
  end
 end
end
endmodule
