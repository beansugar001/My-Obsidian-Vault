`include "defines.v"


module ldptr(

    input wire clk,
    input wire rst,


    input wire start_i,
    input wire[`InstBus] inst_i,
    input wire[`RegBus] rs1_data_i,
    input wire[`RegAddrBus] rd_addr_i,


    input wire[`RegBus] mem_rdata_i,
    output reg[`MemAddrBus] mem_addr_o,
    output reg mem_req_o,
    output reg mem_we_o,


    input wire[`RegBus] csr_plbr_i,


    output reg bnb_index_we_o,
    output reg[4:0] bnb_index_addr_o,
    output reg[2:0] bnb_index_value_o,

    output reg bnb_lookup_we_o,
    output reg[2:0] bnb_lookup_addr_o,
    output reg[2:0] bnb_lookup_addr_we_o,
    output reg[`RegBus] bnb_lookup_base_o,
    output reg[`RegBus] bnb_lookup_bound_o,
    output reg[`RegBus] bnb_lookup_ptr_id_o,
    output reg bnb_lookup_wt,


    output reg bnb_lookup_alloc_req_o,
    output reg[`RegBus] bnb_lookup_alloc_ptr_id_o,
    input wire[2:0] bnb_lookup_alloc_addr_i,
    input wire bnb_lookup_alloc_valid_i,


    output reg reg_tag_we_o,
    output reg[`RegAddrBus] reg_tag_addr_o,
    output reg[`ExtTagBus] ext_tag_o,


    output reg reg_we_o,
    output reg[`RegAddrBus] reg_waddr_o,
    output reg[`RegBus] reg_wdata_o,


    output reg[`RegBus] result_o,
    output reg ready_o,
    output reg busy_o
);

    localparam RAM_BASE_ADDR = 32'h10000000;


    localparam LDPTR_IDLE = 4'b0001;
    localparam LDPTR_READ_PTR = 4'b0010;
    localparam LDPTR_WAIT_PTR = 4'b0011;
    localparam LDPTR_READ_ID = 4'b0100;
    localparam LDPTR_WAIT_ID = 4'b0101;
    localparam LDPTR_ALLOC_ENTRY = 4'b0110;
    localparam LDPTR_READ_BASE = 4'b0111;
    localparam LDPTR_WAIT_BASE = 4'b1000;
    localparam LDPTR_READ_BOUND = 4'b1001;
    localparam LDPTR_WAIT_BOUND = 4'b1010;
    localparam LDPTR_SET_BASE = 4'b1011;
    localparam LDPTR_SET_BOUND = 4'b1100;
    localparam LDPTR_FINISH = 4'b1101;

    reg[3:0] ldptr_state;
    reg[`RegBus] ptr_value;
    reg[`RegBus] ptr_id;
    reg[2:0] entry_addr;
    reg[`RegBus] ptr_base;
    reg[`RegBus] ptr_bound;
    reg[`RegAddrBus] saved_rd;
    reg[`RegBus] saved_reg1_data;
    reg[`RegBus] saved_imm;
    reg mem_req_sent;


    always @(posedge clk) begin
        if (rst == `RstEnable) begin

            ldptr_state <= LDPTR_IDLE;
            ptr_id <= `ZeroWord;
            entry_addr <= 3'h0;
            ptr_base <= `ZeroWord;
            ptr_bound <= `ZeroWord;
            saved_rd <= `ZeroReg;
            saved_reg1_data <= `ZeroWord;
            saved_imm <= 32'h0;
            ready_o <= `False;
            busy_o <= `False;
            mem_addr_o <= `ZeroWord;
            mem_req_o <= `RIB_NREQ;
            mem_we_o <= `WriteDisable;
            mem_req_sent <= 1'b0;
            bnb_index_we_o <= `WriteDisable;
            bnb_index_addr_o <= 5'h0;
            bnb_index_value_o <= 3'h0;
            bnb_lookup_we_o <= `WriteDisable;
            bnb_lookup_addr_o <= 3'h0;
            bnb_lookup_addr_we_o <= 3'h0;
            bnb_lookup_base_o <= `ZeroWord;
            bnb_lookup_bound_o <= `ZeroWord;
            bnb_lookup_ptr_id_o <= `ZeroWord;
            bnb_lookup_wt <= 1'b0;
            bnb_lookup_alloc_req_o <= `False;
            bnb_lookup_alloc_ptr_id_o <= `ZeroWord;
            reg_tag_we_o <= `WriteDisable;
            reg_tag_addr_o <= `ZeroReg;
            ext_tag_o <= 4'b0;
            result_o <= `ZeroWord;
            reg_we_o <= `WriteDisable;
            reg_waddr_o <= `ZeroReg;
            reg_wdata_o <= `ZeroWord;
        end else begin
            case (ldptr_state)
            LDPTR_IDLE: begin
                if (start_i == `True) begin

                    saved_reg1_data <= rs1_data_i;
                    saved_imm <= {{20{inst_i[31]}}, inst_i[31:20]};
                    saved_rd <= rd_addr_i;
                    ldptr_state <= LDPTR_READ_PTR;
                    busy_o <= `True;
                    ready_o <= `False;

                    bnb_index_we_o <= `WriteDisable;
                    bnb_lookup_we_o <= `WriteDisable;
                    reg_tag_we_o <= `WriteDisable;
                    bnb_lookup_alloc_req_o <= `False;
                    mem_req_sent <= 1'b0;
                end else begin
                    busy_o <= `False;
                    ready_o <= `False;
                end
            end

            LDPTR_READ_PTR: begin

                if (!mem_req_sent) begin
                    mem_addr_o <= RAM_BASE_ADDR | (saved_reg1_data + saved_imm);
                    mem_req_o <= `RIB_REQ;
                    mem_req_sent <= 1'b1;
                    mem_we_o <= `WriteDisable;
                end else begin

                    mem_req_o <= `RIB_NREQ;
                end
                ldptr_state <= LDPTR_WAIT_PTR;
            end

            LDPTR_WAIT_PTR: begin

                ptr_value <= mem_rdata_i;
                mem_req_sent <= 1'b0;
                ldptr_state <= LDPTR_READ_ID;
            end

            LDPTR_READ_ID: begin

                if (!mem_req_sent) begin
                    mem_addr_o <= RAM_BASE_ADDR | (saved_reg1_data + saved_imm + 4);
                    mem_req_o <= `RIB_REQ;
                    mem_req_sent <= 1'b1;
                    mem_we_o <= `WriteDisable;
                end else begin

                    mem_req_o <= `RIB_NREQ;
                end
                ldptr_state <= LDPTR_WAIT_ID;
            end

            LDPTR_WAIT_ID: begin

                ptr_id <= mem_rdata_i;
                mem_req_sent <= 1'b0;
                ldptr_state <= LDPTR_ALLOC_ENTRY;
            end

            LDPTR_ALLOC_ENTRY: begin

                bnb_lookup_alloc_req_o <= `True;
                bnb_lookup_alloc_ptr_id_o <= ptr_id;

                if (bnb_lookup_alloc_valid_i == `True) begin

                    entry_addr <= bnb_lookup_alloc_addr_i;
                end
                ldptr_state <= LDPTR_READ_BASE;
            end

            LDPTR_READ_BASE: begin

                bnb_lookup_alloc_req_o <= `False;

                mem_addr_o <= csr_plbr_i + (ptr_id << 3);
                mem_req_o <= `RIB_REQ;
                mem_req_sent <= 1'b1;
                ldptr_state <= LDPTR_WAIT_BASE;
            end

            LDPTR_WAIT_BASE: begin

                ptr_base <= mem_rdata_i;
                ldptr_state <= LDPTR_READ_BOUND;
            end

            LDPTR_READ_BOUND: begin

                mem_addr_o <= csr_plbr_i + (ptr_id << 3) + 4;
                mem_req_o <= `RIB_REQ;
                ldptr_state <= LDPTR_WAIT_BOUND;
            end

            LDPTR_WAIT_BOUND: begin

                ptr_bound <= mem_rdata_i;
                ldptr_state <= LDPTR_SET_BASE;
            end

            LDPTR_SET_BASE: begin

                bnb_index_we_o <= `WriteEnable;
                bnb_index_addr_o <= saved_rd;
                bnb_index_value_o <= entry_addr;

                bnb_lookup_we_o <= `WriteEnable;
                bnb_lookup_addr_o <= entry_addr;
                bnb_lookup_addr_we_o <= entry_addr;
                bnb_lookup_base_o <= ptr_base;
                bnb_lookup_ptr_id_o <= ptr_id;
                bnb_lookup_wt <= 1'b0;
                ldptr_state <= LDPTR_SET_BOUND;
            end

            LDPTR_SET_BOUND: begin

                bnb_lookup_we_o <= `WriteEnable;
                bnb_lookup_addr_o <= entry_addr;
                bnb_lookup_addr_we_o <= entry_addr;
                bnb_lookup_bound_o <= ptr_bound;
                bnb_lookup_ptr_id_o <= ptr_id;
                bnb_lookup_wt <= 1'b1;


                reg_wdata_o <= ptr_value;
                reg_waddr_o <= saved_rd;
                reg_we_o <= `WriteEnable;


                reg_tag_we_o <= `WriteEnable;
                reg_tag_addr_o <= saved_rd;
                ext_tag_o <= {
                    1'b1,
                    `SEC_LEVEL_MID,
                    `TrustEnable
                };
                ldptr_state <= LDPTR_FINISH;
            end

            LDPTR_FINISH: begin

                reg_we_o <= `WriteDisable;
                reg_tag_we_o <= `WriteDisable;
                result_o <= ptr_value;
                busy_o <= `False;
                ready_o <= `True;

                if (start_i == `False) begin
                    ldptr_state <= LDPTR_IDLE;
                end
            end

            default: begin

            end
        endcase
    end
end

endmodule
