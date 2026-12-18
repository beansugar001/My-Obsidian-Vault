 `ifndef BASE_MODE
 if(dut.start)begin
  if(request5!=0)$fatal(1,"overlap request");
  request5=c;kind5=dut.alloc_ex?1:2;accept5=0;eligible5=0;selected5=0;valid5=0;wait5=0;
  pc5=dut.ie_inst_addr_o;oldq5=dut.u_hat.u_hat_par.quarantine_count;live5=dut.u_hat.u_hat_par.live_count;
  q0_5=dut.u_hat.u_hat_par.quarantine_head;q1_5=dut.u_hat.u_hat_par.quarantine_tail;
  if(kind5==2)addr5=dut.ie_reg1_rdata_o;
 end
 if(dut.hat_enable && dut.u_hat.u_hat_par.state==0)begin
  if(request5==0 || accept5!=0)$fatal(1,"bad accept");
  accept5=c;
 end
 if(request5!=0)begin
  if(dut.freeze)wait5=wait5+1;
  if(dut.u_hat.u_hat_par.state==3)begin
   if(!dut.u_hat.u_hat_par.pool_found_comb || accept5==0 || selected5!=0 || kind5!=1)$fatal(1,"bad selection");
   eligible5=c-1;selected5=c;slotid5=dut.u_hat.u_hat_par.free_index;blk5=dut.u_hat.u_hat_par.pool_idx_comb;
   gen5=dut.u_hat.u_hat_par.ptr_alloc_count[slotid5];
   if(dut.u_hat.u_hat_par.memory_pool_bitmap[blk5]!==0 || inqueue5[blk5]!==0 || seen5[blk5]!==evicted5[blk5])$fatal(1,"pool provenance");
   candidate5=-1;
   for(ii5=0;ii5<32;ii5=ii5+1)if(candidate5<0 && !dut.u_hat.u_hat_par.memory_pool_bitmap[ii5])candidate5=ii5;
   if(candidate5>=0 && candidate5!=blk5)$fatal(1,"32-block priority");
   if(k==1)begin
    if(candidate5>=0)src32ok5=src32ok5+1;else src32other5=src32other5+1;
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
     inqueue5[ev5]=0;evicted5[ev5]=1;
    end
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
  if(!taken5)begin taken5=c;end
  if(dut.mc_stall)accesswait5=accesswait5+1;
  if(!dut.freeze && !dut.reject)begin
   access5=access5+1;
   if(access5<=4)$display("M5 tick=%0d allow=%0d pc=%h",taken5,c,dut.ie_inst_addr_o);
   taken5=0;
  end
 end
 `endif

