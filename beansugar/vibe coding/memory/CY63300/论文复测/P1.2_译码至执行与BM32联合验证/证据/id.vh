integer file12;reg [31:0] pc12,op12;reg [63:0] time12;reg ok12;
initial begin file12=$fopen("decode.csv","w");$fdisplay(file12,"id,ex,pc,op");end
always @(posedge clk) begin
 pc12<=dut.id_inst_addr_o;op12<=dut.id_inst_o;time12<=TIME12;
 ok12<=rst && !dut.u_id_ex.freeze && !dut.u_id_ex.hold_en;
end
task record12;
begin
 if(ok12!==1 || ^{pc12,op12}===1'bx || pc12!==dut.ie_inst_addr_o || op12!==dut.ie_inst_o)$fatal(1,"ID transfer mismatch %h %h %h %h",pc12,dut.ie_inst_addr_o,op12,dut.ie_inst_o);
 $fdisplay(file12,"%0d,%0d,%h,%h",time12,TIME12,pc12,op12);
end
endtask
