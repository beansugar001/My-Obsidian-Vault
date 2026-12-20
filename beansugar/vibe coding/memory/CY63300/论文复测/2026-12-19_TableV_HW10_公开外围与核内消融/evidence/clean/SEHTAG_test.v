`timescale 1ns/1ps
module cpu_test;
reg clk=0,rst=0;always #5 clk=~clk;
wire [1:0] gpio;integer j,mask=0;
soc_top x(.clk(clk),.rst(rst),.gpio(gpio),.uart_debug_pin(1'b0),.uart_rx_pin(1'b1),.spi_miso(1'b0),.jtag_TCK(1'b0),.jtag_TMS(1'b1),.jtag_TDI(1'b0));
initial begin
for(j=0;j<4096;j=j+1)x.u_rom._rom[j]=19;
$readmemh("SEHTAG.hex",x.u_rom._rom);
repeat(6)@(negedge clk);rst=1;
repeat(3000)@(negedge clk);$fatal(1,"timeout pc=%h mask=%h",x.m1_addr_i,mask);
end
always @(posedge clk) if(rst)begin
if(x.fault_o)$fatal(1,"fault %h",x.fault_code_o);
if(x.m0_req_i) $display("BUS %h we=%b w=%h r=%h",x.m0_addr_i,x.m0_we_i,x.m0_data_i,x.m0_data_o);
if(x.m0_req_i && x.m0_we_i && x.m0_addr_i==32'h20000000 && x.s1_we_o!==1)$fatal(1,"heap not routed to RAM");
if(x.m0_req_i && x.m0_we_i && x.m0_addr_i==32'h10000008 && x.s2_we_o!==1)$fatal(1,"timer not routed to S2");
if(x.m0_req_i && !x.m0_we_i && ^x.m0_data_o===1'bx)$fatal(1,"unknown read");
if(x.s6_we_o===1 && !(x.m0_req_i && x.m0_we_i && x.m0_addr_i[31:28]==7))$fatal(1,"unexpected PLM write");
mask=mask|{x.s6_we_o,x.s5_we_o,x.s4_we_o,x.s3_we_o,x.s2_we_o,x.s1_we_o};
if(x.u_tinyriscv.u_regs.regs[26]===2)$fatal(1,"mismatch mask=%h",mask);
if(x.u_tinyriscv.u_regs.regs[26]===1)begin
 if(mask!==63)$fatal(1,"not all peripherals");
 $display("PASS SIX DEVICES");$finish;
end
end
endmodule