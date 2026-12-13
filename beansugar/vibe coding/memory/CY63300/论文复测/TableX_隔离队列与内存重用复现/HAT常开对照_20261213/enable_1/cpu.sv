 `timescale 1ns/1ps
module cpu;
 reg clk=0,rst=0;
 wire [31:0] pc;
 reg [31:0] instr;
 always #5 clk=~clk;
 always @* case(pc-32'd1080)
  0:instr=32'h01000093;
  4:instr=32'h00100113;
  8:instr={7'h0,5'h2,5'h1,3'b001,5'h3,7'b0001011};
  12:instr={7'h0,5'h0,5'h3,3'b010,5'h0,7'b0001011};
  default:instr=32'h13;
 endcase
 tinyriscv dut(.clk(clk),.rst(rst),.rib_pc_addr_o(pc),.rib_pc_data_i(instr),.rib_ex_data_i(32'b0),.rib_ex_tag_i(4'b0),.jtag_reg_addr_i(5'b0),.jtag_reg_data_i(32'b0),.jtag_reg_we_i(1'b0),.rib_hold_flag_i(1'b0),.jtag_halt_flag_i(1'b0),.jtag_reset_flag_i(1'b0),.int_i(8'b0));
 initial begin
 $dumpfile("trace.vcd");$dumpvars(1,dut);
 repeat(4)@(negedge clk);rst=1;
 repeat(320)begin @(posedge clk);#1;
 $display("HAT,%0d,%h,%b,%b,%h,%h,%h,%b,%b,%h,%h,%h,%h",$time,dut.ie_inst_o,dut.hat_enable,dut.hat_operation,dut.hat_addr,dut.hat_size,dut.hat_tag,dut.hat_valid,dut.hat_error,dut.hat_error_type,dut.u_hat.memory_pool_bitmap,dut.u_hat.quarantine_count,dut.u_hat.state);
 $display("CPU,%t,%h,%h,%h,%b,%b,%b,%b,%b,%b,%b",$time,pc,instr,dut.ie_inst_o,dut.hat_enable,dut.hat_valid,dut.hat_error,dut.hat_query_en,dut.rib_ex_req_o,dut.rib_ex_we_o,dut.ex_reg_we_o);
 end
 $finish;
 end
endmodule
