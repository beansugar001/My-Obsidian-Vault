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
reg [31:0] ticks[0:3],sec[0:1];
reg [11:0] prev;

reg [31:0] e0,e1,mstart,mend;
integer ef=0,el=0,mf=0,ml=0,ec=0,mc=0,loads=0,stores=0,alu=0;
initial begin
 if(!$value$plusargs("E0=%h",e0) || !$value$plusargs("E1=%h",e1) ||
 !$value$plusargs("M0=%h",mstart) || !$value$plusargs("M1=%h",mend))$fatal(1,"PC");
end
integer heap_ops=0;
reg [31:0] alloc_xor=0;
integer sample;
initial begin
 if(!$value$plusargs("ROM=%s",romfile)) $fatal(1,"ROM");
 if(!$value$plusargs("LIMIT=%d",limit)) limit=300000000;
 for(i=0;i<4096;i=i+1)rom[i]=19;
 $readmemh(romfile,rom);
 if($test$plusargs("TRACE"))begin
   $dumpfile("micro.vcd");
   $dumpvars(0,clk,rst,m1_addr,m0_addr,m0_req,s2_we,dut.d3_addr,dut.d3_data);
 end
 repeat(4) @(negedge clk);rst=1;
end
always @(posedge clk) if(rst) begin
 c=c+1;
 if(mc>0 && mc<4)$display("TRACE c=%0d pc=%h inst=%h bus=%b we=%b hold=%b freeze=%b",c,dut.ie_inst_addr_o,dut.ie_inst_o,m0_req,m0_we,rib_hold,dut.freeze);
 if(dut.ie_inst_o!=32'h00000001)begin
 if(dut.ie_inst_addr_o==e0)begin if(!ec) ef=c;ec=ec+1;end
 if(dut.ie_inst_addr_o==e1)el=c;
 if(dut.ie_inst_addr_o==mstart)begin if(!mc) mf=c;mc=mc+1;end
 if(dut.ie_inst_addr_o==mend)ml=c;
 if(dut.ie_inst_addr_o>=mstart && dut.ie_inst_addr_o<=mend)begin
 if(dut.ie_inst_o[6:0]==7'h03)loads=loads+1;
 if(dut.ie_inst_o[6:0]==7'h23)stores=stores+1;
 if(dut.ie_inst_o[6:0]==7'h33)alu=alu+1;
 end
 end
 if(c>limit || ^m1_addr===1'bx || m1_addr>=16384 || (m0_req && ^m0_addr===1'bx) || fault_o!==0)begin
 $display("BAD c=%d pc=%h code=%h",c,m1_addr,fault_code_o);$fatal(1,"bad");end
 if(dut.d3_addr==12'hb00 && prev!=12'hb00)begin
 ticks[j]=c;j=j+1;$display("MCYCLE %d %d",c,dut.d3_data);end
 if(dut.d3_addr==12'h7c3 && prev!=12'h7c3)begin
 sec[k]=dut.d3_data;k=k+1;$display("STALL %d %d",c,dut.d3_data);end
 prev=dut.d3_addr;
 if(k==1 && m0_req && m0_addr>=32'h20000000 && m0_addr<32'h20004000)heap_ops=heap_ops+1;
`ifndef BASE_MODE
 if(dut.finish_op && dut.hfailed)$fatal(1,"allocation/free");
 if(dut.d3_restore && !dut.freeze)restore=restore+1;
 if(k==1)begin
 if(dut.freeze)freeze_n=freeze_n+1;
 if(dut.finish_op && dut.alloc_ex)begin ac=ac+1;alloc_xor=alloc_xor^dut.hresult;end
 if(dut.finish_op && dut.free_ex)fc=fc+1;
 if(dut.checked_access && !dut.freeze && !dut.reject)ls=ls+1;
 if(dut.ldmeta_ex && !dut.freeze)ld=ld+1;
 end
`endif
 if(s2_we && s2_addr==32'h0000e02c && s2_wdata==32'h1234)begin
 if(j!=4 || k!=2)$fatal(1,"bad snapshots");
 $display("PC ef=%0d el=%0d mf=%0d ml=%0d ec=%0d mc=%0d loads=%0d stores=%0d alu=%0d",ef,el,mf,ml,ec,mc,loads,stores,alu);
 $display("CHECK heap=%0d xorptr=%0d",heap_ops,alloc_xor);
 $display("D3 n=%0d empty=%0d net=%0d sec0=%0d stalls=%0d hits=%0d misses=%0d sink=%0d ok=%0d faults=%0d fills=%0d",u_ram._ram[14336],u_ram._ram[14337],u_ram._ram[14338],u_ram._ram[14339],u_ram._ram[14340],u_ram._ram[14341],u_ram._ram[14342],u_ram._ram[14343],u_ram._ram[14344],u_ram._ram[14345],u_ram._ram[14346]);
 $display("TB empty_tb=%0d gross=%0d sec_begin=%0d delta=%0d frozen=%0d alloc=%0d free=%0d checked=%0d meta=%0d restored=%0d total=%0d",ticks[1]-ticks[0],ticks[3]-ticks[2],sec[0],sec[1]-sec[0],freeze_n,ac,fc,ls,ld,restore,c);
 $finish;end
end
endmodule

