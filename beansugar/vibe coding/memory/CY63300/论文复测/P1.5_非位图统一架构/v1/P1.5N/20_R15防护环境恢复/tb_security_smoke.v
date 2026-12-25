`timescale 1ns/1ps
`include "defines.v"
module d3;
    reg clk=0, rst=0;
    always #5 clk=~clk;
    wire [31:0] m0_addr,m0_wdata,m0_rdata,m1_addr,m1_rdata;
    wire m0_req,m0_we,m0_tag_we,rib_hold,fault_o;
    wire [3:0] m0_tag_o,m0_tag_i,fault_code_o;
    wire [31:0] fault_pc_o;
    wire [31:0] s0_addr,s0_wdata,s0_rdata,s1_addr,s1_wdata,s2_addr,s2_wdata,s2_rdata;
    wire s0_we,s1_we,s1_tag_we,s2_we;
    wire [3:0] s1_tag_o;
    wire [31:0] s3_addr,s3_wdata,s4_addr,s4_wdata,s5_addr,s5_wdata,s6_addr,s6_wdata,s6_pid;
    wire s3_we,s4_we,s5_we,s6_we,s6_clr;
    reg [31:0] rom[0:16383];
    assign s0_rdata=rom[s0_addr[15:2]];
    wire [3:0] ram_tag_o;
    ram u_ram(.clk(clk),.rst(rst),.we_i(s2_we),.addr_i(s2_addr-32'h20000000),
      .data_i(s2_wdata),.data_o(s2_rdata),.tag_we_i(1'b0),.tag_i(4'b0),.tag_o(ram_tag_o));
    rib u_rib(
      .clk(clk),.rst(rst),.m0_addr_i(m0_addr),.m0_data_i(m0_wdata),.m0_data_o(m0_rdata),
      .m0_req_i(m0_req),.m0_we_i(m0_we),.m0_tag_i(m0_tag_o),.m0_tag_o(m0_tag_i),.m0_tag_we_i(m0_tag_we),
      .m1_addr_i(m1_addr),.m1_data_i(32'b0),.m1_data_o(m1_rdata),.m1_req_i(1'b1),.m1_we_i(1'b0),
      .m2_addr_i(32'b0),.m2_data_i(32'b0),.m2_data_o(),.m2_req_i(1'b0),.m2_we_i(1'b0),
      .m3_addr_i(32'b0),.m3_data_i(32'b0),.m3_data_o(),.m3_req_i(1'b0),.m3_we_i(1'b0),
      .s0_addr_o(s0_addr),.s0_data_o(s0_wdata),.s0_data_i(s0_rdata),.s0_we_o(s0_we),
      .s1_addr_o(s1_addr),.s1_data_o(s1_wdata),.s1_data_i(32'b0),.s1_we_o(s1_we),
      .s1_tag_o(s1_tag_o),.s1_tag_i(4'b0),.s1_tag_we_o(s1_tag_we),
      .s2_addr_o(s2_addr),.s2_data_o(s2_wdata),.s2_data_i(s2_rdata),.s2_we_o(s2_we),
      .s3_addr_o(s3_addr),.s3_data_o(s3_wdata),.s3_data_i(32'b0),.s3_we_o(s3_we),
      .s4_addr_o(s4_addr),.s4_data_o(s4_wdata),.s4_data_i(32'b0),.s4_we_o(s4_we),
      .s5_addr_o(s5_addr),.s5_data_o(s5_wdata),.s5_data_i(32'b0),.s5_we_o(s5_we),
      .hold_flag_o(rib_hold),.s6_addr_o(s6_addr),.s6_data_o(s6_wdata),.s6_data_i(32'b0),
      .s6_we_o(s6_we),.s6_clear_o(s6_clr),.s6_ptr_id_o(s6_pid));
    tinyriscv dut(.clk(clk),.rst(rst),.fault_o(fault_o),.fault_code_o(fault_code_o),.fault_pc_o(fault_pc_o),
      .rib_pc_addr_o(m1_addr),.rib_pc_data_i(m1_rdata),.rib_ex_addr_o(m0_addr),.rib_ex_data_o(m0_wdata),
      .rib_ex_data_i(m0_rdata),.rib_ex_req_o(m0_req),.rib_ex_we_o(m0_we),.rib_ex_tag_i(m0_tag_i),
      .rib_ex_tag_we_o(m0_tag_we),.rib_ex_tag_o(m0_tag_o),.jtag_reg_addr_i(5'b0),.jtag_reg_data_i(32'b0),
      .jtag_reg_we_i(1'b0),.rib_hold_flag_i(rib_hold),.jtag_halt_flag_i(1'b0),.jtag_reset_flag_i(1'b0),.int_i(8'b0));
    integer i, cycles, denied, valid_store, fd;
    reg [31:0] expected_pc;
    reg [4095:0] romfile;
    initial begin
      if(!$value$plusargs("ROM=%s",romfile)) $fatal(1,"ROM argument missing");
      for(i=0;i<16384;i=i+1) begin rom[i]=32'h00000013; u_ram._ram[i]=0; end
      $readmemh(romfile,rom);
      denied=0; valid_store=0; expected_pc=0;
      repeat(4) @(negedge clk);
      rst=1;
      for(cycles=1;cycles<400;cycles=cycles+1) begin
        @(negedge clk);
        if(cycles%100==0) $display("R15_PROGRESS cycle=%0d pc=%h",cycles,dut.pc_pc_o);
        if(fault_o) begin
          if(fault_code_o!==`ERR_INVALID_PTR) $fatal(1,"wrong fault code %h pc=%h",fault_code_o,fault_pc_o);
          denied=denied+1;
          expected_pc=fault_pc_o;
          if(m0_req!==1'b0 || m0_we!==1'b0) $fatal(1,"rejected access reached bus pc=%h",fault_pc_o);
        end
        if(m0_req && m0_we && m0_addr==32'h2000003c) begin
          valid_store=valid_store+1;
          if(m0_wdata!==32'h12345678) $fatal(1,"valid store data mismatch");
        end
        if(dut.pc_pc_o>=32'h40 && dut.pc_pc_o<32'h100 && dut.pc_pc_o[1:0]!=0)
          $fatal(1,"unaligned PC %h",dut.pc_pc_o);
        if(dut.pc_pc_o==32'h30) begin
          if(denied!=1 || valid_store!=1 || u_ram._ram[15]!==32'h12345678)
            $fatal(1,"coverage mismatch denied=%0d store=%0d ram=%h pc=%h",
              denied,valid_store,u_ram._ram[15],expected_pc);
          $display("R15_SMOKE_PASS cycles=%0d alloc_stack=64 valid_rw=1 oob_rejected=%0d rejected_write_visible=0 fault_pc=%h",
            cycles,denied,expected_pc);
          fd=$fopen("r15_smoke.log","w");
          $fdisplay(fd,"PASS cycles=%0d valid_store=%0d rejected=%0d rejected_fault_pc=%08x memory_word_15=%08x",
            cycles,valid_store,denied,expected_pc,u_ram._ram[15]);
          $fclose(fd); $finish;
        end
        if(fault_o!==1'b0 && fault_o!==1'b1) $fatal(1,"unknown fault signal");
      end
      $fatal(1,"timeout pc=%h denied=%0d stores=%0d",dut.pc_pc_o,denied,valid_store);
    end
endmodule
