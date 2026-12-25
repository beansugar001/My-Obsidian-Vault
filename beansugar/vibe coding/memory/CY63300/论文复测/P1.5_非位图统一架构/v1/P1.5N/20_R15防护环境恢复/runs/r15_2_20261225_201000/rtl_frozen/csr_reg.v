
`include "defines.v"


module csr_reg(

    input wire clk,
    input wire rst,


    input wire we_i,
    input wire[`MemAddrBus] raddr_i,
    input wire[`MemAddrBus] waddr_i,
    input wire[`RegBus] data_i,


    input wire clint_we_i,
    input wire[`MemAddrBus] clint_raddr_i,
    input wire[`MemAddrBus] clint_waddr_i,
    input wire[`RegBus] clint_data_i,

    output wire global_int_en_o,


    output reg[`RegBus] clint_data_o,
    output wire[`RegBus] clint_csr_mtvec,
    output wire[`RegBus] clint_csr_mepc,
    output wire[`RegBus] clint_csr_mstatus,


    output reg[`RegBus] data_o,


    output wire[`RegBus] plbr_o,
    output wire[`RegBus] bnbsp_o,
    input wire alloc_new_ptr_i,

    output wire safety_check_en_o,
    output wire safety_lock_o

    );

    reg[`DoubleRegBus] cycle;
    reg[`RegBus] mtvec;
    reg[`RegBus] mcause;
    reg[`RegBus] mepc;
    reg[`RegBus] mie;
    reg[`RegBus] mstatus;
    reg[`RegBus] mscratch;


    reg[`RegBus] plbr;
    reg[`RegBus] bnbsp;
    reg[`RegBus] ptr_id_counter;


    reg[`RegBus] safety_ctrl;

    assign global_int_en_o = (mstatus[3] == 1'b1)? `True: `False;
    assign clint_csr_mtvec = mtvec;
    assign clint_csr_mepc = mepc;
    assign clint_csr_mstatus = mstatus;
    assign plbr_o = plbr;
    assign bnbsp_o = bnbsp;

    assign safety_check_en_o = safety_ctrl[`SAFETY_CHECK_ENABLE_BIT];
    assign safety_lock_o     = safety_ctrl[`SAFETY_LOCK_BIT];


    always @ (posedge clk) begin
        if (rst == `RstEnable) begin
            cycle <= {`ZeroWord, `ZeroWord};
        end else begin
            cycle <= cycle + 1'b1;
        end
    end


    always @ (posedge clk) begin
        if (rst == `RstEnable) begin
            mtvec <= `ZeroWord;
            mcause <= `ZeroWord;
            mepc <= `ZeroWord;
            mie <= `ZeroWord;
            mstatus <= `ZeroWord;
            mscratch <= `ZeroWord;


            plbr <= `PLM_BASE_ADDR;
            bnbsp <= 32'h0000_1000;
            ptr_id_counter <= 32'h1;

            safety_ctrl <= 32'h0;
        end else begin

            if (we_i == `WriteEnable) begin
                case (waddr_i[11:0])
                    `CSR_MTVEC: begin
                        mtvec <= data_i;
                    end
                    `CSR_MCAUSE: begin
                        mcause <= data_i;
                    end
                    `CSR_MEPC: begin
                        mepc <= data_i;
                    end
                    `CSR_MIE: begin
                        mie <= data_i;
                    end
                    `CSR_MSTATUS: begin
                        mstatus <= data_i;
                    end
                    `CSR_MSCRATCH: begin
                        mscratch <= data_i;
                    end

                    `CSR_PLBR: begin
                        plbr <= data_i;
                    end
                    `CSR_BNBSP: begin
                        bnbsp <= data_i;
                    end

                    `CSR_SAFETY_CTRL: begin
                        if (!safety_ctrl[`SAFETY_LOCK_BIT]) begin
                            safety_ctrl <= data_i;
                        end
                    end
                    default: begin

                    end
                endcase

            end else if (clint_we_i == `WriteEnable) begin
                case (clint_waddr_i[11:0])
                    `CSR_MTVEC: begin
                        mtvec <= clint_data_i;
                    end
                    `CSR_MCAUSE: begin
                        mcause <= clint_data_i;
                    end
                    `CSR_MEPC: begin
                        mepc <= clint_data_i;
                    end
                    `CSR_MIE: begin
                        mie <= clint_data_i;
                    end
                    `CSR_MSTATUS: begin
                        mstatus <= clint_data_i;
                    end
                    `CSR_MSCRATCH: begin
                        mscratch <= clint_data_i;
                    end
                    default: begin

                    end
                endcase
            end

            if (alloc_new_ptr_i == `True) begin
                ptr_id_counter <= ptr_id_counter + 1'b1;
            end
        end
    end


    always @ (*) begin
        if ((waddr_i[11:0] == raddr_i[11:0]) && (we_i == `WriteEnable) &&
            !(waddr_i[11:0] == `CSR_SAFETY_CTRL && safety_ctrl[`SAFETY_LOCK_BIT])) begin
            data_o = data_i;
        end else begin
            case (raddr_i[11:0])
                `CSR_CYCLE: begin
                    data_o = cycle[31:0];
                end
                `CSR_CYCLEH: begin
                    data_o = cycle[63:32];
                end
                `CSR_MTVEC: begin
                    data_o = mtvec;
                end
                `CSR_MCAUSE: begin
                    data_o = mcause;
                end
                `CSR_MEPC: begin
                    data_o = mepc;
                end
                `CSR_MIE: begin
                    data_o = mie;
                end
                `CSR_MSTATUS: begin
                    data_o = mstatus;
                end
                `CSR_MSCRATCH: begin
                    data_o = mscratch;
                end

                `CSR_PLBR: begin
                    data_o = plbr;
                end
                `CSR_BNBSP: begin
                    data_o = bnbsp;
                end

                `CSR_SAFETY_CTRL: begin
                    data_o = safety_ctrl;
                end
                default: begin
                    data_o = `ZeroWord;
                end
            endcase
        end
    end


    always @ (*) begin
        if ((clint_waddr_i[11:0] == clint_raddr_i[11:0]) && (clint_we_i == `WriteEnable)) begin
            clint_data_o = clint_data_i;
        end else begin
            case (clint_raddr_i[11:0])
                `CSR_CYCLE: begin
                    clint_data_o = cycle[31:0];
                end
                `CSR_CYCLEH: begin
                    clint_data_o = cycle[63:32];
                end
                `CSR_MTVEC: begin
                    clint_data_o = mtvec;
                end
                `CSR_MCAUSE: begin
                    clint_data_o = mcause;
                end
                `CSR_MEPC: begin
                    clint_data_o = mepc;
                end
                `CSR_MIE: begin
                    clint_data_o = mie;
                end
                `CSR_MSTATUS: begin
                    clint_data_o = mstatus;
                end
                `CSR_MSCRATCH: begin
                    clint_data_o = mscratch;
                end
                default: begin
                    clint_data_o = `ZeroWord;
                end
            endcase
        end
    end

endmodule
