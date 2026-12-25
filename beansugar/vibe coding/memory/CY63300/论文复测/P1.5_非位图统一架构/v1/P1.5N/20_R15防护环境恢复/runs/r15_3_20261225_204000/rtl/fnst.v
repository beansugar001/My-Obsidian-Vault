`include "defines.v"


module fnst(
    input wire clk,
    input wire rst,


    input wire start_i,
    input wire[`InstBus] inst_i,
    input wire[`RegBus] rs1_data_i,
    input wire[`RegBus] rs2_data_i,
    input wire rs1_tag_i,


    input wire[`RegBus] mem_rdata_i,
    output reg[`MemAddrBus] mem_addr_o,
    output reg[`RegBus] mem_wdata_o,
    output reg mem_req_o,
    output reg mem_we_o,


    output reg mem_tag_we_o,
    output reg[`ExtTagBus] mem_tag_o,
    input wire[`ExtTagBus] rs1_tag_full_i,


    input wire[`RegBus] csr_bnbsp_i,
    output reg csr_we_o,
    output reg[`MemAddrBus] csr_waddr_o,
    output reg[`RegBus] csr_wdata_o,


    input wire[2:0] bnb_index_i,
    input wire bnb_index_valid_i,
    input wire[`RegBus] bnb_lookup_ptr_id_i,


    output reg bnb_stack_push_o,
    output reg[`RegBus] bnb_stack_ptr_id_o,


    output reg ready_o,
    output reg busy_o
);
    localparam RAM_BASE_ADDR = 32'h10000000;

    localparam FNST_IDLE = 3'b001;
    localparam FNST_STORE_DATA = 3'b010;
    localparam FNST_UPDATE_BNBSP = 3'b100;
    localparam FNST_WAIT_STACK = 3'b101;

    reg[2:0] fnst_state;
    reg[`RegBus] saved_rs1_data;
    reg[`RegBus] saved_rs2_data;
    reg[`ExtTagBus] saved_rs1_tag_full;
    reg[`RegBus] saved_imm;
    reg saved_rs1_tag;
    reg[`RegBus] target_addr;
    reg store_completed;
    reg[`RegBus] saved_ptr_id;
    reg mem_write_completed;

    wire[`RegBus] imm =  {{20{inst_i[31]}}, inst_i[31:25], inst_i[11:7]};


    always @(posedge clk) begin
        if (rst == `RstEnable) begin

            fnst_state <= FNST_IDLE;
            saved_rs1_data <= `ZeroWord;
            saved_rs1_tag_full <= 4'h0;
            saved_rs2_data <= `ZeroWord;
            saved_imm <= `ZeroWord;
            saved_rs1_tag <= `TagDisable;
            target_addr <= `ZeroWord;
            store_completed <= 1'b0;
            mem_write_completed <= 1'b0;
            mem_tag_we_o <= 1'b0;
            saved_ptr_id <= `ZeroWord;
            ready_o <= `False;
            busy_o <= `False;
            mem_addr_o <= `ZeroWord;
            mem_wdata_o <= `ZeroWord;
            mem_req_o <= `RIB_NREQ;
            mem_we_o <= `WriteDisable;
            csr_we_o <= `WriteDisable;
            csr_waddr_o <= `ZeroWord;
            csr_wdata_o <= `ZeroWord;
            bnb_stack_push_o <= `False;
            bnb_stack_ptr_id_o <= `ZeroWord;
        end else begin
            case (fnst_state)
                FNST_IDLE: begin
                    if (start_i == `True) begin
                        mem_write_completed <= 1'b0;

                        saved_rs1_data <= rs1_data_i;
                        saved_rs2_data <= rs2_data_i;
                        saved_rs1_tag_full <= rs1_tag_full_i;
                        saved_imm <= imm;
                        saved_rs1_tag <= rs1_tag_i;
                        target_addr <= RAM_BASE_ADDR | (rs2_data_i + imm);


                        if (rs1_tag_i == `TagEnable && bnb_index_valid_i) begin
                            saved_ptr_id <= bnb_lookup_ptr_id_i;
                        end else begin
                            saved_ptr_id <= `ZeroWord;
                        end


                        fnst_state <= FNST_STORE_DATA;
                        busy_o <= `True;
                        ready_o <= `False;
                        store_completed <= 1'b0;

                    end else begin
                        busy_o <= `False;
                        ready_o <= `False;
                        csr_we_o <= `WriteDisable;
                        bnb_stack_push_o <= `False;
                    end
                end

                FNST_STORE_DATA: begin
                    if (!store_completed) begin

                        mem_addr_o <= target_addr;
                        mem_wdata_o <= saved_rs1_data;
                        mem_req_o <= `RIB_REQ;
                        mem_we_o <= `WriteEnable;
                        store_completed <= 1'b1;

                        mem_tag_we_o <= `WriteEnable;
                        mem_tag_o <= saved_rs1_tag_full;

                    end else begin

                        mem_req_o <= `RIB_NREQ;
                        mem_we_o <= `WriteDisable;
                        mem_tag_we_o <= `WriteDisable;


                        if (saved_rs1_tag == `TagEnable && saved_ptr_id != `ZeroWord) begin
                            fnst_state <= FNST_UPDATE_BNBSP;
                        end else begin

                            fnst_state <= FNST_IDLE;
                            ready_o <= `True;
                            busy_o <= `False;
                        end
                    end
                end

                FNST_UPDATE_BNBSP: begin
                    if (!mem_write_completed) begin

                        mem_addr_o <= RAM_BASE_ADDR |(csr_bnbsp_i - 4);
                        mem_wdata_o <= saved_ptr_id;
                        mem_req_o <= `RIB_REQ;
                        mem_we_o <= `WriteEnable;
                        mem_write_completed <= 1'b1;
                    end else begin

                        mem_req_o <= `RIB_NREQ;
                        mem_we_o <= `WriteDisable;


                        csr_we_o <= `WriteEnable;
                        csr_waddr_o <= {20'h0, `CSR_BNBSP};
                        csr_wdata_o <= csr_bnbsp_i - 4;


                        bnb_stack_push_o <= `True;
                        bnb_stack_ptr_id_o <= saved_ptr_id;

                        fnst_state <= FNST_WAIT_STACK;

                    end
                end
                    FNST_WAIT_STACK: begin

                    bnb_stack_push_o <= `False;


                    fnst_state <= FNST_IDLE;
                    ready_o <= `True;
                    busy_o <= `False;
                end

                                default: begin
                                    fnst_state <= FNST_IDLE;
                                end
                            endcase
                        end
                    end

endmodule
