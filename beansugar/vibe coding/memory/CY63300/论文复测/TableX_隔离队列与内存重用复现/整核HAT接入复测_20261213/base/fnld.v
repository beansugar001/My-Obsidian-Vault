`include "defines.v"


module fnld(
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


    input wire[`ExtTagBus] mem_tag_i,
    output reg mem_tag_we_o,


    input wire[`RegBus] csr_bnbsp_i,
    input wire[`RegBus] csr_plbr_i,
    output reg csr_we_o,
    output reg[`MemAddrBus] csr_waddr_o,
    output reg[`RegBus] csr_wdata_o,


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

    localparam RAM_BASE_ADDR = 32'h20000000;


    localparam FNLD_IDLE = 4'b0001;
    localparam FNLD_READ_DATA = 4'b0010;
    localparam FNLD_WAIT_DATA = 4'b0011;
    localparam FNLD_READ_PSTK = 4'b0100;
    localparam FNLD_WAIT_PSTK = 4'b0101;
    localparam FNLD_ALLOC_ENTRY = 4'b0110;
    localparam FNLD_READ_BASE = 4'b0111;
    localparam FNLD_WAIT_BASE = 4'b1000;
    localparam FNLD_READ_BOUND = 4'b1001;
    localparam FNLD_WAIT_BOUND = 4'b1010;
    localparam FNLD_SET_BASE = 4'b1011;
    localparam FNLD_SET_BOUND = 4'b1100;
    localparam FNLD_UPDATE_BNBSP = 4'b1101;
    localparam FNLD_FINISH = 4'b1110;

    reg[3:0] fnld_state;
    reg[`RegBus] loaded_data;
    reg[`RegBus] ptr_id;
    reg[2:0] entry_addr;
    reg[`RegBus] ptr_base;
    reg[`RegBus] ptr_bound;
    reg[`RegAddrBus] saved_rd;
    reg[`RegBus] saved_rs1_data;
    reg[`RegBus] saved_imm;
    reg mem_req_sent;


    wire[`RegBus] imm = {{20{inst_i[31]}}, inst_i[31:20]};


    always @(posedge clk) begin
        if (rst == `RstEnable) begin

            fnld_state <= FNLD_IDLE;
            loaded_data <= `ZeroWord;
            ptr_id <= `ZeroWord;
            entry_addr <= 3'h0;
            ptr_base <= `ZeroWord;
            ptr_bound <= `ZeroWord;
            saved_rd <= `ZeroReg;
            saved_rs1_data <= `ZeroWord;
            saved_imm <= `ZeroWord;
            ready_o <= `False;
            busy_o <= `False;
            mem_addr_o <= `ZeroWord;
            mem_req_o <= `RIB_NREQ;
            mem_we_o <= `WriteDisable;
            mem_req_sent <= 1'b0;
            csr_we_o <= `WriteDisable;
            csr_waddr_o <= `ZeroWord;
            csr_wdata_o <= `ZeroWord;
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
            reg_we_o <= `WriteDisable;
            reg_waddr_o <= `ZeroReg;
            reg_wdata_o <= `ZeroWord;
            result_o <= `ZeroWord;
        end else begin
            case (fnld_state)
                FNLD_IDLE: begin
                    if (start_i == `True) begin

                        saved_rs1_data <= rs1_data_i;
                        saved_imm <= imm;
                        saved_rd <= rd_addr_i;
                        fnld_state <= FNLD_READ_DATA;
                        busy_o <= `True;
                        ready_o <= `False;
                        mem_req_sent <= 1'b0;


                        bnb_index_we_o <= `WriteDisable;
                        bnb_lookup_we_o <= `WriteDisable;
                        reg_tag_we_o <= `WriteDisable;
                        reg_we_o <= `WriteDisable;
                        csr_we_o <= `WriteDisable;
                        bnb_lookup_alloc_req_o <= `False;

                    end else begin
                        busy_o <= `False;
                        ready_o <= `False;
                    end
                end

                FNLD_READ_DATA: begin

                    if (!mem_req_sent) begin
                        mem_addr_o <= RAM_BASE_ADDR | (saved_rs1_data + saved_imm);
                        mem_req_o <= `RIB_REQ;
                        mem_we_o <= `WriteDisable;
                        mem_tag_we_o <= `WriteDisable;
                        mem_req_sent <= 1'b1;
                    end else begin
                        mem_req_o <= `RIB_NREQ;
                    end
                    fnld_state <= FNLD_WAIT_DATA;
                end

                FNLD_WAIT_DATA: begin

                    if (mem_rdata_i != `ZeroWord) begin
                        loaded_data <= mem_rdata_i;
                        ext_tag_o <= mem_tag_i;
                        result_o <= mem_rdata_i;
                        reg_wdata_o <= mem_rdata_i;
                        mem_req_sent <= 1'b0;

                        reg_we_o <= `WriteEnable;
                        reg_waddr_o <= saved_rd;
                        reg_tag_we_o <= `WriteEnable;
                        reg_tag_addr_o <= saved_rd;
                        if(mem_tag_i[3]==1)begin
                            fnld_state <= FNLD_READ_PSTK;
                        end  else begin
                            fnld_state <= FNLD_FINISH;
                        end
                    end
                end

                FNLD_READ_PSTK: begin

                    if (!mem_req_sent) begin
                        mem_addr_o <= RAM_BASE_ADDR | csr_bnbsp_i;
                        mem_req_o <= `RIB_REQ;
                        mem_we_o <= `WriteDisable;
                        mem_req_sent <= 1'b1;
                    end else begin
                        mem_req_o <= `RIB_NREQ;
                    end
                    fnld_state <= FNLD_WAIT_PSTK;
                end

                FNLD_WAIT_PSTK: begin

                    if (mem_rdata_i != `ZeroWord) begin
                        ptr_id <= mem_rdata_i;
                        mem_req_sent <= 1'b0;
                        fnld_state <= FNLD_ALLOC_ENTRY;
                    end
                end

                FNLD_ALLOC_ENTRY: begin

                    bnb_lookup_alloc_req_o <= `True;
                    bnb_lookup_alloc_ptr_id_o <= ptr_id;

                    if (bnb_lookup_alloc_valid_i == `True) begin
                        entry_addr <= bnb_lookup_alloc_addr_i;
                        fnld_state <= FNLD_READ_BASE;
                    end
                end

                FNLD_READ_BASE: begin

                    bnb_lookup_alloc_req_o <= `False;


                    mem_addr_o <= csr_plbr_i + (ptr_id << 3);
                    mem_req_o <= `RIB_REQ;
                    mem_we_o <= `WriteDisable;

                    fnld_state <= FNLD_WAIT_BASE;
                end

                FNLD_WAIT_BASE: begin

                    if (mem_rdata_i != `ZeroWord) begin
                        ptr_base <= mem_rdata_i;
                        mem_req_o <= `RIB_NREQ;
                        fnld_state <= FNLD_READ_BOUND;
                    end
                end

                FNLD_READ_BOUND: begin

                    mem_addr_o <= csr_plbr_i + (ptr_id << 3) + 4;
                    mem_req_o <= `RIB_REQ;
                    mem_we_o <= `WriteDisable;

                    fnld_state <= FNLD_WAIT_BOUND;
                end

                FNLD_WAIT_BOUND: begin

                    if (mem_rdata_i != `ZeroWord) begin
                        ptr_bound <= mem_rdata_i;
                        mem_req_o <= `RIB_NREQ;
                        fnld_state <= FNLD_SET_BASE;
                    end
                end

                FNLD_SET_BASE: begin


                    bnb_index_we_o <= `WriteEnable;
                    bnb_index_addr_o <= saved_rd;
                    bnb_index_value_o <= entry_addr;


                    bnb_lookup_we_o <= `WriteEnable;
                    bnb_lookup_addr_o <= entry_addr;
                    bnb_lookup_addr_we_o <= entry_addr;
                    bnb_lookup_base_o <= ptr_base;
                    bnb_lookup_ptr_id_o <= ptr_id;
                   bnb_lookup_wt <= 1'b0;
                  fnld_state <= FNLD_SET_BOUND;
                end

                FNLD_SET_BOUND: begin
                    bnb_lookup_we_o <= `WriteEnable;
                    bnb_lookup_addr_o <= entry_addr;
                    bnb_lookup_addr_we_o <= entry_addr;

                    bnb_lookup_bound_o <= ptr_bound;
                    bnb_lookup_ptr_id_o <= ptr_id;
                    bnb_lookup_wt <= 1'b1;

                    fnld_state <= FNLD_UPDATE_BNBSP;
                end

                FNLD_UPDATE_BNBSP: begin

                    csr_we_o <= `WriteEnable;
                    csr_waddr_o <= {20'h0, `CSR_BNBSP};
                    csr_wdata_o <= csr_bnbsp_i + 4;

                    bnb_index_we_o <= `WriteDisable;
                    bnb_lookup_we_o <= `WriteDisable;
                    reg_we_o <= `WriteDisable;
                    reg_tag_we_o <= `WriteDisable;

                    fnld_state <= FNLD_FINISH;
                end

                FNLD_FINISH: begin

                    csr_we_o <= `WriteDisable;
                    busy_o <= `False;
                    ready_o <= `True;

                    if (start_i == `False) begin
                        fnld_state <= FNLD_IDLE;
                    end
                end

                default: begin
                    fnld_state <= FNLD_IDLE;
                end
            endcase
        end
    end

endmodule
