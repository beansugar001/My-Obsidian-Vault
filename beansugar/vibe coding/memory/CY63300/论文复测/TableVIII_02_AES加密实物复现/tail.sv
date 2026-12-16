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
 if(dwell>0)begin
  dwell=dwell+1;
  if(dwell>12 && (ra!==park||pc<park||pc>park+8))$fatal;
  if(dwell==115)begin
   for(i=0;i<words;i=i+1)if(ram[4096+i]!==expected[i])$fatal(1,"cipher %d %h %h",i,ram[4096+i],expected[i]);
   for(i=0;i<45;i=i+1)$display("MB %0d %08x",i,ram[15360+i]);
   for(i=0;i<10;i=i+1)if(ram[15376+i]!==ram[15392+i])$fatal;
   for(i=0;i<4;i=i+1)if(ram[15382+i]!==expected[i])$fatal;
   if(ram[15360]!==18||ram[15361]!==0||ram[15362]!==4||ram[15363]!==n||ram[15376]!==18||ram[15377]!==0||ram[15378]!==n||ram[15380]-ram[15379]!==ram[15381]||ram[15381]===0||ram[15388]!==32'h41455331||ram[15404]!==32'h41455331)$fatal;
   $display("PASS cycles=%0d total=%0d",ram[15381],t);$finish;
  end
 end
end
endmodule
