`include "defines.v"

module plm(
    input wire clk,
    input wire rst,
    input wire we_i,
    input wire[`MemAddrBus] addr_i,
    input wire[`MemBus] data_i,
    output reg[`MemBus] data_o,
    input wire clear_i,
    input wire[`RegBus] ptr_id_i
);


    parameter PLM_SIZE = 32'h00000010;
    parameter PLM_WORDS = 4;


    reg[`MemBus] _plm[0:3];


    wire[`MemAddrBus] plm_offset = addr_i - `PLM_BASE_ADDR;
    wire[1:0] word_addr = plm_offset[3:2];


    wire addr_valid = (plm_offset < PLM_SIZE) && (plm_offset[1:0] == 2'b00);


    always @ (posedge clk) begin
        if (rst == `RstEnable) begin

            _plm[0] <= `ZeroWord;
            _plm[1] <= `ZeroWord;
            _plm[2] <= `ZeroWord;
            _plm[3] <= `ZeroWord;
        end else if (clear_i == `WriteEnable) begin


            if ((ptr_id_i << 1) < PLM_WORDS) begin
                _plm[(ptr_id_i << 1)] <= `ZeroWord;
                if (((ptr_id_i << 1) + 1) < PLM_WORDS) begin
                    _plm[(ptr_id_i << 1) + 1] <= `ZeroWord;
                end
            end
        end else if (we_i == `WriteEnable && addr_valid) begin

            _plm[word_addr] <= data_i;
        end
    end


    always @ (*) begin
        if (rst == `RstEnable) begin
            data_o = `ZeroWord;
        end else if (addr_valid) begin
            data_o = _plm[word_addr];
        end else begin
            data_o = `ZeroWord;
        end
    end

endmodule
