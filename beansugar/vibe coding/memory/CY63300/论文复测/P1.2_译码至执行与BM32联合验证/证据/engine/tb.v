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

reg [31:0] ticks[0:3],sec[0:1];
reg [11:0] prev;
integer aw=0,fw=0,refwait=0,shared=0,bus=0,prewait=0,before_empty=0,after_empty=0,ts=0,te=0;
integer f8hit=0,f8miss=0,f8in=0,f8skip=0,f8max=0,ba9=0,bf8=0,fs8=0,fb8=0,prehit8=0;
integer f10,csr10,bus10; initial begin f10=$fopen("event.csv","w");$fdisplay(f10,"kind,live,q,start,accept,decision,finish,freeze,csr,bus,reuse");end
integer pred7=0,width7=1;
initial begin
 if(`HAT_ALLOC_MODE==3)width7=256; if(`HAT_ALLOC_MODE==1)width7=`HAT_PARALLEL_WIDTH;
end
integer req5=0,acc5=0,slot5=0,pool5=0,done5=0,free5=0,first5=0,used5=0,near5=0,freefull5=0;
integer request5=0,accept5=0,eligible5=0,selected5=0,valid5=0,slotid5=0,blk5=0,gen5=0,oldq5=0,live5=0,kind5=0;
integer wait5=0,atpool5=0,all5=0,before5=0,ftotal5=0,fsum5=0,fvalid5=0,astart5=0,fstart5=0;
integer firstsum5=0,reusesum5=0,firstsvc5=0,reusesvc5=0,src32ok5=0,src32other5=0,ii5,candidate5,ev5,addr5,pc5,taken5=0,access5=0,accesswait5=0;
reg [255:0] evicted5=0;
reg [255:0] seen5=0;
reg [255:0] inqueue5=0;
integer q0_5=0,q1_5=0,find5=0,full5=0;


integer ba=0,bf=0,bn=0,fn=0,beg6=0,step6=0,pc6=0,nslot=0,nsum=0,evpending=-1,ordered=0,norm6=0,normsvc=0,normwait=0,oidmiss=0,pidpass=0,memops=0,memspan=0,memfirst=0,near253=0;
integer heap_ops=0;
reg [31:0] alloc_xor=0;
integer sample;
reg [31:0] head7;
initial begin
 if(!$value$plusargs("HEAD=%h",head7))head7=32'h20008004;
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
 if(c>limit || ^m1_addr===1'bx || m1_addr>=16384 || (m0_req && ^m0_addr===1'bx) || fault_o!==0)begin
 $display("BAD c=%d pc=%h code=%h",c,m1_addr,fault_code_o);$fatal(1,"bad");end
 if(dut.d3_addr==12'hb00 && prev!=12'hb00)begin
 if(j==0)before_empty=prewait;
 if(j==1)after_empty=prewait;
 ticks[j]=c;j=j+1;$display("MCYCLE %d %d",c,dut.d3_data);end
 if(dut.d3_addr==12'h7c3 && prev!=12'h7c3)begin
 if(k==0)ts=c;else te=c;
 sec[k]=dut.d3_data;k=k+1;$display("STALL %d %d",c,dut.d3_data);end
 `ifndef BASE_MODE
 if(dut.u_hat.u_hat_par.fcount8>8 || ^dut.u_hat.u_hat_par.fcount8===1'bx)$fatal(1,"FIFO count");
 if(dut.u_hat.u_hat_par.fcount8>f8max)f8max=dut.u_hat.u_hat_par.fcount8;
 if(dut.u_hat.u_hat_par.fcount8!=0 && dut.u_hat.u_hat_par.fvalid8!==1)$fatal(1,"stale FIFO");
 if(k==1 && dut.u_hat.u_hat_par.fpush8)f8in=f8in+1;
 if(k==1 && dut.u_hat.u_hat_par.fskip8)f8skip=f8skip+1;
 if(dut.start)begin if(k==1)record12;
  if(request5!=0)$fatal(1,"overlap request");
  csr10=dut.sec_stall_cnt;bus10=0;request5=c;kind5=dut.alloc_ex?1:2;accept5=0;eligible5=0;selected5=0;valid5=0;wait5=0;
  pc5=dut.ie_inst_addr_o;oldq5=dut.u_hat.u_hat_par.quarantine_count;live5=dut.u_hat.u_hat_par.live_count;
  q0_5=dut.u_hat.u_hat_par.quarantine_head;q1_5=dut.u_hat.u_hat_par.quarantine_tail;
  if(kind5==2)addr5=dut.ie_reg1_rdata_o;
 end
 if(dut.hat_enable && dut.u_hat.u_hat_par.state==0)begin
  if(request5==0 || accept5!=0)$fatal(1,"bad accept");
  accept5=c;
 end
 if(request5!=0)begin
  if(dut.freeze && dut.rib_hold_flag_i)bus10=bus10+1; if(dut.freeze)wait5=wait5+1;
  if(dut.u_hat.u_hat_par.state==3)begin
   if(!dut.u_hat.u_hat_par.pool_found_comb || accept5==0 || selected5!=0 || kind5!=1)$fatal(1,"bad selection");
   eligible5=c-1;selected5=c;slotid5=dut.u_hat.u_hat_par.free_index;blk5=dut.u_hat.u_hat_par.pool_idx_comb;
   gen5=dut.u_hat.u_hat_par.ptr_alloc_count[slotid5];
   if(dut.u_hat.u_hat_par.hat_table[slotid5][9:8]==`MEM_ALLOC)$fatal(1,"overwrite live");
   if(k==1 && dut.u_hat.u_hat_par.hat_table[slotid5][9:8]==`MEM_FREE)begin nslot=nslot+1;nsum=nsum+c-accept5;end
   if(k==1 && live5==253 && oldq5==0)near253=near253+1;
   if(evpending>=0)begin
    if(blk5!=evpending)$fatal(1,"not FIFO");
    if(k==1)ordered=ordered+1;
    evpending=-1;
   end
   if(dut.u_hat.u_hat_par.memory_pool_bitmap[blk5]!==0 || inqueue5[blk5]!==0 || seen5[blk5]!==evicted5[blk5])$fatal(1,"pool provenance");
   candidate5=-1;
   for(ii5=0;ii5<32;ii5=ii5+1)if(candidate5<0 && !dut.u_hat.u_hat_par.memory_pool_bitmap[ii5])candidate5=ii5;
   if(candidate5>=0 && candidate5!=blk5)$fatal(1,"32-block priority");
   if(k==1)begin
    if(candidate5>=0)src32ok5=src32ok5+1;else src32other5=src32other5+1;
    if(dut.u_hat.u_hat_par.fpop8)begin
     if(eligible5-accept5!=1 || !evicted5[blk5] || slotid5!=dut.u_hat.u_hat_par.fslot8 || blk5!=dut.u_hat.u_hat_par.fblock8)$fatal(1,"bad pop");
     f8hit=f8hit+1;pred7=pred7+1;
    end else begin
    f8miss=f8miss+1;
    if(eligible5-accept5!=1+slotid5/width7)$fatal(1,"search duration");
    pred7=pred7+1+slotid5/width7;end
    req5=req5+1;acc5=acc5+accept5-request5;slot5=slot5+eligible5-accept5;
    pool5=pool5+selected5-accept5;before5=before5+wait5-dut.freeze;
    atpool5=atpool5+wait5;
    if(live5==245 && oldq5==8)near5=near5+1;
    if(evicted5[blk5])begin used5=used5+1;reusesum5=reusesum5+selected5-accept5;end
    else begin first5=first5+1;firstsum5=firstsum5+selected5-accept5;end
   end
  end
  if(dut.u_hat.u_hat_par.state==4 && dut.u_hat.u_hat_par.hat_table[dut.u_hat.u_hat_par.search_index][57:26]==addr5 && kind5==2)begin
   find5=c;slotid5=dut.u_hat.u_hat_par.search_index;
   if(oldq5==8)ev5=(dut.u_hat.u_hat_par.quarantine_queue[q0_5]-32'h20000000)>>6;
  end
  if(dut.hat_valid && valid5==0)valid5=c;
  if(dut.finish_op)begin
   if(dut.sec_stall_cnt-csr10!==wait5)$fatal(1,"CSR mismatch");
   if(k==1)$fdisplay(f10,"%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",kind5,live5,oldq5,request5,accept5,kind5==1?selected5:find5,c,wait5,dut.sec_stall_cnt-csr10,bus10,kind5==1?evicted5[blk5]:0);
   if(!accept5 || !valid5 || dut.hfailed || wait5!=c-request5)$fatal(1,"lifecycle window");
   if(kind5==1)begin
    if(selected5==0 || dut.hresult!==(32'h20000000+(blk5<<6)) || dut.u_hat.u_hat_par.memory_pool_bitmap[blk5]!==1 || dut.u_hat.u_hat_par.ptr_alloc_count[slotid5]!==((gen5+1)&65535))$fatal(1,"reservation");
    if(k==1)begin
     if(evicted5[blk5])reusesvc5=reusesvc5+c-request5+1;else firstsvc5=firstsvc5+c-request5+1;
     done5=done5+c-request5+1;all5=all5+wait5;
    end
    if((k==1 && req5<=12) || (k==0 && c<500))$display("A5 tick=%0d pc=%h accept=%0d slot_tick=%0d pool_tick=%0d valid=%0d finish=%0d slot=%0d block=%0d gen_before=%0d live=%0d queued=%0d reused=%0d window=%0d",request5,pc5,accept5,eligible5,selected5,valid5,c,slotid5,blk5,gen5,live5,oldq5,evicted5[blk5],k);
    seen5[blk5]=1;evicted5[blk5]=0;
   end else begin
    blk5=(addr5-32'h20000000)>>6;
    if(find5<accept5 || dut.u_hat.u_hat_par.quarantine_queue[q1_5]!==addr5 || inqueue5[blk5]!==0)$fatal(1,"free order");
    if(oldq5==8)begin
     if(inqueue5[ev5]!==1 || dut.u_hat.u_hat_par.memory_pool_bitmap[ev5]!==0)$fatal(1,"eviction");
     if(evpending>=0)$fatal(1,"multiple eviction outside workload");
     evpending=ev5;inqueue5[ev5]=0;evicted5[ev5]=1;
    end
    if(dut.u_hat.u_hat_par.ptr_magic_table[slotid5]!==8'hde || dut.u_hat.u_hat_par.hat_table[slotid5][9:8]!==`MEM_QUARANTINE)$fatal(1,"release state");
    if(k==1 && oldq5<8)begin norm6=norm6+1;normsvc=normsvc+c-request5+1;normwait=normwait+find5-accept5;end
    inqueue5[blk5]=1;
    if(k==1)begin
     free5=free5+1;ftotal5=ftotal5+c-request5+1;fsum5=fsum5+find5-accept5;fvalid5=fvalid5+valid5-accept5;
     if(oldq5==8)freefull5=freefull5+1;
     if(free5<=12)$display("F5 tick=%0d pc=%h accept=%0d match_enqueue_edge=%0d valid=%0d finish=%0d addr=%h slot=%0d queued=%0d",request5,pc5,accept5,find5,valid5,c,addr5,slotid5,oldq5);
    end
   end
   request5=0;
  end
 end
 if(k==1 && (dut.checked_access || dut.ldmeta_ex))begin
  if(!taken5)begin record12;mc12=dut.sec_stall_cnt;taken5=c;end
  if(dut.mc_stall)accesswait5=accesswait5+1;
  if(!dut.freeze && !dut.reject)begin
   access5=access5+1;memspan=memspan+c-taken5+1;
   if(k==1)$fdisplay(f10,"3,0,0,%0d,%0d,%0d,%0d,%0d,%0d,0,0",taken5,taken5,c,c,c-taken5,dut.sec_stall_cnt-mc12);
   if(access5<=12)$display("M5 tick=%0d allow=%0d pc=%h wait_cycles=%0d",taken5,c,dut.ie_inst_addr_o,c-taken5);
   taken5=0;
  end
 end
 `endif


 prev=dut.d3_addr;
 `ifdef BASE_MODE
 if(k==1 && m0_req && m0_addr==head7)begin
  if(!m0_we)begin
   if(beg6!=0)$fatal(1,"BASE overlap");
   record12;beg6=c;pc6=dut.ie_inst_addr_o;
  end else begin
   if(!beg6 || !step6)$fatal(1,"BASE unpaired head write");
   if(k==1)$fdisplay(f10,"%0d,0,0,%0d,%0d,%0d,%0d,0,0,0,0",step6,beg6,beg6,c,c);
   if(step6==1)begin if(bn<9)ba9=ba9+c-beg6+1;ba=ba+c-beg6+1;bn=bn+1;end
   else begin if(fn<8)bf8=bf8+c-beg6+1;bf=bf+c-beg6+1;fn=fn+1;end
   if(bn<4)$display("B6 op=%0d start=%0d end=%0d pc=%h lastpc=%h",step6,beg6,c,pc6,dut.ie_inst_addr_o);
   beg6=0;step6=0;
  end
 end
 if(k==1 && !beg6 && m0_req && m0_addr>=32'h20000000 && m0_addr<32'h20004000)begin
 record12;$fdisplay(f10,"3,0,0,%0d,%0d,%0d,%0d,0,-1,0,0",c,c,c,c);end
 if(k==1 && beg6 && m0_req && m0_addr>=32'h20000000 && m0_addr<32'h20004000)step6=m0_we?2:1;
 `else
 if(k==1 && dut.mc_access_en && !dut.freeze)begin
  memops=memops+1;
  if(!dut.src_has_oid)oidmiss=oidmiss+1;
  if(dut.mc_hit)begin
   if(!dut.src_has_oid || dut.mc_gen!==dut.snap || dut.u_mc_t4.line_oid[dut.u_mc_t4.hitidx]!==dut.src_oid)$fatal(1,"PID mismatch");
   pidpass=pidpass+1;
  end
 end
 `endif
 if(k==1 && rib_hold)bus=bus+1;
 if(k==1 && m0_req && m0_addr>=32'h20000000 && m0_addr<32'h20004000)heap_ops=heap_ops+1;
`ifndef BASE_MODE
 if(k==0 && dut.freeze)prewait=prewait+1;
 if(dut.finish_op && dut.hfailed)$fatal(1,"allocation/free");
 if(dut.d3_restore && !dut.freeze)restore=restore+1;
 if(k==1)begin
 if(^{dut.freeze,dut.mc_stall,dut.lifecycle,dut.finish_op}===1'bx)$fatal(1,"unknown stall state");
 if(dut.alloc_ex && !dut.finish_op)aw=aw+1;
 if(dut.free_ex && !dut.finish_op)fw=fw+1;
 if(dut.mc_stall)refwait=refwait+1;
 if(dut.mc_stall && dut.lifecycle && !dut.finish_op)shared=shared+1;
 if(dut.freeze)freeze_n=freeze_n+1;
 if(dut.finish_op && dut.alloc_ex)begin ac=ac+1;alloc_xor=alloc_xor^dut.hresult;end
 if(dut.finish_op && dut.free_ex)fc=fc+1;
 if(dut.checked_access && !dut.freeze && !dut.reject)ls=ls+1;
 if(dut.ldmeta_ex && !dut.freeze)ld=ld+1;
 end
`endif
 if(s2_we && s2_addr==32'h0000e02c && s2_wdata==32'h1234)begin
 if(j!=4 || k!=2)$fatal(1,"bad snapshots");
 if(request5!=0 || taken5!=0)$fatal(1,"incomplete event");
 $display("FIFO8 hit8=%0d miss8=%0d push8=%0d skip8=%0d max8=%0d ba9=%0d bf8=%0d",f8hit,f8miss,f8in,f8skip,f8max,ba9,bf8);
 $display("D6 pred7=%0d ba=%0d bf=%0d bn=%0d fn=%0d nslot=%0d nsum=%0d ordered=%0d norm6=%0d normsvc=%0d normwait=%0d oidmiss=%0d pidpass=%0d memops=%0d memspan=%0d near253=%0d",pred7,ba,bf,bn,fn,nslot,nsum,ordered,norm6,normsvc,normwait,oidmiss,pidpass,memops,memspan,near253);
 $display("WIN req5=%0d acc5=%0d slot5=%0d pool5=%0d done5=%0d free5=%0d first5=%0d used5=%0d near5=%0d freefull5=%0d before5=%0d atpool5=%0d all5=%0d ftotal5=%0d fsum5=%0d fvalid5=%0d firstsum5=%0d reusesum5=%0d firstsvc5=%0d reusesvc5=%0d src32ok5=%0d src32other5=%0d access5=%0d accesswait5=%0d",req5,acc5,slot5,pool5,done5,free5,first5,used5,near5,freefull5,before5,atpool5,all5,ftotal5,fsum5,fvalid5,firstsum5,reusesum5,firstsvc5,reusesvc5,src32ok5,src32other5,access5,accesswait5);
 $display("ATTR from_tick=%0d to_tick=%0d pre=%0d init_warm=%0d empty_wait=%0d alloc_wait=%0d free_wait=%0d refill_wait=%0d overlap=%0d bus_hold=%0d",ts,te,prewait,before_empty,after_empty-before_empty,aw,fw,refwait,shared,bus);
 $display("CHECK heap=%0d xorptr=%0d",heap_ops,alloc_xor);
 $display("D3 n=%0d empty=%0d net=%0d sec0=%0d stalls=%0d hits=%0d misses=%0d sink=%0d ok=%0d faults=%0d fills=%0d",u_ram._ram[14336],u_ram._ram[14337],u_ram._ram[14338],u_ram._ram[14339],u_ram._ram[14340],u_ram._ram[14341],u_ram._ram[14342],u_ram._ram[14343],u_ram._ram[14344],u_ram._ram[14345],u_ram._ram[14346]);
 $display("TB empty_tb=%0d gross=%0d sec_begin=%0d delta=%0d frozen=%0d alloc=%0d free=%0d checked=%0d meta=%0d restored=%0d total=%0d",ticks[1]-ticks[0],ticks[3]-ticks[2],sec[0],sec[1]-sec[0],freeze_n,ac,fc,ls,ld,restore,c);
 $finish;end
end
endmodule

