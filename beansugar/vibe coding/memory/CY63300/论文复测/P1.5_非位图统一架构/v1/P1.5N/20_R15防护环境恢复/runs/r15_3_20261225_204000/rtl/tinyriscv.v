
`include "defines.v"


module tinyriscv(
    output reg fault_o, output reg [3:0] fault_code_o, output reg [31:0] fault_pc_o,

    input wire clk,
    input wire rst,

    output wire[`MemAddrBus] rib_ex_addr_o,
    input wire[`MemBus] rib_ex_data_i,
    output wire[`MemBus] rib_ex_data_o,
    output wire rib_ex_req_o,
    output wire rib_ex_we_o,


    output wire[`ExtTagBus] rib_ex_tag_o,
    input wire[`ExtTagBus] rib_ex_tag_i,
    output wire rib_ex_tag_we_o,

    output wire[`MemAddrBus] rib_pc_addr_o,
    input wire[`MemBus] rib_pc_data_i,

    input wire[`RegAddrBus] jtag_reg_addr_i,
    input wire[`RegBus] jtag_reg_data_i,
    input wire jtag_reg_we_i,
    output wire[`RegBus] jtag_reg_data_o,

    input wire rib_hold_flag_i,
    input wire jtag_halt_flag_i,
    input wire jtag_reset_flag_i,

    input wire[`INT_BUS] int_i

    );


    wire[`ExtTagBus] mem_tag_i;
    wire[`ExtTagBus] mem_tag_o;
    wire mem_tag_we_o = 1'b0; // ordinary path has no tag payload; FNST mux owns writes
 wire trap_take; wire [31:0] trap_pc_target, mc_base;
    wire fnst_mem_tag_we_o;
    wire fnld_mem_tag_we_o;


	wire[`InstAddrBus] pc_pc_o;


	wire[`InstBus] if_inst_o;
    wire[`InstAddrBus] if_inst_addr_o;
    wire[`INT_BUS] if_int_flag_o;


    wire[`RegAddrBus] id_reg1_raddr_o;
    wire[`RegAddrBus] id_reg2_raddr_o;
    wire[`InstBus] id_inst_o;
    wire[`InstAddrBus] id_inst_addr_o;
    wire[`RegBus] id_reg1_rdata_o;
    wire[`RegBus] id_reg2_rdata_o;
    wire id_reg_we_o;
    wire[`RegAddrBus] id_reg_waddr_o;
 wire [31:0] d3_data;

    wire[`MemAddrBus] id_csr_raddr_o;
    wire id_csr_we_o;
    wire[`RegBus] id_csr_rdata_o;
    wire[`MemAddrBus] id_csr_waddr_o;
    wire[`MemAddrBus] id_op1_o;
    wire[`MemAddrBus] id_op2_o;
    wire[`MemAddrBus] id_op1_jump_o;
    wire[`MemAddrBus] id_op2_jump_o;


    wire[`InstBus] ie_inst_o;
    wire[`InstAddrBus] ie_inst_addr_o;
    wire ie_reg_we_o;
    wire[`RegAddrBus] ie_reg_waddr_o;
    wire[`RegBus] ie_reg1_rdata_o;
    wire[`RegBus] ie_reg2_rdata_o;
    wire ie_csr_we_o;
    wire[`MemAddrBus] ie_csr_waddr_o;
    wire[`RegBus] ie_csr_rdata_o;
    wire[`MemAddrBus] ie_op1_o;
    wire[`MemAddrBus] ie_op2_o;
    wire[`MemAddrBus] ie_op1_jump_o;
    wire[`MemAddrBus] ie_op2_jump_o;


    wire[`MemBus] ex_mem_wdata_o;
    wire[`MemAddrBus] ex_mem_raddr_o;
    wire[`MemAddrBus] ex_mem_waddr_o;
    wire ex_mem_we_o;
    wire ex_mem_req_o;
    wire[`RegBus] ex_reg_wdata_o;
    wire ex_reg_we_o;
    wire[`RegAddrBus] ex_reg_waddr_o;
    wire ex_hold_flag_o;
    wire ex_jump_flag_o;
    wire[`InstAddrBus] ex_jump_addr_o;
    wire ex_div_start_o;
    wire[`RegBus] ex_div_dividend_o;
    wire[`RegBus] ex_div_divisor_o;
    wire[2:0] ex_div_op_o;
    wire[`RegAddrBus] ex_div_reg_waddr_o;
    wire[`RegBus] ex_csr_wdata_o;
    wire ex_csr_we_o;
    wire[`MemAddrBus] ex_csr_waddr_o;


    wire ex_tag_we_o;
    wire ex_tag_value_o;
    wire[`RegAddrBus] ex_tag_addr_o;


    wire[`RegBus] regs_rdata1_o;
    wire[`RegBus] regs_rdata2_o;


    reg [31:0] sec_stall_cnt;
    wire[`RegBus] csr_data_o;
    wire[`RegBus] csr_clint_data_o;
    wire csr_global_int_en_o;
    wire[`RegBus] csr_clint_csr_mtvec;
    wire[`RegBus] csr_clint_csr_mepc;
    wire[`RegBus] csr_clint_csr_mstatus;


    wire[`Hold_Flag_Bus] ctrl_hold_flag_o;
    wire ctrl_jump_flag_o;
    wire[`InstAddrBus] ctrl_jump_addr_o;


    wire[`RegBus] div_result_o;
	wire div_ready_o;
    wire div_busy_o;
    wire[`RegAddrBus] div_reg_waddr_o;


    wire clint_we_o;
    wire[`MemAddrBus] clint_waddr_o;
    wire[`MemAddrBus] clint_raddr_o;
    wire[`RegBus] clint_data_o;
    wire[`InstAddrBus] clint_int_addr_o;
    wire clint_int_assert_o;
    wire clint_hold_flag_o;


    wire bnb_index_we;
    wire[4:0] bnb_index_addr;
    wire[2:0] bnb_index_value;
    wire[2:0] bnb_index;
    wire bnb_index_valid;

    wire bnb_lookup_we;
    wire[2:0] bnb_lookup_addr;
    wire[`RegBus] bnb_lookup_base;
    wire[`RegBus] bnb_lookup_bound;
    wire[`RegBus] bnb_lookup_ptr_id;
    wire bnb_lookup_valid;

    wire bnb_stack_push;
    wire bnb_stack_pop;
    wire[`RegBus] bnb_stack_ptr_id_o;
    wire[`RegBus] bnb_stack_ptr_id_i;

    wire bnb_check_en;
    wire bnb_check_valid;
    wire[`RegBus] check_addr;


    wire[2:0] bnb_lookup_addr_we;
    wire[`RegBus] bnb_lookup_base_i;
    wire[`RegBus] bnb_lookup_bound_i;
    wire[`RegBus] bnb_lookup_ptr_id_i;
    wire bnb_lookup_wt;

    wire seu_bnb_lookup_wt;
    wire seu_bnb_lookup_alloc_req_o;
    wire[`RegBus] seu_bnb_lookup_alloc_ptr_id_o;

    wire[2:0] exec_index_value;
    wire exec_index_valid;


    wire seu_bnb_index_we_o;
    wire[4:0] seu_bnb_index_addr_o;
    wire[2:0] seu_bnb_index_value_o;
    wire seu_bnb_lookup_we_o;
    wire[2:0] seu_bnb_lookup_addr_o;
    wire[2:0] seu_bnb_lookup_addr_we_o;
    wire[`RegBus] seu_bnb_lookup_base_o;
    wire[`RegBus] seu_bnb_lookup_bound_o;
    wire[`RegBus] seu_bnb_lookup_ptr_id_o;
    wire seu_bnb_stack_push_o;
    wire seu_bnb_stack_pop_o;
    wire[`RegBus] seu_bnb_stack_ptr_id_o;


    wire[6:0] ex_opcode;
    wire ex_inst_bit20;


    wire reg1_tag;
    wire reg2_tag;
    wire reg_tag_we;
    wire reg_tag_value;
    wire[`RegAddrBus] reg_tag_addr;


    wire[`SEC_LEVEL_BUS] reg1_sec_level;
    wire[`SEC_LEVEL_BUS] reg2_sec_level;
    wire[`SEC_LEVEL_BUS] reg3_sec_level;
    wire reg1_trust;
    wire reg2_trust;
    wire reg3_trust;

    wire[`SEC_LEVEL_BUS] id_reg1_sec_level;
    wire[`SEC_LEVEL_BUS] id_reg2_sec_level;
    wire[`SEC_LEVEL_BUS] id_reg3_sec_level;
    wire id_reg1_trust;
    wire id_reg2_trust;
    wire id_reg3_trust;

    wire[`SEC_LEVEL_BUS] ie_reg1_sec_level_o;
    wire[`SEC_LEVEL_BUS] ie_reg2_sec_level_o;
    wire[`SEC_LEVEL_BUS] ie_reg3_sec_level_o;
    wire ie_reg1_trust_o;
    wire ie_reg2_trust_o;
    wire ie_reg3_trust_o;

    wire[`SEC_LEVEL_BUS] tcu_result_sec_level;
    wire tcu_result_trust;

    wire[`ExtTagBus] id_ext_tag;
    wire[`ExtTagBus] ie_ext_tag_o;
    wire[`ExtTagBus] ex_ext_tag;
    wire[`ExtTagBus] seu_ext_tag;
    wire[`ExtTagBus] ext_tag_o;


    wire seu_enable;
    wire[`RegBus] seu_result;
    wire seu_ready;
    wire id_is_security_inst;
    wire ie_is_security_inst;


    wire seu_plm_we_o;
    wire[`MemAddrBus] seu_plm_addr_o;
    wire[`RegBus] seu_plm_wdata_o;


    wire seu_csr_we_o;
    wire[`MemAddrBus] seu_csr_waddr_o;
    wire[`RegBus] seu_csr_wdata_o;


    wire seu_reg_tag_we;
    wire[`RegAddrBus] seu_reg_tag_addr;


    wire[`RegBus] tcu_result;
    wire tcu_result_tag;
    wire tcu_illegal_op;


    wire[`RegBus] csr_plbr;
    wire[`RegBus] csr_bnbsp;
    wire alloc_new_ptr;


    wire id_reg1_tag;
    wire id_reg2_tag;
    wire id_tag_we;
    wire id_tag_value;
    wire[`RegAddrBus] id_tag_addr;
    wire seu_reg_we;
    wire[`RegAddrBus] seu_reg_waddr;
    wire tag_we_o;
    wire[`RegAddrBus] tag_addr_o;


    wire[`RegAddrBus] id_reg3_raddr;
    wire[`RegBus] regs_rdata3_o;
    wire id_reg3_tag_o;
    wire[`MemAddrBus] id_op3;

    wire ie_reg3_tag;

    wire ie_reg1_tag_o;
    wire ie_reg2_tag_o;
    wire ie_reg3_tag_o;
    wire ie_tag_we_o;
    wire ie_tag_value_o;
    wire[`RegAddrBus] ie_tag_addr_o;
    wire[`RegBus] ie_reg3_rdata_o;
    wire[`RegBus] id_reg3_rdata_o;
    wire[`MemAddrBus] ie_op3_o;


    wire seu_mem_we;
    wire[`MemAddrBus] seu_mem_addr;
    wire[`RegBus] seu_mem_wdata;
    wire seu_mem_req;

    wire ex_reg_tag;

    wire seu_hold_flag;


    wire bnb_lookup_alloc_req;
    wire[`RegBus] bnb_lookup_alloc_ptr_id;

    wire[2:0] bnb_lookup_alloc_addr;
    wire bnb_lookup_alloc_valid;


    wire ldptr_start;
    wire ldptr_ready;
    wire ldptr_busy;
    wire[`RegBus] ldptr_result;
    wire[`MemAddrBus] ldptr_mem_addr;
    wire ldptr_mem_req;
    wire ldptr_mem_we;


    wire ldptr_bnb_index_we;
    wire[4:0] ldptr_bnb_index_addr;
    wire[2:0] ldptr_bnb_index_value;

    wire ldptr_bnb_lookup_we;
    wire[2:0] ldptr_bnb_lookup_addr;
    wire[2:0] ldptr_bnb_lookup_addr_we;
    wire[`RegBus] ldptr_bnb_lookup_base;
    wire[`RegBus] ldptr_bnb_lookup_bound;
    wire[`RegBus] ldptr_bnb_lookup_ptr_id;
    wire ldptr_bnb_lookup_wt;

    wire ldptr_bnb_lookup_alloc_req;
    wire[`RegBus] ldptr_bnb_lookup_alloc_ptr_id;

    wire ldptr_reg_we;
    wire[`RegAddrBus] ldptr_reg_waddr;
    wire[`RegBus] ldptr_reg_wdata;


    wire ldptr_reg_tag_we;
    wire[`RegAddrBus] ldptr_reg_tag_addr;
    wire[`ExtTagBus] ldptr_ext_tag;

    wire fnst_start;
    wire fnst_ready;
    wire fnst_busy;
    wire[`MemAddrBus] fnst_mem_addr;
    wire[`RegBus] fnst_mem_wdata;
    wire fnst_mem_req;
    wire fnst_mem_we;
    wire fnst_csr_we;
    wire[`MemAddrBus] fnst_csr_waddr;
    wire[`RegBus] fnst_csr_wdata;
    wire fnst_bnb_stack_push;
    wire[`RegBus] fnst_bnb_stack_ptr_id;


    wire fnld_start;
    wire fnld_ready;
    wire fnld_busy;
    wire[`RegBus] fnld_result;
    wire[`MemAddrBus] fnld_mem_addr;
    wire fnld_mem_req;
    wire fnld_mem_we;
    wire fnld_csr_we;
    wire[`MemAddrBus] fnld_csr_waddr;
    wire[`RegBus] fnld_csr_wdata;


    wire fnld_bnb_index_we;
    wire[4:0] fnld_bnb_index_addr;
    wire[2:0] fnld_bnb_index_value;
    wire fnld_bnb_lookup_we;
    wire[2:0] fnld_bnb_lookup_addr;
    wire[2:0] fnld_bnb_lookup_addr_we;
    wire[`RegBus] fnld_bnb_lookup_base;
    wire[`RegBus] fnld_bnb_lookup_bound;
    wire[`RegBus] fnld_bnb_lookup_ptr_id;
    wire fnld_bnb_lookup_wt;
    wire fnld_bnb_lookup_alloc_req;
    wire[`RegBus] fnld_bnb_lookup_alloc_ptr_id;


    wire fnld_reg_tag_we;
    wire[`RegAddrBus] fnld_reg_tag_addr;
    wire[`ExtTagBus] fnld_ext_tag;
    wire fnld_reg_we;
    wire[`RegAddrBus] fnld_reg_waddr;
    wire[`RegBus] fnld_reg_wdata;


    wire final_reg_we;
    wire[`RegAddrBus] final_reg_waddr;
    wire[`RegBus] final_reg_wdata;

    wire csr_we_o;
    wire[`MemAddrBus] csr_waddr_o;
    wire[`RegBus] csr_wdata_o;


    wire safety_check_en;
    wire safety_lock;
    wire regobj_ex, regobj_illegal;
    wire tcu_op1_tag, tcu_op2_tag, tcu_fault;


    wire freeze, reject, lifecycle, finish_op, alloc_ex, ldmeta_ex, hfailed, mc_stall, mc_hit;
    wire [31:0] hresult;
    wire [31:0] csr_mtvec_val = csr_clint_csr_mtvec;
    wire hat_enable;
    wire[2:0] hat_operation;
    wire[`ADDR_WIDTH-1:0] hat_addr;
    wire[`SIZE_WIDTH-1:0] hat_size;
    wire[`TAG_WIDTH-1:0] hat_tag;
    wire[`ADDR_WIDTH-1:0] hat_alloc_addr;
    wire hat_valid;
    wire hat_error;
    wire[3:0] hat_error_type;


    wire bnb_ptr_freed;
    wire bnb_ptr_valid;
    wire[`GEN_WIDTH-1:0] bnb_ptr_gen;
    wire[7:0] bnb_lookup_freed_vec;


    wire hat_ptr_freed;
    wire[`GEN_WIDTH-1:0] hat_ptr_gen;
    wire hat_query_en;wire qr14,stall14;


    assign rib_ex_tag_o = mem_tag_o;
    assign rib_ex_tag_we_o = (reject || lifecycle || mc_stall || ldmeta_ex) ? 1'b0 : (fnld_busy) ? fnld_mem_tag_we_o :
                        (fnst_busy) ? fnst_mem_tag_we_o :
                        mem_tag_we_o;
    assign mem_tag_i = rib_ex_tag_i;


    assign ext_tag_o = (fnld_busy && fnld_reg_tag_we) ? fnld_ext_tag :
        (ldptr_busy && ldptr_reg_tag_we) ? ldptr_ext_tag :
        (ie_is_security_inst ? seu_ext_tag : ex_ext_tag);


    assign csr_we_o = (fnld_busy && fnld_csr_we) ? fnld_csr_we :
                     (fnst_busy && fnst_csr_we) ? fnst_csr_we :
                     (ie_is_security_inst ? seu_csr_we_o : ex_csr_we_o);

    assign csr_waddr_o = (fnld_busy && fnld_csr_we) ? fnld_csr_waddr :
                        (fnst_busy && fnst_csr_we) ? fnst_csr_waddr :
                        (ie_is_security_inst ? seu_csr_waddr_o : ex_csr_waddr_o);

    assign csr_wdata_o = (fnld_busy && fnld_csr_we) ? fnld_csr_wdata :
                        (fnst_busy && fnst_csr_we) ? fnst_csr_wdata :
                        (ie_is_security_inst ? seu_csr_wdata_o : ex_csr_wdata_o);


    assign rib_ex_addr_o = (fnld_busy) ? fnld_mem_addr :
                          (fnst_busy) ? fnst_mem_addr :
                          (ldptr_busy) ? ldptr_mem_addr :
                          (ie_is_security_inst && seu_mem_req) ? seu_mem_addr :
                          ((ex_mem_we_o == `WriteEnable) ? ex_mem_waddr_o : ex_mem_raddr_o);

    assign rib_ex_data_o = (fnld_busy) ? `ZeroWord :
                          (fnst_busy) ? fnst_mem_wdata :
                          (ldptr_busy) ? `ZeroWord :
                          (ie_is_security_inst && seu_mem_req) ? seu_mem_wdata :
                          ex_mem_wdata_o;

    assign rib_ex_req_o = (reject || lifecycle || mc_stall) ? 1'b0 : ldmeta_ex ? 1'b1 : (fnld_busy) ? fnld_mem_req :
                         (fnst_busy) ? fnst_mem_req :
                         (ldptr_busy) ? ldptr_mem_req :
                         (ie_is_security_inst && seu_mem_req) ? seu_mem_req :
                         ex_mem_req_o;

    assign rib_ex_we_o = (reject || lifecycle || mc_stall || ldmeta_ex) ? 1'b0 : (fnld_busy) ? fnld_mem_we :
                        (fnst_busy) ? fnst_mem_we :
                        (ldptr_busy) ? ldptr_mem_we :
                        (ie_is_security_inst && seu_mem_req) ? seu_mem_we :
                        ex_mem_we_o;

    assign rib_pc_addr_o = pc_pc_o;


    assign bnb_index_we = (fnld_busy) ? fnld_bnb_index_we :
                          (fnst_busy) ? `WriteDisable :
                          (ldptr_busy) ? ldptr_bnb_index_we :
                          seu_bnb_index_we_o;

    assign bnb_index_addr = (fnld_busy) ? fnld_bnb_index_addr :
                            (fnst_busy) ? 5'h0 :
                            (ldptr_busy) ? ldptr_bnb_index_addr :
                            seu_bnb_index_addr_o;

    assign bnb_index_value = (fnld_busy) ? fnld_bnb_index_value :
                             (fnst_busy) ? 3'h0 :
                             (ldptr_busy) ? ldptr_bnb_index_value :
                             seu_bnb_index_value_o;


    assign bnb_lookup_we = (fnld_busy) ? fnld_bnb_lookup_we :
                           (fnst_busy) ? `WriteDisable :
                           (ldptr_busy) ? ldptr_bnb_lookup_we :
                           seu_bnb_lookup_we_o;

    assign bnb_lookup_addr = (fnld_busy) ? fnld_bnb_lookup_addr :
                             (fnst_busy) ? 3'h0 :
                             (ldptr_busy) ? ldptr_bnb_lookup_addr :
                             seu_bnb_lookup_addr_o;

    assign bnb_lookup_addr_we = (fnld_busy) ? fnld_bnb_lookup_addr_we :
                               (fnst_busy) ? 3'h0 :
                               (ldptr_busy) ? ldptr_bnb_lookup_addr_we :
                               seu_bnb_lookup_addr_we_o;

    assign bnb_lookup_base_i = (fnld_busy) ? fnld_bnb_lookup_base :
                              (fnst_busy) ? `ZeroWord :
                              (ldptr_busy) ? ldptr_bnb_lookup_base :
                              seu_bnb_lookup_base_o;

    assign bnb_lookup_bound_i = (fnld_busy) ? fnld_bnb_lookup_bound :
                               (fnst_busy) ? `ZeroWord :
                               (ldptr_busy) ? ldptr_bnb_lookup_bound :
                               seu_bnb_lookup_bound_o;

    assign bnb_lookup_ptr_id_i = (fnld_busy) ? fnld_bnb_lookup_ptr_id :
                                 (fnst_busy) ? `ZeroWord :
                                 (ldptr_busy) ? ldptr_bnb_lookup_ptr_id :
                                 seu_bnb_lookup_ptr_id_o;

    assign bnb_lookup_wt = (fnld_busy) ? fnld_bnb_lookup_wt :
                           (fnst_busy) ? 1'b0 :
                           (ldptr_busy) ? ldptr_bnb_lookup_wt :
                           seu_bnb_lookup_wt;


    assign bnb_lookup_alloc_req = (fnld_busy) ? fnld_bnb_lookup_alloc_req :
                                  (fnst_busy) ? `False :
                                  (ldptr_busy) ? ldptr_bnb_lookup_alloc_req :
                                  seu_bnb_lookup_alloc_req_o;

    assign bnb_lookup_alloc_ptr_id = (fnld_busy) ? fnld_bnb_lookup_alloc_ptr_id :
                                     (fnst_busy) ? `ZeroWord :
                                     (ldptr_busy) ? ldptr_bnb_lookup_alloc_ptr_id :
                                     seu_bnb_lookup_alloc_ptr_id_o;


    assign bnb_stack_push = (fnld_busy) ? `False :
                            (fnst_busy || fnst_start) ? fnst_bnb_stack_push :
                            seu_bnb_stack_push_o;

    assign bnb_stack_pop = (fnld_busy) ? `True :
                           (fnst_busy) ? `False :
                           seu_bnb_stack_pop_o;

    assign bnb_stack_ptr_id_i = (fnld_busy) ? `ZeroWord :
                                (fnst_busy || fnst_start) ? fnst_bnb_stack_ptr_id :
                                seu_bnb_stack_ptr_id_o;


    assign tag_we_o = (reject || lifecycle || mc_stall || ldmeta_ex) ? 1'b0 : (fnld_busy && fnld_reg_tag_we) ? fnld_reg_tag_we :
                      (ldptr_busy && ldptr_reg_tag_we) ? ldptr_reg_tag_we :
                      (ie_is_security_inst ? seu_reg_tag_we : ex_tag_we_o);

    assign tag_addr_o = (fnld_busy && fnld_reg_tag_we) ? fnld_reg_tag_addr :
                        (ldptr_busy && ldptr_reg_tag_we) ? ldptr_reg_tag_addr :
                        (ie_is_security_inst ? seu_reg_tag_addr : ex_tag_addr_o);


    assign final_reg_we = trap_take ? 1'b1 : (reject || mc_stall || regobj_illegal || tcu_fault) ? 1'b0 : regobj_ex ? 1'b1 : lifecycle ? (finish_op && alloc_ex && !hfailed) : ldmeta_ex ? 1'b1 : (fnld_busy && fnld_reg_we) ? fnld_reg_we :
                          (ldptr_busy && ldptr_reg_we) ? ldptr_reg_we :
                          (ie_is_security_inst ? seu_reg_we : ex_reg_we_o);

    assign final_reg_waddr = trap_take ? 5'd30 : (lifecycle || ldmeta_ex || regobj_ex) ? ie_inst_o[11:7] : (fnld_busy && fnld_reg_we) ? fnld_reg_waddr :
                             (ldptr_busy && ldptr_reg_we) ? ldptr_reg_waddr :
                             (ie_is_security_inst ? seu_reg_waddr : ex_reg_waddr_o);

    assign final_reg_wdata = trap_take ? ie_inst_addr_o : regobj_ex ? ie_reg1_rdata_o : lifecycle ? hresult : ldmeta_ex ? mc_base : (fnld_busy && fnld_reg_we) ? fnld_reg_wdata :
                         (ldptr_busy && ldptr_reg_we) ? ldptr_reg_wdata :
                         (ie_is_security_inst ? seu_result : ex_reg_wdata_o);


    // Check pre-authorization effective address. Keep committed bus access gated.
    assign check_addr = (ie_inst_o[6:0]==7'h03 || ie_inst_o[6:0]==7'h23) ? (ie_op1_o + ie_op2_o) : ex_mem_raddr_o;


    assign ex_opcode = ie_inst_o[6:0];
    assign ex_inst_bit20 = ie_inst_o[20];
    assign alloc_new_ptr = (
        (ex_opcode == `INST_WRTAG && ex_inst_bit20 == 1'b1) ||
        (ex_opcode == `INST_LDPTR)
    );


    pc_reg u_pc_reg(
        .clk(clk),
        .rst(rst),
        .jtag_reset_flag_i(jtag_reset_flag_i),
        .pc_o(pc_pc_o),
        .hold_flag_i(freeze ? `Hold_Pc : ctrl_hold_flag_o),
        .jump_flag_i(ctrl_jump_flag_o),
        .jump_addr_i(ctrl_jump_addr_o)
    );


    ctrl u_ctrl(
        .rst(rst),
        .jump_flag_i(ex_jump_flag_o || trap_take),
        .jump_addr_i(trap_take ? trap_pc_target : ex_jump_addr_o),
        .hold_flag_ex_i(ex_hold_flag_o),
        .hold_flag_rib_i(rib_hold_flag_i),
        .hold_flag_o(ctrl_hold_flag_o),
        .hold_flag_clint_i(clint_hold_flag_o),
        .jump_flag_o(ctrl_jump_flag_o),
        .jump_addr_o(ctrl_jump_addr_o),
        .jtag_halt_flag_i(jtag_halt_flag_i),
        .hold_flag_seu_i(seu_hold_flag)

    );


    regs u_regs(
        .clk(clk),
        .rst(rst),
        .we_i(final_reg_we),
        .waddr_i(final_reg_waddr),
        .wdata_i(final_reg_wdata),
        .raddr1_i(id_reg1_raddr_o),
        .rdata1_o(regs_rdata1_o),
        .raddr2_i(id_reg2_raddr_o),
        .rdata2_o(regs_rdata2_o),
        .jtag_we_i(jtag_reg_we_i),
        .jtag_addr_i(jtag_reg_addr_i),
        .jtag_data_i(jtag_reg_data_i),
        .jtag_data_o(jtag_reg_data_o),

        .tag_we_i(tag_we_o),
        .tag_addr_i(tag_addr_o),
        .ext_tag_i(ext_tag_o),

        .rdata1_tag_o(reg1_tag),
        .rdata2_tag_o(reg2_tag),
        .rdata1_sec_level_o(reg1_sec_level),
        .rdata2_sec_level_o(reg2_sec_level),
        .rdata1_trust_o(reg1_trust),
        .rdata2_trust_o(reg2_trust),

        .raddr3_i(id_reg3_raddr),
        .rdata3_o(regs_rdata3_o),
        .rdata3_tag_o(reg3_tag),
        .rdata3_sec_level_o(reg3_sec_level),
        .rdata3_trust_o(reg3_trust)
    );


        csr_reg u_csr_reg(
            .clk(clk),
            .rst(rst),

        .we_i(csr_we_o),

        .raddr_i(id_csr_raddr_o),

        .waddr_i(csr_waddr_o),

        .data_i(csr_wdata_o),

        .data_o(csr_data_o),
        .global_int_en_o(csr_global_int_en_o),
        .clint_we_i(clint_we_o),
        .clint_raddr_i(clint_raddr_o),
        .clint_waddr_i(clint_waddr_o),
        .clint_data_i(clint_data_o),
        .clint_data_o(csr_clint_data_o),
        .clint_csr_mtvec(csr_clint_csr_mtvec),
        .clint_csr_mepc(csr_clint_csr_mepc),
        .clint_csr_mstatus(csr_clint_csr_mstatus),

        .plbr_o(csr_plbr),
        .bnbsp_o(csr_bnbsp),
        .alloc_new_ptr_i(alloc_new_ptr),
        .safety_check_en_o(safety_check_en),
        .safety_lock_o(safety_lock)
    );


    if_id u_if_id(.freeze(freeze),
        .clk(clk),
        .rst(rst),
        .inst_i(rib_pc_data_i),
        .inst_addr_i(pc_pc_o),
        .int_flag_i(int_i),
        .int_flag_o(if_int_flag_o),
        .hold_flag_i(ctrl_hold_flag_o),
        .inst_o(if_inst_o),
        .inst_addr_o(if_inst_addr_o)
    );


    id u_id(
        .rst(rst),
        .inst_i(if_inst_o),
        .inst_addr_i(if_inst_addr_o),
        .reg1_rdata_i(regs_rdata1_o),
        .reg2_rdata_i(regs_rdata2_o),
        .ex_jump_flag_i(ex_jump_flag_o),
        .reg1_raddr_o(id_reg1_raddr_o),
        .reg2_raddr_o(id_reg2_raddr_o),
        .inst_o(id_inst_o),
        .inst_addr_o(id_inst_addr_o),
        .reg1_rdata_o(id_reg1_rdata_o),
        .reg2_rdata_o(id_reg2_rdata_o),
        .reg_we_o(id_reg_we_o),
        .reg_waddr_o(id_reg_waddr_o),
        .op1_o(id_op1_o),
        .op2_o(id_op2_o),
        .op1_jump_o(id_op1_jump_o),
        .op2_jump_o(id_op2_jump_o),
        .csr_rdata_i(d3_data),
        .csr_raddr_o(id_csr_raddr_o),
        .csr_we_o(id_csr_we_o),
        .csr_rdata_o(id_csr_rdata_o),
        .csr_waddr_o(id_csr_waddr_o),
        .is_security_inst_o(id_is_security_inst),

        .reg1_tag_i(reg1_tag),
        .reg2_tag_i(reg2_tag),
        .reg1_sec_level_i(reg1_sec_level),
        .reg2_sec_level_i(reg2_sec_level),
        .reg1_trust_i(reg1_trust),
        .reg2_trust_i(reg2_trust),
        .reg1_tag_o(id_reg1_tag),
        .reg2_tag_o(id_reg2_tag),
        .reg1_sec_level_o(id_reg1_sec_level),
        .reg2_sec_level_o(id_reg2_sec_level),
        .reg1_trust_o(id_reg1_trust),
        .reg2_trust_o(id_reg2_trust),

        .tag_we_o(id_tag_we),
        .ext_tag_o(id_ext_tag),
        .tag_addr_o(id_tag_addr),

        .reg3_rdata_i(regs_rdata3_o),
        .reg3_tag_i(reg3_tag),
        .reg3_sec_level_i(reg3_sec_level),
        .reg3_sec_level_o(id_reg3_sec_level),
        .reg3_trust_i(reg3_trust),
        .reg3_trust_o(id_reg3_trust),
        .reg3_raddr_o(id_reg3_raddr),
        .reg3_rdata_o(id_reg3_rdata_o),
        .reg3_tag_o(id_reg3_tag_o),
        .op3_o(id_op3)
    );


    id_ex u_id_ex(.freeze(freeze),
        .clk(clk),
        .rst(rst),
        .inst_i(id_inst_o),
        .inst_addr_i(id_inst_addr_o),
        .reg_we_i(id_reg_we_o),
        .reg_waddr_i(id_reg_waddr_o),
        .reg1_rdata_i(id_reg1_rdata_o),
        .reg2_rdata_i(id_reg2_rdata_o),
        .hold_flag_i(ctrl_hold_flag_o),
        .inst_o(ie_inst_o),
        .inst_addr_o(ie_inst_addr_o),
        .reg_we_o(ie_reg_we_o),
        .reg_waddr_o(ie_reg_waddr_o),
        .reg1_rdata_o(ie_reg1_rdata_o),
        .reg2_rdata_o(ie_reg2_rdata_o),
        .op1_i(id_op1_o),
        .op2_i(id_op2_o),
        .op1_jump_i(id_op1_jump_o),
        .op2_jump_i(id_op2_jump_o),
        .op1_o(ie_op1_o),
        .op2_o(ie_op2_o),
        .op1_jump_o(ie_op1_jump_o),
        .op2_jump_o(ie_op2_jump_o),
        .csr_we_i(id_csr_we_o),
        .csr_waddr_i(id_csr_waddr_o),
        .csr_rdata_i(id_csr_rdata_o),
        .csr_we_o(ie_csr_we_o),
        .csr_waddr_o(ie_csr_waddr_o),
        .csr_rdata_o(ie_csr_rdata_o),

        .reg1_tag_i(id_reg1_tag),
        .reg2_tag_i(id_reg2_tag),
        .reg1_sec_level_i(id_reg1_sec_level),
        .reg2_sec_level_i(id_reg2_sec_level),
        .reg1_trust_i(id_reg1_trust),
        .reg2_trust_i(id_reg2_trust),
        .tag_we_i(id_tag_we),
        .tag_addr_i(id_tag_addr),
        .is_security_inst_i(id_is_security_inst),
        .is_security_inst_o(ie_is_security_inst),

        .reg1_tag_o(ie_reg1_tag_o),
        .reg2_tag_o(ie_reg2_tag_o),
        .reg1_sec_level_o(ie_reg1_sec_level_o),
        .reg2_sec_level_o(ie_reg2_sec_level_o),
        .reg1_trust_o(ie_reg1_trust_o),
        .reg2_trust_o(ie_reg2_trust_o),
        .tag_we_o(ie_tag_we_o),
        .ext_tag_i(id_ext_tag), .ext_tag_o(ie_ext_tag_o),
        .tag_addr_o(ie_tag_addr_o),

        .reg3_rdata_i(id_reg3_rdata_o),
        .reg3_tag_i(id_reg3_tag_o),
        .op3_i(id_op3),

        .reg3_rdata_o(ie_reg3_rdata_o),
        .reg3_sec_level_i(id_reg3_sec_level),
        .reg3_trust_i(id_reg3_trust),
        .reg3_sec_level_o(ie_reg3_sec_level_o),
        .reg3_trust_o(ie_reg3_trust_o),
        .reg3_tag_o(ie_reg3_tag_o),
        .op3_o(ie_op3_o)
    );


    ex u_ex(
        .rst(rst),
        .inst_i(ie_inst_o),
        .inst_addr_i(ie_inst_addr_o),
        .reg_we_i(ie_reg_we_o),
        .reg_waddr_i(ie_reg_waddr_o),
        .reg1_rdata_i(ie_reg1_rdata_o),
        .reg2_rdata_i(ie_reg2_rdata_o),
        .op1_i(ie_op1_o),
        .op2_i(ie_op2_o),
        .op1_jump_i(ie_op1_jump_o),
        .op2_jump_i(ie_op2_jump_o),
        .mem_rdata_i(reject ? 32'h0 : rib_ex_data_i),
        .mem_wdata_o(ex_mem_wdata_o),
        .mem_raddr_o(ex_mem_raddr_o),
        .mem_waddr_o(ex_mem_waddr_o),
        .mem_we_o(ex_mem_we_o),
        .mem_req_o(ex_mem_req_o),
        .reg_wdata_o(ex_reg_wdata_o),
        .reg_we_o(ex_reg_we_o),
        .reg_waddr_o(ex_reg_waddr_o),
        .hold_flag_o(ex_hold_flag_o),
        .jump_flag_o(ex_jump_flag_o),
        .jump_addr_o(ex_jump_addr_o),
        .int_assert_i(clint_int_assert_o),
        .int_addr_i(clint_int_addr_o),
        .div_ready_i(div_ready_o),
        .div_result_i(div_result_o),
        .div_busy_i(div_busy_o),
        .div_reg_waddr_i(div_reg_waddr_o),
        .div_start_o(ex_div_start_o),
        .div_dividend_o(ex_div_dividend_o),
        .div_divisor_o(ex_div_divisor_o),
        .div_op_o(ex_div_op_o),
        .div_reg_waddr_o(ex_div_reg_waddr_o),
        .csr_we_i(ie_csr_we_o),
        .csr_waddr_i(ie_csr_waddr_o),
        .csr_rdata_i(ie_csr_rdata_o),
        .csr_wdata_o(ex_csr_wdata_o),
        .csr_we_o(ex_csr_we_o),
        .csr_waddr_o(ex_csr_waddr_o),

        .reg1_tag_i(ie_reg1_tag_o),
        .reg2_tag_i(ie_reg2_tag_o),
        .bnb_check_valid_i(bnb_check_valid),
        .bnb_check_en_o(bnb_check_en),
        .seu_ready_i(seu_ready),
        .seu_result_i(seu_result),
        .is_security_inst_i(ie_is_security_inst),
        .tcu_result_i(tcu_result),
        .tcu_result_tag_i(tcu_result_tag),
        .tcu_illegal_op_i(tcu_illegal_op),
        .reg_tag_o(ex_tag_value_o),
        .tag_we_o(ex_tag_we_o),
        .tag_addr_o(ex_tag_addr_o),
        .safety_check_en_i(1'b0),

        .reg1_sec_level_i(ie_reg1_sec_level_o),
        .reg2_sec_level_i(ie_reg2_sec_level_o),
        .reg1_trust_i(ie_reg1_trust_o),
        .reg2_trust_i(ie_reg2_trust_o),
        .tcu_result_sec_level_i(tcu_result_sec_level),
        .tcu_result_trust_i(tcu_result_trust),
        .ext_tag_o(ex_ext_tag),
        .csr_mtvec_i(csr_clint_csr_mtvec)
    );


    div u_div(
        .clk(clk),
        .rst(rst),
        .dividend_i(ex_div_dividend_o),
        .divisor_i(ex_div_divisor_o),
        .start_i(ex_div_start_o),
        .op_i(ex_div_op_o),
        .reg_waddr_i(ex_div_reg_waddr_o),
        .result_o(div_result_o),
        .ready_o(div_ready_o),
        .busy_o(div_busy_o),
        .reg_waddr_o(div_reg_waddr_o)
    );


    clint u_clint(
        .clk(clk),
        .rst(rst),
        .int_flag_i(freeze ? `INT_NONE : if_int_flag_o),
        .inst_i(freeze ? `INST_NOP : id_inst_o),
        .inst_addr_i(id_inst_addr_o),
        .jump_flag_i(ex_jump_flag_o),
        .jump_addr_i(ex_jump_addr_o),
        .hold_flag_i(ctrl_hold_flag_o),
        .div_started_i(ex_div_start_o),
        .data_i(csr_clint_data_o),
        .csr_mtvec(csr_clint_csr_mtvec),
        .csr_mepc(csr_clint_csr_mepc),
        .csr_mstatus(csr_clint_csr_mstatus),
        .we_o(clint_we_o),
        .waddr_o(clint_waddr_o),
        .raddr_o(clint_raddr_o),
        .data_o(clint_data_o),
        .hold_flag_o(clint_hold_flag_o),
        .global_int_en_i(csr_global_int_en_o),
        .int_addr_o(clint_int_addr_o),
        .int_assert_o(clint_int_assert_o)
    );


    bnbcache u_bnbcache(
        .clk(clk),
        .rst(rst),
        .index_addr_i(id_reg1_raddr_o),
        .index_value_o(bnb_index),
        .index_valid_o(bnb_index_valid),
        .index_we_i(bnb_index_we),
        .index_addr_we_i(bnb_index_addr),
        .index_value_i(bnb_index_value),
        .lookup_addr_i(bnb_lookup_addr),
        .lookup_base_o(bnb_lookup_base),
        .lookup_bound_o(bnb_lookup_bound),
        .lookup_ptr_id_o(bnb_lookup_ptr_id),
        .lookup_valid_o(bnb_lookup_valid),
        .lookup_we_i(bnb_lookup_we),
        .lookup_addr_we_i(bnb_lookup_addr_we),
        .lookup_base_i(bnb_lookup_base_i),
        .lookup_bound_i(bnb_lookup_bound_i),
        .lookup_ptr_id_i(bnb_lookup_ptr_id_i),
        .stack_push_i(bnb_stack_push),
        .stack_pop_i(bnb_stack_pop),
        .stack_ptr_id_i(bnb_stack_ptr_id_i),
        .stack_ptr_id_o(bnb_stack_ptr_id_o),
        .check_addr_i(check_addr),
        .check_en_i(bnb_check_en),
        .check_valid_o(bnb_check_valid),
        .bnb_lookup_wt(bnb_lookup_wt),

        .alloc_req_i(bnb_lookup_alloc_req),
        .alloc_ptr_id_i(bnb_lookup_alloc_ptr_id),

        .alloc_addr_o(bnb_lookup_alloc_addr),
        .alloc_valid_o(bnb_lookup_alloc_valid),
        .exec_index_addr_i(ie_inst_o[19:15]),
        .exec_index_value_o(exec_index_value),
        .exec_index_valid_o(exec_index_valid),


        .ptr_freed_i(hat_ptr_freed),
        .ptr_gen_i(hat_ptr_gen),
        .ptr_query_en_i(hat_query_en),
        .ptr_valid_o(bnb_ptr_valid),
        .ptr_freed_o(bnb_ptr_freed),
        .ptr_gen_o(bnb_ptr_gen),
        .lookup_freed_o(bnb_lookup_freed_vec)
    );


    seu u_seu(
        .clk(clk),
        .rst(rst),
        .inst_i(ie_inst_o),
        .reg1_data_i(ie_reg1_rdata_o),
        .reg2_data_i(ie_reg2_rdata_o),
        .reg3_data_i(ie_reg3_rdata_o),
        .is_security_inst_i(ie_is_security_inst),
        .reg_we_o(seu_reg_we),
        .reg_waddr_o(seu_reg_waddr),
        .csr_plbr_i(csr_plbr),
        .csr_bnbsp_i(csr_bnbsp),
        .csr_we_o(seu_csr_we_o),
        .csr_waddr_o(seu_csr_waddr_o),
        .csr_wdata_o(seu_csr_wdata_o),

        .mem_we_o(seu_mem_we),
        .mem_addr_o(seu_mem_addr),
        .mem_wdata_o(seu_mem_wdata),
        .mem_req_o(seu_mem_req),
        .mem_rdata_i(reject ? 32'h0 : rib_ex_data_i),
        .hold_flag_o(seu_hold_flag),

        .bnb_index_we_o(seu_bnb_index_we_o),
        .bnb_index_addr_o(seu_bnb_index_addr_o),
        .bnb_index_value_o(seu_bnb_index_value_o),
        .bnb_lookup_we_o(seu_bnb_lookup_we_o),
        .bnb_lookup_addr_o(seu_bnb_lookup_addr_o),
        .bnb_lookup_addr_we_o(seu_bnb_lookup_addr_we_o),

        .bnb_lookup_base_o(seu_bnb_lookup_base_o),
        .bnb_lookup_bound_o(seu_bnb_lookup_bound_o),
        .bnb_lookup_ptr_id_o(seu_bnb_lookup_ptr_id_o),
        .bnb_stack_push_o(seu_bnb_stack_push_o),
        .bnb_stack_pop_o(seu_bnb_stack_pop_o),
        .bnb_stack_ptr_id_o(seu_bnb_stack_ptr_id_o),
        .bnb_stack_ptr_id_i(bnb_stack_ptr_id_o),

        .reg_tag_we_o(seu_reg_tag_we),
        .reg_tag_addr_o(seu_reg_tag_addr),
        .ext_tag_o(seu_ext_tag),


        .reg1_tag_i(ie_reg1_tag_o),
        .reg2_tag_i(ie_reg2_tag_o),
        .reg3_tag_i(ie_reg3_tag_o),

        .reg1_sec_level_i(ie_reg1_sec_level_o),
        .reg2_sec_level_i(ie_reg2_sec_level_o),
        .reg3_sec_level_i(ie_reg3_sec_level_o),
        .reg1_trust_i(ie_reg1_trust_o),
        .reg2_trust_i(ie_reg2_trust_o),
        .reg3_trust_i(ie_reg3_trust_o),

        .mem_tag_i(1'b0),

        .result_o(seu_result),
        .ready_o(seu_ready),
        .bnb_lookup_wt(seu_bnb_lookup_wt),

        .bnb_lookup_alloc_req_o(seu_bnb_lookup_alloc_req_o),
        .bnb_lookup_alloc_ptr_id_o(seu_bnb_lookup_alloc_ptr_id_o),

        .bnb_lookup_alloc_addr_i(bnb_lookup_alloc_addr),
        .bnb_lookup_alloc_valid_i(bnb_lookup_alloc_valid),

        .ldptr_start_o(ldptr_start),
        .ldptr_ready_i(ldptr_ready),
        .ldptr_result_i(ldptr_result),
        .ldptr_busy_i(ldptr_busy),

        .fnst_start_o(fnst_start),
        .fnst_ready_i(fnst_ready),
        .fnst_busy_i(fnst_busy),

        .fnld_start_o(fnld_start),
        .fnld_ready_i(fnld_ready),
        .fnld_busy_i(fnld_busy),
        .fnld_result_i(fnld_result),


        .ptr_freed_i(hat_ptr_freed),
        .ptr_valid_i(bnb_ptr_valid),


        .bnb_index_value_i(bnb_index),
        .bnb_lookup_ptr_id_i(bnb_lookup_ptr_id)

    );

    ldptr u_ldptr(
        .clk(clk),
        .rst(rst),


        .start_i(ldptr_start),
        .inst_i(ie_inst_o),
        .rs1_data_i(ie_reg1_rdata_o),
        .rd_addr_i(ie_reg_waddr_o),


        .mem_rdata_i(reject ? 32'h0 : rib_ex_data_i),
        .mem_addr_o(ldptr_mem_addr),
        .mem_req_o(ldptr_mem_req),
        .mem_we_o(ldptr_mem_we),


        .csr_plbr_i(csr_plbr),


        .bnb_index_we_o(ldptr_bnb_index_we),
        .bnb_index_addr_o(ldptr_bnb_index_addr),
        .bnb_index_value_o(ldptr_bnb_index_value),

        .bnb_lookup_we_o(ldptr_bnb_lookup_we),
        .bnb_lookup_addr_o(ldptr_bnb_lookup_addr),
        .bnb_lookup_addr_we_o(ldptr_bnb_lookup_addr_we),
        .bnb_lookup_base_o(ldptr_bnb_lookup_base),
        .bnb_lookup_bound_o(ldptr_bnb_lookup_bound),
        .bnb_lookup_ptr_id_o(ldptr_bnb_lookup_ptr_id),
        .bnb_lookup_wt(ldptr_bnb_lookup_wt),


        .bnb_lookup_alloc_req_o(ldptr_bnb_lookup_alloc_req),
        .bnb_lookup_alloc_ptr_id_o(ldptr_bnb_lookup_alloc_ptr_id),
        .bnb_lookup_alloc_addr_i(bnb_lookup_alloc_addr),
        .bnb_lookup_alloc_valid_i(bnb_lookup_alloc_valid),


        .reg_tag_we_o(ldptr_reg_tag_we),
        .reg_tag_addr_o(ldptr_reg_tag_addr),
        .ext_tag_o(ldptr_ext_tag),


        .result_o(ldptr_result),
        .ready_o(ldptr_ready),
        .busy_o(ldptr_busy),

        .reg_we_o(ldptr_reg_we),
        .reg_waddr_o(ldptr_reg_waddr),
        .reg_wdata_o(ldptr_reg_wdata)
    );
    fnst u_fnst(
        .clk(clk),
        .rst(rst),


        .start_i(fnst_start),
        .inst_i(ie_inst_o),
        .rs1_data_i(ie_reg1_rdata_o),
        .rs2_data_i(ie_reg2_rdata_o),
        .rs1_tag_i(ie_reg1_tag_o),


        .mem_rdata_i(reject ? 32'h0 : rib_ex_data_i),
        .mem_addr_o(fnst_mem_addr),
        .mem_wdata_o(fnst_mem_wdata),
        .mem_req_o(fnst_mem_req),
        .mem_we_o(fnst_mem_we),

        .mem_tag_we_o(fnst_mem_tag_we_o),
        .mem_tag_o(mem_tag_o),
        .rs1_tag_full_i(ie_ext_tag_o),


        .csr_bnbsp_i(csr_bnbsp),
        .csr_we_o(fnst_csr_we),
        .csr_waddr_o(fnst_csr_waddr),
        .csr_wdata_o(fnst_csr_wdata),


        .bnb_index_i(exec_index_value),
        .bnb_index_valid_i(exec_index_valid),
        .bnb_lookup_ptr_id_i(bnb_lookup_ptr_id),


        .bnb_stack_push_o(fnst_bnb_stack_push),
        .bnb_stack_ptr_id_o(fnst_bnb_stack_ptr_id),


        .ready_o(fnst_ready),
        .busy_o(fnst_busy)
    );
    fnld u_fnld(
        .clk(clk),
        .rst(rst),


        .start_i(fnld_start),
        .inst_i(ie_inst_o),
        .rs1_data_i(ie_reg1_rdata_o),
        .rd_addr_i(ie_reg_waddr_o),


        .mem_rdata_i(reject ? 32'h0 : rib_ex_data_i),
        .mem_addr_o(fnld_mem_addr),
        .mem_req_o(fnld_mem_req),
        .mem_we_o(fnld_mem_we),

        .mem_tag_i(rib_ex_tag_i),
        .mem_tag_we_o(fnld_mem_tag_we_o),


        .csr_bnbsp_i(csr_bnbsp),
        .csr_plbr_i(csr_plbr),
        .csr_we_o(fnld_csr_we),
        .csr_waddr_o(fnld_csr_waddr),
        .csr_wdata_o(fnld_csr_wdata),


        .bnb_index_we_o(fnld_bnb_index_we),
        .bnb_index_addr_o(fnld_bnb_index_addr),
        .bnb_index_value_o(fnld_bnb_index_value),

        .bnb_lookup_we_o(fnld_bnb_lookup_we),
        .bnb_lookup_addr_o(fnld_bnb_lookup_addr),
        .bnb_lookup_addr_we_o(fnld_bnb_lookup_addr_we),
        .bnb_lookup_base_o(fnld_bnb_lookup_base),
        .bnb_lookup_bound_o(fnld_bnb_lookup_bound),
        .bnb_lookup_ptr_id_o(fnld_bnb_lookup_ptr_id),
        .bnb_lookup_wt(fnld_bnb_lookup_wt),


        .bnb_lookup_alloc_req_o(fnld_bnb_lookup_alloc_req),
        .bnb_lookup_alloc_ptr_id_o(fnld_bnb_lookup_alloc_ptr_id),
        .bnb_lookup_alloc_addr_i(bnb_lookup_alloc_addr),
        .bnb_lookup_alloc_valid_i(bnb_lookup_alloc_valid),


        .reg_tag_we_o(fnld_reg_tag_we),
        .reg_tag_addr_o(fnld_reg_tag_addr),
        .ext_tag_o(fnld_ext_tag),
        .reg_we_o(fnld_reg_we),
        .reg_waddr_o(fnld_reg_waddr),
        .reg_wdata_o(fnld_reg_wdata),


        .result_o(fnld_result),
        .ready_o(fnld_ready),
        .busy_o(fnld_busy)
    );

    tcu u_tcu(

        .inst_i(ie_inst_o),
        .op1_i(ie_reg1_rdata_o),
        .op2_i(ie_reg2_rdata_o),
        .op1_tag_i(tcu_op1_tag),
        .op2_tag_i(tcu_op2_tag),
        .op1_sec_level_i(ie_reg1_sec_level_o),
        .op2_sec_level_i(ie_reg2_sec_level_o),
        .op1_trust_i(ie_reg1_trust_o),
        .op2_trust_i(ie_reg2_trust_o),

        .safety_check_en_i(safety_check_en),


        .ptr_freed_i(hat_ptr_freed),

        .result_o(tcu_result),
        .result_tag_o(tcu_result_tag),
        .result_sec_level_o(tcu_result_sec_level),
        .result_trust_o(tcu_result_trust),

        .illegal_op_o(tcu_illegal_op)
    );



// =========================================================================
// Table IV Full-CPU Integration (BASE_MODE vs SEHTAG with 256-entry HAT,
// Rev4 handler / DIRECT option, 8-entry LRU MetaCache, LDMeta, real stall
// counters, and optional mtvec hardware trap handler)
// =========================================================================
wire [4:0] source_reg = ie_inst_o[19:15];
wire [3:0] qtag;
`ifdef BASE_MODE
 assign hat_enable    = 1'b0;
 assign hat_operation = 3'b000;
 assign hat_addr      = 32'h0;
 assign hat_size      = 16'h0;
 assign hat_tag       = 4'h0;
 assign hat_query_en  = 1'b0;
 assign freeze        = 1'b0;
 assign reject        = 1'b0;
 assign lifecycle     = 1'b0;
 assign finish_op     = 1'b0;
 assign alloc_ex      = 1'b0;
 assign ldmeta_ex     = 1'b0;
 assign regobj_ex     = (ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==3'd4);
 assign regobj_illegal = 1'b0;
 assign tcu_op1_tag   = 1'b0;
 assign tcu_op2_tag   = 1'b0;
 assign tcu_fault     = 1'b0;
 assign hfailed       = 1'b0;
 assign hresult       = 32'h0;
 assign mc_base = 32'h0;
 wire mc_refill_done=1'b0; assign mc_stall      = 1'b0;
 assign mc_hit        = 1'b0;
 assign trap_take = 1'b0;
 assign trap_pc_target = 32'h0;
 reg  [31:0] non_sec_stall_cnt, fault_cnt_r, commit_ls_cnt, ldmeta_cnt;
 reg  [3:0]  last_fault_code;
 wire [31:0] mc_hit_cnt  = 32'h0;
 wire [31:0] mc_miss_cnt = 32'h0;
 wire [15:0] issued = 16'h0;
 wire        life   = 1'b0;
 wire        hat_q_found = 1'b0;
 wire [31:0] hat_q_base  = 32'h0;
 wire [15:0] hat_q_size  = 16'h0;
 wire [31:0] query_target = 32'h0;
 wire        free_ex      = 1'b0;
 wire        src_has_oid  = 1'b0;
 wire [9:0]  src_oid      = 10'd0;
 wire [9:0]  hat_last_slot;
 wire        is_ls  = (ie_inst_o[6:0]==7'h03 || ie_inst_o[6:0]==7'h23);
 always @(posedge clk) begin
   if (!rst) begin
     fault_o <= 0; fault_code_o <= 0; fault_pc_o <= 0; last_fault_code <= 0;
     sec_stall_cnt <= 0; non_sec_stall_cnt <= 0; fault_cnt_r <= 0;
     commit_ls_cnt <= 0; ldmeta_cnt <= 0;
   end else begin
     if (ex_jump_flag_o || rib_hold_flag_i) non_sec_stall_cnt <= non_sec_stall_cnt + 32'd1;
     if (is_ls) commit_ls_cnt <= commit_ls_cnt + 32'd1;
   end
 end
`else
 assign alloc_ex  = (ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==3'd1);
 wire   free_ex   = (ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==3'd2);
 assign ldmeta_ex = (ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==3'd3);
 assign regobj_ex = (ie_inst_o[6:0]==7'h0b && ie_inst_o[14:12]==3'd4);
 assign regobj_illegal = regobj_ex && safety_lock;
 assign lifecycle = alloc_ex || free_ex;

 reg        pending;
 wire       hdone, life;
 wire [15:0] issued;
 reg  [10:0] init_count;
 wire       ready = (init_count >= `HAT_ENTRIES);
 wire       start = rst && ready && lifecycle && !pending;
 assign     finish_op = lifecycle && pending && hdone;

 `ifdef DIRECT
 assign hat_enable    = start;
 assign hat_operation = alloc_ex ? `OP_HALLOC : `OP_HFREE;
 assign hat_addr      = free_ex  ? ie_reg1_rdata_o : 32'h0;
 assign hat_size      = alloc_ex ? ie_reg1_rdata_o[15:0] : 16'h0;
 assign hat_tag       = alloc_ex ? ie_reg2_rdata_o[3:0]  : 4'h0;
 assign hdone         = hat_valid || hat_error;
 assign hfailed       = hat_error;
 assign hresult       = hat_alloc_addr;
 `else
 memory_security_instruction_handler bridge(
   .clk(clk), .rst_n(rst),
   .instruction_i(ie_inst_o), .instruction_valid_i(start),
   .rs1_data_i(ie_reg1_rdata_o), .rs2_data_i(ie_reg2_rdata_o),
   .rs1_tag_i(4'h0), .rs2_tag_i(4'h0),
   .security_enable_o(hat_enable), .security_operation_o(hat_operation),
   .security_addr_o(hat_addr), .security_size_o(hat_size), .security_tag_o(hat_tag),
   .security_valid_i(hat_valid), .security_error_i(hat_error), .security_alloc_addr_i(hat_alloc_addr),
   .result_o(hresult), .result_valid_o(hdone), .exception_o(hfailed)
 );
 `endif

 // Per-register shadow metadata (origin, extent, generation snapshot, static/perm)
 reg [31:0] has_pid;
 reg [31:0] is_static;
 reg [31:0] perm_w;
 reg [15:0] version [0:31];
 reg [31:0] origin  [0:31];
 reg [16:0] extent  [0:31];
 reg [9:0]  slot_id [0:31];
 wire [9:0] hat_last_slot;
 wire       src_has_oid = has_pid[source_reg] && !is_static[source_reg];
 wire [9:0] src_oid     = slot_id[source_reg];

 wire [4:0]  source_reg2 = ie_inst_o[24:20];
 assign tcu_op1_tag = has_pid[source_reg];
 assign tcu_op2_tag = (ie_inst_o[6:0]==7'h33) ? has_pid[source_reg2] : 1'b0;
 assign tcu_fault   = safety_check_en && (ie_inst_o[6:0]==7'h33) && tcu_illegal_op;
 wire [15:0] snap        = version[source_reg];
 wire is_addi_op = (ie_inst_o[6:0]==7'h13 && ie_inst_o[14:12]==3'd0);
 wire is_add_op  = (ie_inst_o[6:0]==7'h33 && ie_inst_o[14:12]==3'd0 && ie_inst_o[31:25]==7'h00);
 wire is_sub_op  = (ie_inst_o[6:0]==7'h33 && ie_inst_o[14:12]==3'd0 && ie_inst_o[31:25]==7'h20);
 wire copy_from_rs1 = (is_addi_op && has_pid[source_reg]) ||
                      (is_add_op  && has_pid[source_reg] && !has_pid[source_reg2]) ||
                      (is_sub_op  && has_pid[source_reg] && !has_pid[source_reg2]);
 wire copy_from_rs2 = (is_add_op  && !has_pid[source_reg] && has_pid[source_reg2]);
 wire copy_pid      = copy_from_rs1 || copy_from_rs2;
 wire [4:0] copy_src = copy_from_rs2 ? source_reg2 : source_reg;

 // Real 8-entry LRU Hardware MetaCache
 wire        hat_q_found;
 wire [31:0] hat_q_base;
 wire [15:0] hat_q_size;
 wire        mc_refill_done, mc_freed, mc_life;
 wire [31:0]  mc_hit_cnt, mc_miss_cnt;
 wire [15:0] mc_size, mc_gen;

 wire is_load  = (ie_inst_o[6:0]==7'h03);
 wire is_store = (ie_inst_o[6:0]==7'h23);
 wire is_ls    = is_load || is_store;
 wire [1:0]  ls_wcode = ie_inst_o[13:12];
 wire [32:0] ls_width = (ls_wcode==2'b00) ? 33'd1 : (ls_wcode==2'b01) ? 33'd2 : 33'd4;
 wire        ls_misaligned = (ls_wcode==2'b01 && check_addr[0]!=1'b0) ||
                             (ls_wcode==2'b10 && check_addr[1:0]!=2'b00);
 wire [32:0] last_exclusive = {1'b0, check_addr} + ls_width;
 wire        bounds_ok = has_pid[source_reg] &&
                         (check_addr >= origin[source_reg]) &&
                         (last_exclusive <= ({1'b0, origin[source_reg]} + {16'd0, extent[source_reg]}));
 wire        perm_ok   = !is_store || perm_w[source_reg];

 // R15 Unified Protection: when CSR 0x803 bit0 (safety_check_en) == 1, ALL load/store are checked.
 wire checked_access = safety_check_en && is_ls;
 wire dyn_checked    = checked_access && has_pid[source_reg] && !is_static[source_reg] &&
                       !ls_misaligned && bounds_ok && perm_ok;
 wire [31:0] query_target = ldmeta_ex ? ie_reg1_rdata_o : check_addr;
 wire mc_access_en = (ldmeta_ex || dyn_checked) && ready;

 assign hat_query_en = ldmeta_ex || dyn_checked;

 metacache_t4 u_mc_t4 (
   .pid_ok(src_has_oid),.oid(src_oid),.snapshot(snap),.new_oid(hat_last_slot),.new_gen(issued),
   .new_size(ie_reg1_rdata_o[15:0]),.new_tag(ie_reg2_rdata_o[3:0]),
   .clk(clk), .rst(rst),
   .en_i(mc_access_en),
   .is_ldmeta_i(ldmeta_ex),
   .query_addr_i(query_target),
   .inv_en_i(finish_op && free_ex && !hfailed),
   .inv_addr_i(ie_reg1_rdata_o),
   .realloc_inv_en_i(finish_op && alloc_ex && !hfailed),
   .realloc_inv_addr_i(hresult),
   .tag_in(qtag),.hat_found_i(hat_q_found),
   .hat_base_i(hat_q_base),
   .hat_size_i(hat_q_size),
   .hat_gen_i(hat_ptr_gen),
   .hat_freed_i(hat_ptr_freed),
   .hat_life_i(life),
   .mc_hit_o(mc_hit),
   .mc_stall_o(stall14),
   .mc_refill_done_o(mc_refill_done),
   .mc_base_o(mc_base),
   .mc_size_o(mc_size),
   .mc_gen_o(mc_gen),
   .mc_freed_o(mc_freed),
   .mc_life_o(mc_life),
   .mc_hit_cnt_o(mc_hit_cnt),
   .mc_miss_cnt_o(mc_miss_cnt)
 );

 // Freeze pipeline during HAT lifecycle ops OR real 3-cycle MetaCache miss refill
 // Note: on LDMeta, also assert RIB_REQ via rib_ex_req_o (matching seu.v:272 LDBNB 2-cycle bus op)
 assign mc_stall=stall14 || (mc_access_en && !mc_hit && !qr14);
 assign freeze = (lifecycle && !finish_op) || mc_stall;

 // Effective bounds/permission/UAF/generation validation using real MetaCache + HAT state (Paper Eq. 9)
 wire        eff_freed = mc_hit ? mc_freed : hat_ptr_freed;
 wire        eff_life  = mc_hit ? mc_life  : life;
 wire [15:0] eff_gen   = mc_hit ? mc_gen   : hat_ptr_gen;
 wire        mismatch  = (snap != eff_gen);
 wire [3:0]  reason    = !has_pid[source_reg] ? `ERR_INVALID_PTR :
                         ls_misaligned        ? `ERR_MISALIGNED  :
                         !bounds_ok           ? `ERR_INVALID_PTR :
                         !perm_ok             ? `ERR_RO_WRITE    :
                         (!is_static[source_reg] && (eff_freed || !eff_life)) ? `ERR_USE_AFTER_FREE :
                         (!is_static[source_reg] && mismatch)                 ? `ERR_GEN_MISMATCH   :
                         4'h0;
 // Only reject once MetaCache refill (if any) has resolved!
 assign reject = checked_access && !mc_stall && (reason != 4'h0);

 // Optional hardware trap entry (mtvec) for bounds/UAF/double-free/locked-REGOBJ/TCU recovery
 `ifdef TRAP_HANDLER
 wire fault_now = reject || (finish_op && hfailed) || regobj_illegal || tcu_fault;
 assign trap_take = fault_now && (csr_mtvec_val != 32'h0);
 assign trap_pc_target = csr_mtvec_val;
 `else
 wire fault_now = reject || (finish_op && hfailed) || regobj_illegal || tcu_fault;
 assign trap_take = 1'b0;
 assign trap_pc_target = 32'h0;
 `endif

 // Real hardware stall & event counters (strictly separated security vs non-security!)
 reg [31:0] non_sec_stall_cnt, fault_cnt_r, commit_ls_cnt, ldmeta_cnt;
 reg [3:0]  last_fault_code;
 reg [1:0]  trap_flush_rem;
 integer jpid;
  // Shadow metadata for aligned SW/LW of metadata-bearing pointers across full 64 KiB SRAM (0x20000000..0x2000FFFF).
 reg [76:0] d3_meta[0:16383];
 reg [16383:0] d3_valid;
 wire [13:0] d3_idx = check_addr[15:2];
 wire [4:0]  d3_rs2 = ie_inst_o[24:20];
 wire        d3_mem = (check_addr[31:16]==16'h2000);
 wire        d3_word = (ie_inst_o[14:12]==3'b010) && (check_addr[1:0]==2'b00);
 always @(posedge clk) begin
   if(!rst) d3_valid <= 0;
   else if(!freeze && !reject && d3_mem && ie_inst_o[6:0]==7'h23) begin
     d3_valid[d3_idx] <= d3_word && has_pid[d3_rs2] && (d3_rs2!=5'd0);
     d3_meta[d3_idx]  <= {is_static[d3_rs2],perm_w[d3_rs2],version[d3_rs2],origin[d3_rs2],extent[d3_rs2],slot_id[d3_rs2]};
   end
 end
 wire d3_restore = d3_mem && d3_word && ie_inst_o[6:0]==7'h03 && d3_valid[d3_idx];

always @(posedge clk) begin
   if (!rst) begin
     pending <= 0; init_count <= 0;
     has_pid <= 0; is_static <= 0; perm_w <= 0;
     for (jpid = 0; jpid < 32; jpid = jpid + 1) begin
       version[jpid] <= 0; origin[jpid] <= 0; extent[jpid] <= 0; slot_id[jpid] <= 10'd0;
     end
     fault_o <= 0; fault_code_o <= 0; fault_pc_o <= 0; last_fault_code <= 0;
     sec_stall_cnt <= 0; non_sec_stall_cnt <= 0; fault_cnt_r <= 0;
     commit_ls_cnt <= 0; ldmeta_cnt <= 0; trap_flush_rem <= 0;
   end else begin
     if (!ready) init_count <= init_count + 9'd1;
     if (start) pending <= 1'b1;
     if (finish_op) pending <= 1'b0;

     if (final_reg_we && final_reg_waddr != 5'd0) begin
       if (trap_take) begin
         has_pid[final_reg_waddr]   <= 1'b0;
         is_static[final_reg_waddr] <= 1'b0;
         perm_w[final_reg_waddr]    <= 1'b0;
         version[final_reg_waddr]   <= 16'h0;
         origin[final_reg_waddr]    <= 32'h0;
         extent[final_reg_waddr]    <= 17'h0;
         slot_id[final_reg_waddr]   <= 10'd0;
       end else if (regobj_ex && !regobj_illegal) begin
         has_pid[final_reg_waddr]   <= 1'b1;
         is_static[final_reg_waddr] <= 1'b1;
         perm_w[final_reg_waddr]    <= ie_inst_o[25];
         version[final_reg_waddr]   <= 16'h0;
         origin[final_reg_waddr]    <= ie_reg1_rdata_o;
         extent[final_reg_waddr]    <= ie_reg2_rdata_o[16:0];
         slot_id[final_reg_waddr]   <= 10'd0;
       end else if (alloc_ex && finish_op && !hfailed) begin
         has_pid[final_reg_waddr]   <= 1'b1;
         is_static[final_reg_waddr] <= 1'b0;
         perm_w[final_reg_waddr]    <= 1'b1;
         version[final_reg_waddr]   <= issued;
         origin[final_reg_waddr]    <= hresult;
         extent[final_reg_waddr]    <= {1'b0, ie_reg1_rdata_o[15:0]};
         slot_id[final_reg_waddr]   <= hat_last_slot;
       end else if (ldmeta_ex && !mc_stall) begin
         has_pid[final_reg_waddr]   <= hat_q_found || mc_hit;
         is_static[final_reg_waddr] <= 1'b0;
         perm_w[final_reg_waddr]    <= 1'b1;
         version[final_reg_waddr]   <= mc_gen;
         origin[final_reg_waddr]    <= mc_base;
         extent[final_reg_waddr]    <= {1'b0, mc_size};
         slot_id[final_reg_waddr]   <= src_oid;
       end else if (d3_restore) begin
         {is_static[final_reg_waddr],perm_w[final_reg_waddr],version[final_reg_waddr],origin[final_reg_waddr],extent[final_reg_waddr],slot_id[final_reg_waddr]} <= d3_meta[d3_idx];
         has_pid[final_reg_waddr] <= 1'b1;
       end else if (copy_pid) begin
         has_pid[final_reg_waddr]   <= 1'b1;
         is_static[final_reg_waddr] <= is_static[copy_src];
         perm_w[final_reg_waddr]    <= perm_w[copy_src];
         version[final_reg_waddr]   <= version[copy_src];
         origin[final_reg_waddr]    <= origin[copy_src];
         extent[final_reg_waddr]    <= extent[copy_src];
         slot_id[final_reg_waddr]   <= slot_id[copy_src];
       end else begin
         has_pid[final_reg_waddr]   <= 1'b0;
         is_static[final_reg_waddr] <= 1'b0;
         perm_w[final_reg_waddr]    <= 1'b0;
         version[final_reg_waddr]   <= 16'h0;
         origin[final_reg_waddr]    <= 32'h0;
         extent[final_reg_waddr]    <= 17'h0;
         slot_id[final_reg_waddr]   <= 10'd0;
       end
     end

     fault_o <= fault_now;
     fault_code_o <= reject ? reason : (finish_op && hfailed) ? hat_error_type : (regobj_illegal || tcu_fault) ? `ERR_INVALID_OP : 4'h0;
     if (fault_now) begin
       fault_pc_o      <= ie_inst_addr_o;
       fault_cnt_r     <= fault_cnt_r + 32'd1;
       last_fault_code <= reject ? reason : (finish_op && hfailed) ? hat_error_type : (regobj_illegal || tcu_fault) ? `ERR_INVALID_OP : 4'h0;
     end

     // Security pipeline stall counter: counts EVERY real frozen cycle (HAT FSM / MetaCache refill)
     // plus 2 pipeline flush cycles on hardware trap entry (if TRAP_HANDLER enabled)
     if (freeze) begin
       sec_stall_cnt <= sec_stall_cnt + 32'd1;
     end else if (trap_take) begin
       sec_stall_cnt <= sec_stall_cnt + 32'd1;
       trap_flush_rem <= 2'd2;
     end else if (trap_flush_rem != 2'd0) begin
       sec_stall_cnt <= sec_stall_cnt + 32'd1;
       trap_flush_rem <= trap_flush_rem - 2'd1;
     end else if (ex_jump_flag_o || rib_hold_flag_i) begin
       non_sec_stall_cnt <= non_sec_stall_cnt + 32'd1;
     end

     if (is_ls && !freeze && !reject) commit_ls_cnt <= commit_ls_cnt + 32'd1;
     if (ldmeta_ex && !freeze) ldmeta_cnt <= ldmeta_cnt + 32'd1;
   end
 end
`endif

    mcu_memory_security u_hat(.q_ok(qr14),.ahead(id_reg1_rdata_o+((id_inst_o[6:0]==7'h23)?{{20{id_inst_o[31]}},id_inst_o[31:25],id_inst_o[11:7]}:{{20{id_inst_o[31]}},id_inst_o[31:20]})),
        .issued(issued), .life(life),
        .qtag(qtag),.hat_q_found_o(hat_q_found), .hat_q_base_o(hat_q_base), .hat_q_size_o(hat_q_size),
        .oid_valid_i(free_ex && src_has_oid), .oid_i(src_oid),
        .ptr_query_oid_en_i(src_has_oid), .ptr_query_oid_i(src_oid),
        .last_slot_o(hat_last_slot),
        .clk(clk),
        .rst_n(rst),

        .enable_i(hat_enable),
        .operation_i(hat_operation),
        .addr_i(hat_addr),
        .size_i(hat_size),
        .tag_i(hat_tag),
        .stack_ptr_i(32'h0),

        .alloc_addr_o(hat_alloc_addr),
        .valid_o(hat_valid),
        .error_o(hat_error),
        .error_type_o(hat_error_type),
        .stack_overflow_o(),


        .ptr_freed_o(hat_ptr_freed),
        .ptr_gen_o(hat_ptr_gen),
        .ptr_query_addr_i(query_target),
        .ptr_query_en_i(hat_query_en)
    );



 reg [31:0] d3_fill;
 always @(posedge clk) if(!rst)d3_fill<=0;else if(mc_refill_done)d3_fill<=d3_fill+1;
 
 wire [11:0] d3_addr=id_csr_raddr_o[11:0];
 assign d3_data=d3_addr==12'hb00 ? u_csr_reg.cycle[31:0] :
 d3_addr==12'hb80 ? u_csr_reg.cycle[63:32] :
 
 d3_addr==12'h7c0 ? mc_hit_cnt : d3_addr==12'h7c1 ? mc_miss_cnt :
 d3_addr==12'h7c2 ? d3_fill : d3_addr==12'h7c3 ? sec_stall_cnt :
 d3_addr==12'h7c4 ? fault_cnt_r :
 d3_addr==12'h7c5 ? u_hat.u_hat_par.live_count :
 d3_addr==12'h7c6 ? u_hat.u_hat_par.quarantine_count :
 d3_addr==12'h7c7 ? {28'h0, last_fault_code} :
 
 (d3_addr[11:4]==8'h7c || d3_addr==12'hb02 || d3_addr==12'hb82) ? 0 : csr_data_o;
endmodule


