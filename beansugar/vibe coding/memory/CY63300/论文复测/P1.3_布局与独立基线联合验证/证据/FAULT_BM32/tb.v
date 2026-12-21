`timescale 1ns/1ps
`include "defines.v"
module d3;reg clk=0,rst=0;
    always #5 clk = ~clk;

    /* CPU <-> RIB wires */
    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire        m0_req, m0_we, m0_tag_we;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] m1_addr, m1_rdata;
    wire        rib_hold;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    /* RIB slaves */
    wire [31:0] s0_addr, s0_wdata, s0_rdata;
    wire        s0_we;
    wire [31:0] s1_addr, s1_wdata;
    wire        s1_we, s1_tag_we;
    wire [3:0]  s1_tag_o;
    wire [31:0] s2_addr, s2_wdata, s2_rdata;
    wire        s2_we;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s3_we, s4_we, s5_we, s6_we, s6_clr;

    /* 16 KB Instruction ROM (4,096 words) */
    reg [31:0] rom [0:4095];
    assign s0_rdata = rom[s0_addr[13:2]];

    /* 64 KB Data RAM at 0x20000000..0x2000FFFF */
    wire [3:0] ram_tag_o;
    ram u_ram (
        .clk(clk), .rst(rst),
        .we_i(s2_we), .addr_i(s2_addr - 32'h20000000), .data_i(s2_wdata), .data_o(s2_rdata),
        .tag_we_i(1'b0), .tag_i(4'h0), .tag_o(ram_tag_o)
    );

    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(32'h0), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(4'h0), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(32'h0), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(32'h0), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(32'h0), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold),
        .s6_addr_o(s6_addr), .s6_data_o(s6_wdata), .s6_data_i(32'h0), .s6_we_o(s6_we),
        .s6_clear_o(s6_clr), .s6_ptr_id_o(s6_pid)
    );

    tinyriscv dut (
        .clk(clk), .rst(rst),
        .fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

reg [1023:0] romfile;
integer i,c=0,j=0,k=0,limit,ac=0,fc=0,ls=0,ld=0,restore=0,freeze_n=0;
integer clock12=0,mc12;always @(posedge clk)if(rst) clock12<=clock12+1;
integer file12;reg [31:0] pc12,op12;reg [63:0] time12;reg ok12;
initial begin file12=$fopen("decode.csv","w");$fdisplay(file12,"id,ex,pc,op");end
always @(posedge clk) begin
 pc12<=dut.id_inst_addr_o;op12<=dut.id_inst_o;time12<=(clock12+1);
 ok12<=rst && !dut.u_id_ex.freeze && !dut.u_id_ex.hold_en;
end
task record12;
begin
 if(ok12!==1 || ^{pc12,op12}===1'bx || pc12!==dut.ie_inst_addr_o || op12!==dut.ie_inst_o)$fatal(1,"ID transfer mismatch %h %h %h %h",pc12,dut.ie_inst_addr_o,op12,dut.ie_inst_o);
 $fdisplay(file12,"%0d,%0d,%h,%h",time12,(clock12+1),pc12,op12);
end
endtask

integer start13,det13,flag13,entry13,jump13,cs13,returned13=0;
integer mode,n=0,ts=-1,td=-1,handlers=0,flags=0,cs=0,waits=0,resp=0,whole=0,held=0;
reg [31:0] pc;
initial begin
 if(!$value$plusargs("MODE=%d",mode))$fatal(1,"mode");
 if(!$value$plusargs("ROM=%s",romfile))$fatal(1,"rom");
 for(i=0;i<4096;i=i+1)rom[i]=19;
 $readmemh(romfile,rom);
 repeat(4) @(negedge clk);rst=1;
end
always @(posedge clk) if(rst)begin
 c=c+1; pc=dut.ie_inst_addr_o;
 if(c>2500000)$fatal(1,"timeout");
 if(pc===32'h80)begin
  if(ts<0)begin
   start13=c;cs13=dut.sec_stall_cnt;ts=c;if(n>=1000)record12;
   if(n==1000)cs=dut.sec_stall_cnt;
  end
  if(m0_req!==0 || s2_we!==0 || (dut.final_reg_we!==0 && dut.final_reg_waddr!==30))$fatal(1,"commit %h %b %b %d",pc,m0_req,s2_we,dut.final_reg_waddr);
 end
 if(ts>=0 && n>=1000 && dut.freeze)held=held+1;
 if(ts>=0 && mode!=10 && dut.u_hat.u_hat_par.quarantine_count!==1)$fatal(1,"queue");
 if(dut.fault_now)begin
  if(ts<0 || td>=0 || pc!==128 || dut.trap_take!==1 || dut.final_reg_waddr!==30 || dut.final_reg_wdata!==128)$fatal(1,"trap %h %h",pc,dut.csr_mtvec_val);
  td=c;det13=c;
 end
 if(fault_o)begin
  if(fault_code_o!==mode[3:0] || fault_pc_o!==128 || c!=td+1)$fatal(1,"code %h pc %h",fault_code_o,fault_pc_o);
  flag13=c;flags=flags+1;
 end
 if(pc===256)begin entry13=c;
  if(ts<0 || td<ts || flags!=n+1)$fatal(1,"handler");
  if(n>=1000)$display("EVENT n=%d request=%d detect=%d handler=%d",n,ts,td,c);
  if(n>=1000)begin waits=waits+td-ts;resp=resp+c-td;whole=whole+c-ts;end
  n=n+1;ts=-1;td=-1;
 end
 if(pc===260)jump13=c;
 if(pc===132)begin
 if(n!==returned13+1 || jump13<entry13 || entry13<=flag13 || jump13>=c || ^dut.sec_stall_cnt===1'bx)$fatal(1,"return");
 returned13=returned13+1;
 if(n>1000)$display("RETURN %0d %0d %0d %0d %0d %0d %0d %0d",n,start13,det13,flag13,entry13,jump13,c,dut.sec_stall_cnt-cs13);
 end
 if(pc===288)begin
 if(returned13!=n)$fatal(1,"resume count");
  if(n!=2024 || flags!=n || ^dut.sec_stall_cnt===1'bx)$fatal(1,"count %d %d %d %d",n,flags,held,dut.sec_stall_cnt-cs);
  $display("VERIFIED code=%d flags=%d N=1024 wait=%d response=%d whole=%d csr=%d held=%d",mode,flags,waits,resp,whole,dut.sec_stall_cnt-cs,held);
  $finish;
 end
end
endmodule
