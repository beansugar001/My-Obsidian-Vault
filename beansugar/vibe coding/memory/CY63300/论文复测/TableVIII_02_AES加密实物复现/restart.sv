module tb;
reg clk=0,rst=0;
always #5 clk=~clk;
reg [31:0] rom[0:511],ram[0:16383];
wire [31:0] pc,addr,data,ra;
wire req,we;
wire [31:0] rd=addr<2048 ? rom[addr[10:2]] : ram[addr[15:2]];
wire [31:0] inst=req ? 32'h1 : rom[pc[10:2]];
tinyriscv dut(.clk(clk),.rst(rst),.rib_ex_req_o(req),.rib_ex_we_o(we),.rib_ex_addr_o(addr),
.rib_ex_data_i(rd),.rib_ex_data_o(data),.rib_pc_addr_o(pc),.rib_pc_data_i(inst),
`ifdef TAGGED
.rib_ex_tag_i(4'b0),
`endif
.jtag_reg_addr_i(5'd1),.jtag_reg_data_i(32'b0),.jtag_reg_we_i(1'b0),.jtag_reg_data_o(ra),
.rib_hold_flag_i(req),.jtag_halt_flag_i(1'b0),.jtag_reset_flag_i(1'b0),.int_i(8'b0));

integer again=0;
integer i,t=0,dwell=0,n,words;
reg [31:0] park,expected[0:4095];string base;
initial begin
 if(!$value$plusargs("park=%h",park)||!$value$plusargs("base=%s",base)||!$value$plusargs("n=%d",n)||!$value$plusargs("words=%d",words))$fatal;
 $readmemh({base,".hex"},rom);
 $readmemh({base,".expected"},expected,0,words-1);
 ram[15360]=17;
 repeat(6) @(negedge clk);rst=1;
end
always @(posedge clk)if(rst)begin
 t=t+1;
 if(t>6000000 || (^pc)===1'bx || pc>park+8 || (^req)===1'bx)$fatal(1,"pc/t %h %d",pc,t);
 if(req)begin
  if((^{addr,we})===1'bx || addr[1:0]!=0)$fatal;
  if(we)begin
   if(dwell!=0 || (^data)===1'bx)$fatal;
   if(!((addr>=32'h20001000 && addr<32'h200030b0)||(addr>=32'h20004000 && addr<32'h20004000+words*4)||(addr>=32'h2000f000 && addr<=32'h2000f0b0)))$fatal;
   ram[addr[15:2]]<=data;
   if(addr==32'h2000f010 && data==32'h41455331)dwell=1;
  end else if((^rd)===1'bx)$fatal(1,"unknown read %h",addr);
 end
 if(again==1 && ram[15362]===3 && ram[15363]===0)begin
 if(ram[15360]!==19||ram[15376]!==18||ram[15392]!==18||ram[15378]!==1||ram[15394]!==1||ram[15364]!==0||ram[15388]!==0||ram[15404]!==0)$fatal;
 for(i=0;i<4;i=i+1)if(ram[15382+i]!==expected[i]||ram[15398+i]!==expected[i])$fatal;
 if(ram[4096]!==32'h33221100)$fatal;
 $display("RESTART PASS seq=%d old=%d oldPass=%d newPass=%d flags=%h,%h,%h firstInput=%h oldFirst=%h",ram[15360],ram[15376],ram[15378],ram[15363],ram[15364],ram[15388],ram[15404],ram[4096],ram[15382]);$finish;
 end
 if(dwell>0)begin
  dwell=dwell+1;
  if(dwell>12 && (ra!==park||pc<park||pc>park+8))$fatal;
  if(dwell==115)begin
   for(i=0;i<words;i=i+1)if(ram[4096+i]!==expected[i])$fatal(1,"cipher %d %h %h",i,ram[4096+i],expected[i]);
   for(i=0;i<45;i=i+1)$display("MB %0d %08x",i,ram[15360+i]);
   for(i=0;i<10;i=i+1)if(ram[15376+i]!==ram[15392+i])$fatal;
   for(i=0;i<4;i=i+1)if(ram[15382+i]!==expected[i])$fatal;
   if(ram[15360]!==18||ram[15361]!==0||ram[15362]!==4||ram[15363]!==n||ram[15376]!==18||ram[15377]!==0||ram[15378]!==n||ram[15380]-ram[15379]!==ram[15381]||ram[15381]===0||ram[15388]!==32'h41455331||ram[15404]!==32'h41455331)$fatal;
   $display("PASS cycles=%0d total=%0d",ram[15381],t); @(negedge clk);rst=0;dwell=0;again=1;repeat(6) @(negedge clk);rst=1;
  end
 end
end
endmodule
