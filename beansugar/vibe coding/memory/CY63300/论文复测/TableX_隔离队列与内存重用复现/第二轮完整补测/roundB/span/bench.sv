`timescale 1ns / 1ps
`include "defines.v"

/* Phase 4B: Handler-Wrapped mcu_security_system Cycle Latency Benchmark
 * Same exact protocol as tb_table_x_latency_mod.v, measuring instruction-handler-level latency
 * (IDLE -> DECODE -> EXECUTE -> WAIT_RESULT -> COMPLETE).
 */
module tb_table_x_latency_sys;
    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg [31:0] instruction_i = 32'h0;
    reg instruction_valid_i = 1'b0;
    reg [31:0] rs1_data_i = 32'h0;
    reg [31:0] rs2_data_i = 32'h0;
    reg [`TAG_WIDTH-1:0] rs1_tag_i = 4'h0;
    reg [`TAG_WIDTH-1:0] rs2_tag_i = 4'h0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h20007FF0;

    wire [31:0] result_o;
    wire [`TAG_WIDTH-1:0] result_tag_o;
    wire result_valid_o, exception_o, stack_overflow_o, ptr_freed_o;
    wire [3:0] exception_code_o;
    wire [`GEN_WIDTH-1:0] ptr_gen_o;

integer fd,n=0,op,idx,oldref,sz,k,rv,lat,pulses,start,hs,he,ec,clockno=0,ex,valid,comm,we,code;
reg [31:0] wd,addr,ret;
reg [15:0] first[0:31],latest[0:31],snap;
reg req=0;
wire done,commit,wen;
wire [3:0] fault;
wire [31:0] rd;
    mcu_security_system dut (
        .clk(clk), .rst_n(rst_n),
        .instruction_i(instruction_i), .instruction_valid_i(instruction_valid_i),
        .rs1_data_i(rs1_data_i), .rs2_data_i(rs2_data_i),
        .rs1_tag_i(rs1_tag_i), .rs2_tag_i(rs2_tag_i),
        .stack_ptr_i(stack_ptr_i),
        .result_o(result_o), .result_tag_o(result_tag_o),
        .result_valid_o(result_valid_o), .exception_o(exception_o),
        .exception_code_o(exception_code_o), .stack_overflow_o(stack_overflow_o),
        .ptr_freed_o(ptr_freed_o), .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(addr), .ptr_query_en_i(req)
    );

    always #5 clk = ~clk;

    localparam [31:0] INST_HALLOC = {7'h0, 5'h2, 5'h1, 3'b001, 5'h3, 7'b0001011};
    localparam [31:0] INST_HFREE  = {7'h0, 5'h0, 5'h1, 3'b010, 5'h0, 7'b0001011};

guard g(clk,rst_n,req,op==4,ptr_freed_o,dut.life,dut.security_valid && dut.security_operation==1,oldref[0],dut.security_alloc_addr,dut.issued,ptr_gen_o,addr,wd,done,commit,wen,fault,rd);
wire [31:0] target=g.ram[{addr[12:8],addr[3:2]}];
wire [2:0] hstate=dut.mem_security.state,istate=dut.inst_handler.state;
wire [7:0] pos=dut.mem_security.search_index;
wire hen=dut.security_enable,hv=dut.security_valid,herr=dut.security_error;
wire [3:0] hc=dut.security_error_type;
wire [3:0] qc=dut.mem_security.quarantine_count;
wire [31:0] bitmap=dut.mem_security.memory_pool_bitmap;
always @(posedge clk) clockno<=clockno+1;
initial begin
 fd=$fopen("ops.txt","r"); if(!fd)$fatal;
 $dumpfile("trace.vcd");
 $dumpvars(1,tb_table_x_latency_sys);$dumpvars(1,g);
 while($fscanf(fd,"%d %d %d %d %h",op,idx,oldref,sz,wd)==5)begin
 n=n+1;
 if(n==500)$dumpoff;
 @(negedge clk);
 addr=32'h20000000+256*idx+(op>=3?4*wd[1:0]:0);
 snap=op==0?0:oldref?first[idx]:latest[idx];
 start=clockno+1; hs=0;he=0;ec=0;pulses=0;ex=0;valid=1;comm=0;we=0;ret=0;code=0;
 if(op==0)begin
 rst_n=0; repeat(4)@(posedge clk);@(negedge clk);rst_n=1;
 repeat(260)@(posedge clk);#1;
 for(k=0;k<32;k=k+1)begin first[k]=0;latest[k]=0;end
 for(k=0;k<256;k=k+1)if({dut.mem_security.hat_table[k],dut.mem_security.ptr_alloc_count[k],dut.mem_security.ptr_magic_table[k]}!==0)$fatal;
 end else if(op<=2)begin
 instruction_i=op==1?INST_HALLOC:INST_HFREE;
 rs1_data_i=op==1?sz:addr;rs2_data_i=op==1?(oldref?2:1):0;
 instruction_valid_i=1;
 begin:waiter
 for(lat=1;lat<=150;lat=lat+1)begin
 @(posedge clk);
 if(hen && hstate==0)begin pulses=pulses+1;if(!hs)hs=clockno+1;end
 #1;instruction_valid_i=0;
 if(n<150)$display("EDGE,%0d,%0d,%0d,%0d,%0d,%0d,%b,%b,%b,%b,%d,%h",n,clockno,lat,istate,hstate,pos,hen,hv,herr,result_valid_o,qc,bitmap);
 if((hv||herr)&&!he)begin he=clockno;ec=herr?hc:0;end
 if(result_valid_o===1)disable waiter;
 end end
 ex=exception_o;valid=result_valid_o;ret=result_o;code=exception_o?exception_code_o:0;
 if(op==1 && valid && !ex)begin
 addr=ret;
 latest[addr[12:8]]=dut.issued;
 if(!first[addr[12:8]])first[addr[12:8]]=latest[addr[12:8]];
 end
 end else begin
 req=1;@(posedge clk);#1;
 ex=fault!=0;ec=fault;valid=done;comm=commit;we=wen;ret=rd;code=fault;
 end
 $write("ROW,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",n,op,idx,addr,start,hs,he,clockno,pulses,valid,ex,ec,code,comm,we,ret,g.snapshot,ptr_gen_o,ptr_freed_o,g.mismatch,qc,dut.mem_security.quarantine_head,dut.mem_security.quarantine_tail,bitmap,dut.mem_security.last_freed_ptr,wd,sz);
 for(k=0;k<8;k=k+1)$write(",%0d",dut.mem_security.quarantine_queue[k]);
 for(k=0;k<4;k=k+1)$write(",%0d",dut.mem_security.last_freed_addrs[k]);
 for(k=0;k<12;k=k+1)$write(",%0d,%0d,%0d,%0d",dut.mem_security.hat_table[k],dut.mem_security.ptr_alloc_count[k],dut.mem_security.ptr_magic_table[k],g.ram[4*k]);
 $display("");
 $write("MEM,%0d",n);
 for(k=0;k<128;k=k+1)$write(",%0d",g.ram[k]);
 $display(""); req=0;@(posedge clk);#1;
 end
 $finish;
end
endmodule
