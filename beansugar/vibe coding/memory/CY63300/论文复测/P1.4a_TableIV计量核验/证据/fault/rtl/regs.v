`include "defines.v"

module regs(
    input wire clk,
    input wire rst,


    input wire we_i,
    input wire[`RegAddrBus] waddr_i,
    input wire[`RegBus] wdata_i,


    input wire jtag_we_i,
    input wire[`RegAddrBus] jtag_addr_i,
    input wire[`RegBus] jtag_data_i,


    input wire[`RegAddrBus] raddr1_i,


    output reg[`RegBus] rdata1_o,


    input wire[`RegAddrBus] raddr2_i,


    output reg[`RegBus] rdata2_o,


    output reg[`RegBus] jtag_data_o,


    input wire tag_we_i,
    input wire[`ExtTagBus] ext_tag_i,
    input wire[`RegAddrBus] tag_addr_i,
    output reg rdata1_tag_o,
    output reg rdata2_tag_o,


    output reg[`SEC_LEVEL_BUS] rdata1_sec_level_o,
    output reg[`SEC_LEVEL_BUS] rdata2_sec_level_o,
    output reg rdata1_trust_o,
    output reg rdata2_trust_o,


    input wire[`RegAddrBus] raddr3_i,
    output reg[`RegBus] rdata3_o,
    output reg rdata3_tag_o,
    output reg[`SEC_LEVEL_BUS] rdata3_sec_level_o,
    output reg rdata3_trust_o
);

    reg[`RegBus] regs[`RegNum - 1:0];
    reg[`ExtTagBus] ext_tags[`RegNum - 1:0];


    always @ (posedge clk) begin
        if (rst == `RstDisable) begin

            if ((we_i == `WriteEnable) && (waddr_i != `ZeroReg)) begin
                regs[waddr_i] <= wdata_i;
            end else if ((jtag_we_i == `WriteEnable) && (jtag_addr_i != `ZeroReg)) begin
                regs[jtag_addr_i] <= jtag_data_i;
            end
        end
    end


    integer i;
    always @ (posedge clk) begin
        if (rst == `RstEnable) begin

            for (i = 0; i < 32; i = i + 1) begin
                ext_tags[i] <= 4'h0;
            end
        end else if (tag_we_i == `WriteEnable) begin
            ext_tags[tag_addr_i] <= ext_tag_i;
        end
    end


    always @ (*) begin
        if (raddr1_i == `ZeroReg) begin
            rdata1_o = `ZeroWord;
            rdata1_tag_o = `TagDisable;
            rdata1_sec_level_o = `SEC_LEVEL_LOW;
            rdata1_trust_o = `TrustDisable;

        end else if (raddr1_i == tag_addr_i && tag_we_i == `WriteEnable) begin
            rdata1_o = regs[raddr1_i];
            rdata1_tag_o = ext_tag_i[`PTR_TAG_BIT];
            rdata1_sec_level_o = ext_tag_i[`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata1_trust_o = ext_tag_i[`TRUST_TAG_BIT];

        end else if (raddr1_i == waddr_i && we_i == `WriteEnable) begin
            rdata1_o = wdata_i;
            rdata1_tag_o = ext_tags[raddr1_i][`PTR_TAG_BIT];
            rdata1_sec_level_o = ext_tags[raddr1_i][`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata1_trust_o = ext_tags[raddr1_i][`TRUST_TAG_BIT];
        end else begin
            rdata1_o = regs[raddr1_i];
            rdata1_tag_o = ext_tags[raddr1_i][`PTR_TAG_BIT];
            rdata1_sec_level_o = ext_tags[raddr1_i][`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata1_trust_o = ext_tags[raddr1_i][`TRUST_TAG_BIT];
        end
    end


    always @ (*) begin
        if (raddr2_i == `ZeroReg) begin
            rdata2_o = `ZeroWord;
            rdata2_tag_o = `TagDisable;
            rdata2_sec_level_o = `SEC_LEVEL_LOW;
            rdata2_trust_o = `TrustDisable;

        end else if (raddr2_i == tag_addr_i && tag_we_i == `WriteEnable) begin
            rdata2_o = regs[raddr2_i];
            rdata2_tag_o = ext_tag_i[`PTR_TAG_BIT];
            rdata2_sec_level_o = ext_tag_i[`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata2_trust_o = ext_tag_i[`TRUST_TAG_BIT];

        end else if (raddr2_i == waddr_i && we_i == `WriteEnable) begin
            rdata2_o = wdata_i;
            rdata2_tag_o = ext_tags[raddr2_i][`PTR_TAG_BIT];
            rdata2_sec_level_o = ext_tags[raddr2_i][`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata2_trust_o = ext_tags[raddr2_i][`TRUST_TAG_BIT];
        end else begin
            rdata2_o = regs[raddr2_i];
            rdata2_tag_o = ext_tags[raddr2_i][`PTR_TAG_BIT];
            rdata2_sec_level_o = ext_tags[raddr2_i][`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata2_trust_o = ext_tags[raddr2_i][`TRUST_TAG_BIT];
        end
    end


    always @ (*) begin
        if (raddr3_i == `ZeroReg) begin
            rdata3_o = `ZeroWord;
            rdata3_tag_o = `TagDisable;
            rdata3_sec_level_o = `SEC_LEVEL_LOW;
            rdata3_trust_o = `TrustDisable;

        end else if (raddr3_i == tag_addr_i && tag_we_i == `WriteEnable) begin
            rdata3_o = regs[raddr3_i];
            rdata3_tag_o = ext_tag_i[`PTR_TAG_BIT];
            rdata3_sec_level_o = ext_tag_i[`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata3_trust_o = ext_tag_i[`TRUST_TAG_BIT];
        end else if (raddr3_i == waddr_i && we_i == `WriteEnable) begin
            rdata3_o = wdata_i;
            rdata3_tag_o = ext_tags[raddr3_i][`PTR_TAG_BIT];
            rdata3_sec_level_o = ext_tags[raddr3_i][`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata3_trust_o = ext_tags[raddr3_i][`TRUST_TAG_BIT];
        end else begin
            rdata3_o = regs[raddr3_i];
            rdata3_tag_o = ext_tags[raddr3_i][`PTR_TAG_BIT];
            rdata3_sec_level_o = ext_tags[raddr3_i][`SEC_LEVEL_HI:`SEC_LEVEL_LO];
            rdata3_trust_o = ext_tags[raddr3_i][`TRUST_TAG_BIT];
        end
    end


    always @ (*) begin
        if (jtag_addr_i == `ZeroReg) begin
            jtag_data_o = `ZeroWord;
        end else begin
            jtag_data_o = regs[jtag_addr_i];
        end
    end

endmodule
