`timescale 1ns/1ps
`include "defines.v"
module tb_hat_unit;
  reg clk=0, rst_n=0, enable=0;
  reg [2:0] operation=0;
  reg [31:0] addr=0;
  reg [15:0] size=0;
  reg [3:0] tag=0;
  wire [31:0] alloc_addr;
  wire valid,error,stack_overflow,life,freed,qfound;
  wire [3:0] error_type,qtag;
  wire [15:0] issued,qsize,ptr_gen;
  wire [31:0] qbase;
  wire [9:0] last_slot;
  reg [31:0] query_addr=0;
  reg query_en=0,query_oid_en=0;
  reg [9:0] query_oid=0;
  wire q_ok;
  always #5 clk=~clk;
  mcu_memory_security dut(
    .ahead(query_addr),.q_ok(q_ok),.clk(clk),.rst_n(rst_n),.enable_i(enable),
    .operation_i(operation),.addr_i(addr),.size_i(size),.tag_i(tag),.stack_ptr_i(32'b0),
    .oid_valid_i(1'b0),.oid_i(10'b0),.alloc_addr_o(alloc_addr),.valid_o(valid),
    .error_o(error),.error_type_o(error_type),.stack_overflow_o(stack_overflow),.life(life),
    .issued(issued),.ptr_freed_o(freed),.hat_q_found_o(qfound),.hat_q_base_o(qbase),
    .hat_q_size_o(qsize),.ptr_gen_o(ptr_gen),.ptr_query_addr_i(query_addr),
    .ptr_query_en_i(query_en),.ptr_query_oid_en_i(query_oid_en),.ptr_query_oid_i(query_oid),
    .qtag(qtag),.last_slot_o(last_slot));
  integer i,cycles;
  initial begin
    repeat(4) @(negedge clk);
    rst_n=1;
    repeat(12) @(negedge clk);
    operation=`OP_HALLOC; size=64; enable=1;
    @(negedge clk); enable=0;
    for(cycles=0;cycles<80;cycles=cycles+1) begin
      @(negedge clk);
      if(valid) begin
        if(error || alloc_addr!==32'h20000000) $fatal(1,"allocation mismatch valid=%b error=%b addr=%h",valid,error,alloc_addr);
        $display("HAT_ALLOC_PASS cycle=%0d addr=%h slot=%0d gen=%0d",cycles,alloc_addr,last_slot,issued);
        operation=`OP_HFREE; addr=alloc_addr; enable=1;
        @(negedge clk); enable=0;
        for(i=0;i<80;i=i+1) begin
          @(negedge clk);
          if(valid) begin
            if(error) $fatal(1,"free error code=%h",error_type);
            $display("HAT_ALLOC_FREE_PASS alloc_addr=%h",alloc_addr);
            $finish;
          end
          if(error) $fatal(1,"free error code=%h",error_type);
        end
        $fatal(1,"free timeout");
      end
      if(error) $fatal(1,"allocation error code=%h",error_type);
    end
    $fatal(1,"allocation timeout; no valid response");
  end
endmodule
