// Enabled by default. enable_i is a transaction strobe, not a static mode pin.
 wire alloc_ex = ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==1;
 wire free_ex = ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==2;
 wire lifecycle = alloc_ex || free_ex;
 reg pending;
 wire [31:0] hresult;
 wire hdone, hfailed, life;
 wire [15:0] issued;
 reg [8:0] init_count;
 wire ready = init_count==256;
 wire start = rst && ready && lifecycle && !pending;
 wire finish_op = lifecycle && pending && hdone;
 assign freeze = lifecycle && !finish_op;
 always @(posedge clk) begin
   if (!rst) begin pending<=0;init_count<=0;end
   else begin
     if(!ready)init_count<=init_count+1'b1;
     if(start) pending<=1;
     if(finish_op)pending<=0;
   end
 end
 `ifdef DIRECT
 assign hat_enable=start;
 assign hat_operation=alloc_ex ? `OP_HALLOC : `OP_HFREE;
 assign hat_addr=free_ex ? ie_reg1_rdata_o : 0;
 assign hat_size=alloc_ex ? ie_reg1_rdata_o[15:0] : 0;
 assign hat_tag=alloc_ex ? ie_reg2_rdata_o[3:0] : 0;
 assign hdone=hat_valid||hat_error;
 assign hfailed=hat_error;
 assign hresult=hat_alloc_addr;
 `else
 memory_security_instruction_handler bridge(
  .clk(clk),.rst_n(rst),.instruction_i(ie_inst_o),.instruction_valid_i(start),
  .rs1_data_i(ie_reg1_rdata_o),.rs2_data_i(ie_reg2_rdata_o),.rs1_tag_i(4'h0),.rs2_tag_i(4'h0),
  .security_enable_o(hat_enable),.security_operation_o(hat_operation),
  .security_addr_o(hat_addr),.security_size_o(hat_size),.security_tag_o(hat_tag),
  .security_valid_i(hat_valid),.security_error_i(hat_error),.security_alloc_addr_i(hat_alloc_addr),
  .result_o(hresult),.result_valid_o(hdone),.exception_o(hfailed));
 `endif
 // Shadow metadata indexed by architectural register. Preserve through ADDI copies.
 reg [31:0] has_pid;
 reg [15:0] version[0:31];
 reg [31:0] origin[0:31];
 reg [15:0] extent[0:31];
 wire [4:0] source_reg=ie_inst_o[19:15];
 wire [15:0] snap=version[source_reg];
 wire copy_pid=ie_inst_o[6:0]==7'h13 && ie_inst_o[14:12]==0 && has_pid[source_reg];
 integer jpid;
 always @(posedge clk) begin
  if(!rst)begin
   has_pid<=0;
   for(jpid=0;jpid<32;jpid=jpid+1)begin version[jpid]<=0;origin[jpid]<=0;extent[jpid]<=0;end
  end else if(final_reg_we && final_reg_waddr!=0)begin
   has_pid[final_reg_waddr]<=alloc_ex || copy_pid;
   version[final_reg_waddr]<=alloc_ex ? issued : copy_pid ? snap : 0;
   origin[final_reg_waddr]<=alloc_ex ? hresult : copy_pid ? origin[source_reg] : 0;
   extent[final_reg_waddr]<=alloc_ex ? ie_reg1_rdata_o[15:0] : copy_pid ? extent[source_reg] : 0;
  end
 end
 wire is_ls=ie_inst_o[6:0]==7'h03 || ie_inst_o[6:0]==7'h23;
 wire heap_address=check_addr>=32'h20000000 && check_addr<32'h20002000;
 wire checked_access=is_ls && (has_pid[source_reg] || heap_address);
 assign hat_query_en=checked_access || (safety_check_en && (ie_inst_o[6:0]==`INST_WRTAG || ie_inst_o[6:0]==`INST_LDPTR));
 wire mismatch=snap!=hat_ptr_gen;
 wire [32:0] last_exclusive={1'b0,check_addr}+(33'd1 << ie_inst_o[13:12]);
 wire bounds_ok=has_pid[source_reg] && check_addr>=origin[source_reg] &&
                 last_exclusive<=({1'b0,origin[source_reg]}+extent[source_reg]);
 wire [3:0] reason=!bounds_ok ? `ERR_INVALID_PTR :
                   (hat_ptr_freed || !life) ? `ERR_USE_AFTER_FREE :
                   mismatch ? `ERR_GEN_MISMATCH : 0;
 assign reject=checked_access && reason!=0;
 // Precise instruction suppression and registered fault notification, then resume next PC.
 always @(posedge clk)begin
  if(!rst)begin fault_o<=0; fault_code_o<=0;fault_pc_o<=0;end
  else begin
   fault_o<=reject || (finish_op && hfailed);
   fault_code_o<=reject ? reason : (finish_op && hfailed) ? hat_error_type : 0;
   if(reject || (finish_op && hfailed))fault_pc_o<=ie_inst_addr_o;
  end
 end
