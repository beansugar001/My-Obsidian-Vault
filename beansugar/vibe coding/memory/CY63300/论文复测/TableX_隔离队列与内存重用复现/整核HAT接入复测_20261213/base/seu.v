`include "defines.v"

module seu(
    input wire clk,
    input wire rst,


    input wire[`InstBus] inst_i,
    input wire[`RegBus] reg1_data_i,
    input wire[`RegBus] reg2_data_i,
    input wire[`RegBus] reg3_data_i,


    input wire reg1_tag_i,
    input wire reg2_tag_i,
    input wire reg3_tag_i,

    input wire[`SEC_LEVEL_BUS] reg1_sec_level_i,
    input wire[`SEC_LEVEL_BUS] reg2_sec_level_i,
    input wire[`SEC_LEVEL_BUS] reg3_sec_level_i,
    input wire reg1_trust_i,
    input wire reg2_trust_i,
    input wire reg3_trust_i,


    input wire[`RegBus] csr_plbr_i,
    input wire[`RegBus] csr_bnbsp_i,
    output reg csr_we_o,
    output reg[`MemAddrBus] csr_waddr_o,
    output reg[`RegBus] csr_wdata_o,


    output reg mem_we_o,
    output reg[`MemAddrBus] mem_addr_o,
    output reg[`RegBus] mem_wdata_o,
    output reg mem_req_o,
    input wire[`RegBus] mem_rdata_i,

    input wire is_security_inst_i,


    output reg hold_flag_o,


    output reg bnb_index_we_o,
    output reg[4:0] bnb_index_addr_o,
    output reg[2:0] bnb_index_value_o,

    output reg bnb_lookup_we_o,
    output reg[2:0] bnb_lookup_addr_o,
    output reg[2:0] bnb_lookup_addr_we_o,

    output reg[`RegBus] bnb_lookup_base_o,
    output reg[`RegBus] bnb_lookup_bound_o,
    output reg[`RegBus] bnb_lookup_ptr_id_o,


    input wire[2:0] bnb_index_value_i,
    input wire[`RegBus] bnb_lookup_ptr_id_i,

    output reg bnb_stack_push_o,
    output reg bnb_stack_pop_o,
    output reg[`RegBus] bnb_stack_ptr_id_o,
    input wire[`RegBus] bnb_stack_ptr_id_i,


    output reg reg_tag_we_o,
    output reg[`RegAddrBus] reg_tag_addr_o,

    output reg[`ExtTagBus] ext_tag_o,


    output reg reg_we_o,
    output reg[`RegAddrBus] reg_waddr_o,


    input wire mem_tag_i,


    output reg[`RegBus] result_o,
    output reg ready_o,
    output reg bnb_lookup_wt,

    output reg bnb_lookup_alloc_req_o,
    output reg[`RegBus] bnb_lookup_alloc_ptr_id_o,
    input wire[2:0] bnb_lookup_alloc_addr_i,
    input wire bnb_lookup_alloc_valid_i,

    output reg fnst_start_o,
    input wire fnst_ready_i,
    input wire fnst_busy_i,


    output reg ldptr_start_o,
    input wire ldptr_ready_i,
    input wire[`RegBus] ldptr_result_i,
    input wire ldptr_busy_i,

    output reg fnld_start_o,
    input wire fnld_ready_i,
    input wire[`RegBus] fnld_result_i,
    input wire fnld_busy_i,


    input wire ptr_freed_i,
    input wire ptr_valid_i

);


    wire[6:0] opcode = inst_i[6:0];
    wire[2:0] funct3 = inst_i[14:12];
    wire[6:0] funct7 = inst_i[31:25];
    wire[4:0] rd = inst_i[11:7];
    wire[4:0] rs1 = inst_i[19:15];
    wire[4:0] rs2 = inst_i[24:20];
    wire[4:0] rs3 = inst_i[31:27];


    always @ (*) begin

        csr_we_o = `WriteDisable;
        csr_waddr_o = `ZeroWord;
        csr_wdata_o = `ZeroWord;
        mem_we_o = `WriteDisable;
        mem_addr_o = `ZeroWord;
        mem_wdata_o = `ZeroWord;
        mem_req_o = `RIB_NREQ;
        bnb_index_we_o = `WriteDisable;
        bnb_index_addr_o = 5'h0;
        bnb_index_value_o = 3'h0;
        bnb_lookup_we_o = `WriteDisable;
        bnb_lookup_addr_o = 3'h0;
        bnb_lookup_addr_we_o = 3'h0;
        bnb_lookup_base_o = `ZeroWord;
        bnb_lookup_bound_o = `ZeroWord;
        bnb_lookup_ptr_id_o = `ZeroWord;
        bnb_stack_push_o = `False;
        bnb_stack_pop_o = `False;
        bnb_stack_ptr_id_o = `ZeroWord;
        bnb_lookup_wt = 1'b0;
        reg_we_o = `WriteDisable;
        reg_waddr_o = `ZeroReg;
        reg_tag_we_o = `WriteDisable;
        reg_tag_addr_o = `ZeroReg;
        ext_tag_o = 4'h0;
        result_o = `ZeroWord;
        ready_o = `False;
        hold_flag_o = `HoldDisable;
        bnb_lookup_alloc_req_o = `False;
        bnb_lookup_alloc_ptr_id_o = `ZeroWord;
        ldptr_start_o = `False;
        fnst_start_o = `False;
        fnld_start_o = `False;
        if (is_security_inst_i  == `True) begin
            case (opcode)

                `INST_SETSL: begin
                    ready_o = `True;
                    reg_we_o = `WriteDisable;
                    reg_waddr_o = rd;
                    reg_tag_we_o = `WriteEnable;
                    reg_tag_addr_o = rd;


                    ext_tag_o = {
                        reg1_tag_i,
                        inst_i[21:20],
                        reg1_trust_i
                    };
                end


                `INST_SETRUST: begin
                    ready_o = `True;
                    reg_we_o = `WriteDisable;
                    reg_waddr_o = rd;
                    reg_tag_we_o = `WriteEnable;
                    reg_tag_addr_o = rd;


                    ext_tag_o = {
                        reg1_tag_i,
                        reg1_sec_level_i,
                        inst_i[20]
                    };
                end

                `INST_WRTAG: begin
                    ready_o = `True;

                    reg_we_o = `WriteDisable;
                    reg_waddr_o = rd;
                    reg_tag_we_o = `WriteEnable;
                    reg_tag_addr_o = rd;
                    ext_tag_o = {
                        inst_i[20],
                        reg1_sec_level_i,
                        reg1_trust_i
                    };


                    if (inst_i[20] == 1'b0) begin

                        bnb_index_we_o = `WriteEnable;
                        bnb_index_addr_o = rd;
                        bnb_index_value_o = 3'h0;
                    end


                    if (inst_i[20] == 1'b1 && ptr_valid_i == 1'b0) begin

                        reg_tag_we_o = `WriteDisable;
                        ext_tag_o = 4'h0;
                    end
                end

                `INST_WRSPREG: begin
                    ready_o = `True;

                    csr_we_o = `WriteEnable;
                    if (inst_i[20] == 1'b1) begin

                        csr_waddr_o = {20'h0, `CSR_BNBSP};
                    end else begin

                        csr_waddr_o = {20'h0, `CSR_PLBR};
                    end
                    csr_wdata_o = reg1_data_i;

                end

                `INST_RDSPREG: begin


                                reg_we_o = `WriteEnable;
                reg_waddr_o = rd;
                    if (inst_i[20] == 1'b1) begin

                        result_o = csr_bnbsp_i;
                    end else begin

                        result_o = csr_plbr_i;
                    end

                    ready_o = `True;


                    reg_tag_we_o = `WriteDisable;

                end

                `INST_WRPLM: begin
                    mem_we_o  = `WriteEnable;

                    if (inst_i[30] == 1'b0) begin
                        mem_addr_o  = `PLM_BASE_ADDR | `PLM_BASE_OFFSET(reg1_data_i);

                    end else begin
                        mem_addr_o  = `PLM_BASE_ADDR | `PLM_BOUND_OFFSET(reg1_data_i);
                    end
                    mem_wdata_o  = reg2_data_i;
                    mem_req_o = `RIB_REQ;

                    ready_o = `True;

                end


                `INST_LDBNB: begin

                    mem_req_o = `RIB_REQ;
                    mem_we_o = `WriteDisable;
                    ready_o = `False;
                    hold_flag_o = `HoldEnable;


                    bnb_lookup_alloc_req_o = `True;
                    bnb_lookup_alloc_ptr_id_o = reg1_data_i;

                    if (bnb_lookup_alloc_valid_i == `True) begin

                        bnb_lookup_we_o = `WriteEnable;
                        bnb_lookup_addr_o = bnb_lookup_alloc_addr_i;
                        bnb_lookup_addr_we_o = bnb_lookup_alloc_addr_i;


                        if (inst_i[30] == 1'b0) begin

                            mem_addr_o = `PLM_BASE_ADDR | `PLM_BASE_OFFSET(reg1_data_i);

                            bnb_lookup_wt = 0;
                            bnb_lookup_base_o = mem_rdata_i;
                            bnb_lookup_ptr_id_o = reg1_data_i;


                            bnb_index_we_o = `WriteEnable;
                            bnb_index_addr_o = rd;
                            bnb_index_value_o = bnb_lookup_alloc_addr_i;

                        end else begin

                            mem_addr_o = `PLM_BASE_ADDR | `PLM_BOUND_OFFSET(reg1_data_i);

                            bnb_lookup_wt = 1;
                            bnb_lookup_bound_o = mem_rdata_i;
                            bnb_lookup_ptr_id_o = reg1_data_i;
                        end


                        ready_o = `True;
                        hold_flag_o = `HoldDisable;
                    end else begin
                        ready_o = `True;
                        hold_flag_o = `HoldDisable;
                    end
                end

                `INST_LDPTR: begin

                    if (ptr_freed_i == 1'b1 || ptr_valid_i == 1'b0) begin

                        ready_o = `True;
                        hold_flag_o = `HoldDisable;
                        result_o = `ZeroWord;
                        ldptr_start_o = `False;
                    end else begin

                        ldptr_start_o = `True;

                        if (ldptr_ready_i) begin

                            ready_o = `True;
                            hold_flag_o = `HoldDisable;
                        end else begin

                            ready_o = `False;
                            hold_flag_o = `HoldEnable;
                        end
                    end


                    mem_we_o = `WriteDisable;
                    mem_req_o = `RIB_NREQ;
                    reg_tag_we_o = `WriteDisable;

                end

                `INST_FNST: begin

                    fnst_start_o = `True;

                    if (fnst_ready_i) begin

                        ready_o = `True;
                        hold_flag_o = `HoldDisable;
                    end else begin

                        ready_o = `False;
                        hold_flag_o = `HoldEnable;
                    end


                    mem_we_o = `WriteDisable;
                    mem_addr_o = `ZeroWord;
                    mem_wdata_o = `ZeroWord;
                    mem_req_o = `RIB_NREQ;

                    bnb_index_we_o = `WriteDisable;
                    bnb_lookup_we_o = `WriteDisable;
                    bnb_lookup_alloc_req_o = `False;

                    reg_tag_we_o = `WriteDisable;

                end

                `INST_FNLD: begin

                    fnld_start_o = `True;

                    if (fnld_ready_i) begin

                        ready_o = `True;
                        hold_flag_o = `HoldDisable;
                    end else begin

                        ready_o = `False;
                        hold_flag_o = `HoldEnable;
                    end


                    mem_we_o = `WriteDisable;
                    mem_addr_o = `ZeroWord;
                    mem_wdata_o = `ZeroWord;
                    mem_req_o = `RIB_NREQ;

                    bnb_index_we_o = `WriteDisable;
                    bnb_lookup_we_o = `WriteDisable;
                    bnb_lookup_alloc_req_o = `False;

                    reg_tag_we_o = `WriteDisable;

                end

                default: begin

                end
            endcase
        end
    end

endmodule
