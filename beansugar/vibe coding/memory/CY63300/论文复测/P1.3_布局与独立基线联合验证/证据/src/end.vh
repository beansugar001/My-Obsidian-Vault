localparam CAP=`HAT_ENTRIES;
integer k,first_free,n_live_actual;
reg [31:0] addr_tmp;
reg [3:0] chk_tmp;
reg [57:0] saved_hat_snapshot[0:CAP-1];
`include "mask.vh"
`define H dut.u_hat.u_hat_par
wire [63:0] ticks=dut.u_csr_reg.cycle;
wire [31:0] mark=dut.u_regs.regs[31];
wire [31:0] pc=dut.ie_inst_addr_o;
wire [31:0] addr=dut.check_addr;
integer h,lastmark,lastop,lasttick,lastbeg;
integer f,g,r,i,j,z,n,kind,ops,allocs,faults,loads,begc,reqc,hatc,donec,ex,idx,guard,sel,used,bad;
reg [31:0] prev,oldpc,oldmem,oldaddr,oldgen,oldlive,oldreason;
reg [511:0] masks[0:16383];
reg [31:0] expected[0:200000];
reg [31:0] fw[0:4095];
integer nops,seed,aux,loops,ptr,rr,tagval,valids,lag;
task fail;
 input [255:0] msg;
 begin $display("FAIL %s r=%d ticks=%d pc=%h mark=%d ops=%d alloc=%d loads=%d faults=%d addr=%h",msg,r,ticks,pc,mark,ops,allocs,loads,faults,addr);$finish;end
endtask
integer file12;reg [31:0] pc12,op12;reg [63:0] time12;reg ok12;
initial begin file12=$fopen("decode.csv","w");$fdisplay(file12,"id,ex,pc,op");end
always @(posedge clk) begin
 pc12<=dut.id_inst_addr_o;op12<=dut.id_inst_o;time12<=ticks;
 ok12<=rst && !dut.u_id_ex.freeze && !dut.u_id_ex.hold_en;
end
task record12;
begin
 if(ok12!==1 || ^{pc12,op12}===1'bx || pc12!==dut.ie_inst_addr_o || op12!==dut.ie_inst_o)$fatal(1,"ID transfer mismatch %h %h %h %h",pc12,dut.ie_inst_addr_o,op12,dut.ie_inst_o);
 $fdisplay(file12,"%0d,%0d,%h,%h",time12,ticks,pc12,op12);
end
endtask

integer mf,cut,fr,pre,tot0,ov,bridge,qa,qs;
initial begin mf=$fopen("events.csv","w");
$fwrite(mf,"round,alloc,live,q,start,accept,select_edge,hat,finish,EX,freeze,csr_delta,pre_freeze,bus_overlap,addr,gen\n");end
initial begin
 h=$fopen("boundary.csv","w");$fwrite(h,"round,id,start,next_edge,marker_visible\n");
 f=$fopen("ops.csv","w");g=$fopen("checks.csv","w");
 // header branch below
 z=$fopen("config.txt","r");i=$fscanf(z,"%d",kind);$fclose(z);
 if(kind==3)$fwrite(f,"round,id,hit,start,hits,misses,finish,end_ex,delta,live,victim,tag,addr,gen\n");else $fwrite(f,"round,id,marker,start,request,hat,finish,end_ex,delta,live,head,queue,addr,gen\n");
 
 $fwrite(g,"round,id,pc,addr,snap,current,reason,write,before,after\n");
 for(i=0;i<4096;i=i+1)rom[i]=32'h13;
 $readmemh("fw.hex",rom);
 z=$fopen("config.txt","r");i=$fscanf(z,"%d %d %d %d",kind,n,nops,aux);$fclose(z);
 if(kind==2)$readmemh("masks.hex",masks,0,nops-1);
 if(kind==3)$readmemh("trace.hex",expected,0,nops-1);
 for(r=0;r<n;r=r+1)begin
 rst=0;repeat(5)@(negedge clk);rst=1;
 lastmark=0;lastop=-1;ops=0;allocs=0;faults=0;loads=0;begc=-1;prev=0;guard=0;lag=0;idx=0;
 while(mark!==99 || ticks<400)begin
 @(posedge clk);
 guard=guard+1;if(guard>5000000)fail("timeout");
 if(guard>5 && (^{dut.freeze,fault_o,m0_req,m0_we,s2_we,ticks})===1'bx)fail("XZ");
 if(kind==2 && mark==1 && prev!==1)begin
 if(ops>=nops)begin $display("PASS layouts=%d",ops);$fclose(f);$fclose(g);$finish;end
 apply_layout(masks[ops]);idx=ops+1;
 end
 prev=mark;
 if(kind==0 && lastop>=0 && dut.u_regs.regs[28]!==lastmark)begin
 if(dut.u_regs.regs[28]!==lastmark+1)fail("marker");
 $fwrite(h,"%0d,%0d,%0d,%0d,%0d\n",r,lastop,lastbeg,lasttick,ticks);lastmark=lastmark+1;lastop=-1;end
 if(dut.start)begin record12;
 if(begc!=-1)fail("overlap");
 cut=-1;fr=0;ov=0;pre=0;tot0=dut.sec_stall_cnt;qa=`H.quarantine_count;begc=ticks;reqc=-1;hatc=-1;donec=-1;used=`H.live_count;
 end
 if(dut.hat_enable && `H.state==0 && begc>=0)begin
 reqc=ticks;
 if(dut.alloc_ex && (dut.hat_size!==16 || (kind!=3 && dut.hat_tag!==5)))fail("input");
 end
 if(begc>=0)begin
 if(cut<0 && ((dut.alloc_ex && `H.state==3 && `H.pool_found_comb) || (dut.free_ex && `H.state==4 && (`H.MATCH_MODE==1 ? `H.pm_free_alloc_hit : `H.hat_table[`H.search_index][57:26]==`H.req_addr && `H.hat_table[`H.search_index][9:8]==`MEM_ALLOC))))cut=ticks;
 if(dut.freeze)begin fr=fr+1;if(cut<0)pre=pre+1;if(rib_hold)ov=ov+1;end
end
if(dut.hat_valid || dut.hat_error)hatc=ticks;
 if(dut.finish_op)begin
 if(cut<reqc || cut>ticks || dut.sec_stall_cnt-tot0!==fr || fr!==ticks-begc)fail("event audit");
 $fwrite(mf,"%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%h,%0d\n",r,dut.alloc_ex,used,qa,begc,reqc,cut,hatc,ticks,ticks-begc+1,fr,dut.sec_stall_cnt-tot0,pre,ov,dut.alloc_ex ? dut.hresult : dut.ie_reg1_rdata_o,dut.issued);
 if(dut.hfailed!==0 || begc<0 || reqc<begc || hatc<reqc)fail("lifecycle");
 if(dut.alloc_ex)begin
 if(kind==2)begin
 if(idx!=ops+1 || used!==n_live_actual || dut.hresult!==(32'h20000000+first_free*16) || `H.live_count!==used+1)begin $display("layout idx=%d used=%d target=%d first=%d actual=%h count=%d",idx,used,n_live_actual,first_free,dut.hresult,`H.live_count);fail("layout");end
 for(j=0;j<CAP;j=j+1)if(j!=first_free && `H.hat_table[j]!==saved_hat_snapshot[j])fail("other slot");
 end else if(allocs<aux)begin
 if(dut.hresult!==(32'h20000000+allocs*16))fail("allocation order");
 end
 sel=(dut.hresult-32'h20000000)>>4;
 if(`H.hat_table[sel][25:10]!==16)fail("metadata size");
 allocs=allocs+1;
 end
 if(kind<2 && mark>=10)begin
 if(ops<8)begin
 if(`H.quarantine_count!==ops+1)fail("fill");
 end else if(`H.quarantine_count!==8)fail("count");
 rr=ops<8 ? 0 : (ops-8)/2+1;
 if(`H.quarantine_head!==(rr%8))fail("head");
 for(j=0;j<`H.quarantine_count;j=j+1)
 if(`H.quarantine_queue[(rr+j)%8]!==(32'h20000000+((rr+j)%9)*16))fail("FIFO");
 if(dut.alloc_ex && (dut.hresult!==(32'h20000000+((rr-1)%9)*16) || dut.issued!==(2+(rr-1)/9)))fail("reuse");
 end
 if(kind==2 || kind==4 || (kind<2 && mark>=10))begin
 $fwrite(f,"%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%h,%0d\n",r,ops,mark,begc,reqc,hatc,ticks,ticks+1,ticks+1-begc,used,`H.quarantine_head,`H.quarantine_count,dut.alloc_ex ? dut.hresult : dut.ie_reg1_rdata_o,dut.issued);
 lastop=ops;lasttick=ticks+1;lastbeg=begc;
 ops=ops+1;
 end
 begc=-1;
 end
 if(kind==1 && mark==42 && dut.ie_inst_o[6:0]==7'h13 && dut.ie_inst_o[11:7]==20 && (dut.u_regs.regs[26]!==32'hcafebabe || dut.u_regs.regs[27]!==32'h55aa3344))fail("new readback");
 if(kind==3 && dut.ldmeta_ex)begin
 if(!lag)begin record12;ex=ticks;lag=1;valids=dut.mc_hit;end
 if(!dut.mc_stall)begin
 if(dut.qtag!==(expected[loads]<32'h20000020 ? 4'd7 : 4'd4) || dut.query_target!==expected[loads] || dut.mc_hit!==1 || dut.mc_base!==expected[loads] || dut.mc_size!==16)fail("query");
 $fwrite(f,"%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%h,%0d\n",r,loads,valids,ex,dut.mc_hit_cnt,dut.mc_miss_cnt,ticks,ticks+1,ticks+1-ex,`H.live_count,dut.u_mc_t4.victim,dut.qtag,dut.query_target,dut.mc_gen);
 loads=loads+1;lag=0;
 end end
 if(kind<2 && dut.checked_access && dut.ie_inst_o[6:0]==7'h23 && (mark==19||mark==21||mark==31 && dut.source_reg==8||mark==41))begin
 if(s2_we!==0 || m0_we!==0)fail("write escaped");
 if(!dut.mc_stall)begin
 oldpc=pc;oldaddr=addr;oldmem=u_ram._ram[addr[15:2]];oldgen=dut.snap;oldlive=dut.eff_gen;oldreason=mark>=31 ? `ERR_GEN_MISMATCH : `ERR_USE_AFTER_FREE;
 if(dut.reject!==1 || addr!==(32'h20000000+(faults%9)*16) || (mark>=31 && oldlive!==oldgen+1))fail("reject");
 #1;
 $fwrite(g,"%0d,%0d,%h,%h,%0d,%0d,%0d,0,%h,%h\n",r,faults,oldpc,oldaddr,oldgen,oldlive,fault_code_o,oldmem,u_ram._ram[oldaddr[15:2]]);
 if(fault_o!==1 || fault_pc_o!==oldpc || fault_code_o!==oldreason || oldmem!==u_ram._ram[oldaddr[15:2]] || (^oldmem)===1'bx)fail("fault");
 faults=faults+1;
 end end else if(dut.fault_now!==0)fail("unexpected fault");
 end
 if(kind<2 && (ops!=nops || faults!=9+(nops-8)/2 || dut.fault_cnt_r!==faults || allocs!=9+(nops-8)/2 || dut.u_regs.regs[26]!==32'hcafebabe || dut.u_regs.regs[27]!==32'h55aa3344))fail("round");
 if(kind==0 && lastmark!=10)fail("markers");
 if(kind==0)for(j=1;j<=8;j=j+1)if(u_ram._ram[j*4]!==4096+j)fail("sentinel");
 if(kind<2 && dut.u_regs.regs[25]!==32'h20000000+(((nops-8)/2-1)%9)*16)fail("last ptr");
 if(kind==3 && (loads!=nops || dut.mc_hit_cnt+dut.mc_miss_cnt!==loads))fail("load count");
 if(kind==4 && ops!=nops)fail("real prefill");
 end
 $fclose(f);$fclose(g);$display("PASS rounds=%d ops=%d loads=%d faults=%d",r,ops,loads,faults);$finish;
end
endmodule
