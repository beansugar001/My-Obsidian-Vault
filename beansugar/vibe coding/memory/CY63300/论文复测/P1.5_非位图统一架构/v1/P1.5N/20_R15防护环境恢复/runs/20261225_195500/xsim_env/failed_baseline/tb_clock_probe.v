`timescale 1ns/1ps
module tb_clock_probe;
  reg clk=0;
  integer edges=0;
  always #5 clk=~clk;
  always @(posedge clk) begin
    edges=edges+1;
    if(edges==10) begin
      $display("CLOCK_PROBE_PASS edges=%0d time=%0t",edges,$time);
      $finish;
    end
  end
endmodule
