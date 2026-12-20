`include "defines.v"


module ram(
    input wire clk,
    input wire rst,

    input wire we_i,
    input wire[`MemAddrBus] addr_i,
    input wire[`MemBus] data_i,
    output reg[`MemBus] data_o,


    input wire tag_we_i,
    input wire[`ExtTagBus] tag_i,
    output reg[`ExtTagBus] tag_o
);

    reg[`MemBus] _ram[0:`MemNum - 1];
    reg[`ExtTagBus] _ram_tag[0:`MemNum - 1];


    always @ (posedge clk) begin
        if (we_i == `WriteEnable) begin
            _ram[addr_i[31:2]] <= data_i;
        end

        if (tag_we_i == `WriteEnable) begin
            _ram_tag[addr_i[31:2]] <= tag_i;
        end
    end


    always @ (*) begin
        if (rst == `RstEnable) begin
            data_o = `ZeroWord;
            tag_o = 4'h0;
        end else begin
            data_o = _ram[addr_i[31:2]];
            tag_o = _ram_tag[addr_i[31:2]];
        end
    end


    integer i;
    initial begin
        for (i = 0; i < `MemNum; i = i + 1) begin
            _ram_tag[i] = 4'h0;
        end
    end

endmodule
