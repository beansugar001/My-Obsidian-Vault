
`include "defines.v"


module id_ex(
    input wire clk, input wire freeze,
    input wire rst,

    input wire[`InstBus] inst_i,
    input wire[`InstAddrBus] inst_addr_i,
    input wire reg_we_i,
    input wire[`RegAddrBus] reg_waddr_i,
    input wire[`RegBus] reg1_rdata_i,
    input wire[`RegBus] reg2_rdata_i,
    input wire csr_we_i,
    input wire[`MemAddrBus] csr_waddr_i,
    input wire[`RegBus] csr_rdata_i,
    input wire[`MemAddrBus] op1_i,
    input wire[`MemAddrBus] op2_i,
    input wire[`MemAddrBus] op1_jump_i,
    input wire[`MemAddrBus] op2_jump_i,

    input wire[`Hold_Flag_Bus] hold_flag_i,

    output wire[`MemAddrBus] op1_o,
    output wire[`MemAddrBus] op2_o,
    output wire[`MemAddrBus] op1_jump_o,
    output wire[`MemAddrBus] op2_jump_o,
    output wire[`InstBus] inst_o,
    output wire[`InstAddrBus] inst_addr_o,
    output wire reg_we_o,
    output wire[`RegAddrBus] reg_waddr_o,
    output wire[`RegBus] reg1_rdata_o,
    output wire[`RegBus] reg2_rdata_o,
    output wire csr_we_o,
    output wire[`MemAddrBus] csr_waddr_o,
    output wire[`RegBus] csr_rdata_o,


    input wire reg1_tag_i,
    input wire reg2_tag_i,
    input wire[`SEC_LEVEL_BUS] reg1_sec_level_i,
    input wire[`SEC_LEVEL_BUS] reg2_sec_level_i,
    input wire reg1_trust_i,
    input wire reg2_trust_i,

    input wire tag_we_i,
    input wire[`ExtTagBus] ext_tag_i,
    input wire[`RegAddrBus] tag_addr_i,

    output wire reg1_tag_o,
    output wire reg2_tag_o,
    output wire[`SEC_LEVEL_BUS] reg1_sec_level_o,
    output wire[`SEC_LEVEL_BUS] reg2_sec_level_o,
    output wire reg1_trust_o,
    output wire reg2_trust_o,

    output wire tag_we_o,
    output wire[`ExtTagBus] ext_tag_o,
    output wire[`RegAddrBus] tag_addr_o,


    input wire[`RegBus] reg3_rdata_i,
    input wire reg3_tag_i,
    input wire[`SEC_LEVEL_BUS] reg3_sec_level_i,
    input wire reg3_trust_i,
    input wire[`MemAddrBus] op3_i,

    output wire[`RegBus] reg3_rdata_o,
    output wire reg3_tag_o,
    output wire[`SEC_LEVEL_BUS] reg3_sec_level_o,
    output wire reg3_trust_o,
    output wire[`MemAddrBus] op3_o,


    input wire is_security_inst_i,
    output wire is_security_inst_o
);


    wire hold_en = (hold_flag_i >= `Hold_Id);

    wire[`InstBus] inst;
    held_dff #(32) inst_ff(clk, rst, freeze, hold_en, `INST_NOP, inst_i, inst);
    assign inst_o = inst;

    wire[`InstAddrBus] inst_addr;
    held_dff #(32) inst_addr_ff(clk, rst, freeze, hold_en, `ZeroWord, inst_addr_i, inst_addr);
    assign inst_addr_o = inst_addr;

    wire reg_we;
    held_dff #(1) reg_we_ff(clk, rst, freeze, hold_en, `WriteDisable, reg_we_i, reg_we);
    assign reg_we_o = reg_we;

    wire[`RegAddrBus] reg_waddr;
    held_dff #(5) reg_waddr_ff(clk, rst, freeze, hold_en, `ZeroReg, reg_waddr_i, reg_waddr);
    assign reg_waddr_o = reg_waddr;

    wire[`RegBus] reg1_rdata;
    held_dff #(32) reg1_rdata_ff(clk, rst, freeze, hold_en, `ZeroWord, reg1_rdata_i, reg1_rdata);
    assign reg1_rdata_o = reg1_rdata;

    wire[`RegBus] reg2_rdata;
    held_dff #(32) reg2_rdata_ff(clk, rst, freeze, hold_en, `ZeroWord, reg2_rdata_i, reg2_rdata);
    assign reg2_rdata_o = reg2_rdata;

    wire csr_we;
    held_dff #(1) csr_we_ff(clk, rst, freeze, hold_en, `WriteDisable, csr_we_i, csr_we);
    assign csr_we_o = csr_we;

    wire[`MemAddrBus] csr_waddr;
    held_dff #(32) csr_waddr_ff(clk, rst, freeze, hold_en, `ZeroWord, csr_waddr_i, csr_waddr);
    assign csr_waddr_o = csr_waddr;

    wire[`RegBus] csr_rdata;
    held_dff #(32) csr_rdata_ff(clk, rst, freeze, hold_en, `ZeroWord, csr_rdata_i, csr_rdata);
    assign csr_rdata_o = csr_rdata;

    wire[`MemAddrBus] op1;
    held_dff #(32) op1_ff(clk, rst, freeze, hold_en, `ZeroWord, op1_i, op1);
    assign op1_o = op1;

    wire[`MemAddrBus] op2;
    held_dff #(32) op2_ff(clk, rst, freeze, hold_en, `ZeroWord, op2_i, op2);
    assign op2_o = op2;

    wire[`MemAddrBus] op1_jump;
    held_dff #(32) op1_jump_ff(clk, rst, freeze, hold_en, `ZeroWord, op1_jump_i, op1_jump);
    assign op1_jump_o = op1_jump;

    wire[`MemAddrBus] op2_jump;
    held_dff #(32) op2_jump_ff(clk, rst, freeze, hold_en, `ZeroWord, op2_jump_i, op2_jump);
    assign op2_jump_o = op2_jump;


    wire reg1_tag;
    held_dff #(1) reg1_tag_ff(clk, rst, freeze, hold_en, `TagDisable, reg1_tag_i, reg1_tag);
    assign reg1_tag_o = reg1_tag;

    wire reg2_tag;
    held_dff #(1) reg2_tag_ff(clk, rst, freeze, hold_en, `TagDisable, reg2_tag_i, reg2_tag);
    assign reg2_tag_o = reg2_tag;

    wire tag_we;
    held_dff #(1) tag_we_ff(clk, rst, freeze, hold_en, `WriteDisable, tag_we_i, tag_we);
    assign tag_we_o = tag_we;

    wire[`RegAddrBus] tag_addr;
    held_dff #(5) tag_addr_ff(clk, rst, freeze, hold_en, `ZeroReg, tag_addr_i, tag_addr);
    assign tag_addr_o = tag_addr;


    wire[`RegBus] reg3_rdata;
    held_dff #(32) reg3_rdata_ff(clk, rst, freeze, hold_en, `ZeroWord, reg3_rdata_i, reg3_rdata);
    assign reg3_rdata_o = reg3_rdata;


    wire reg3_tag;
    held_dff #(1) reg3_tag_ff(clk, rst, freeze, hold_en, `TagDisable, reg3_tag_i, reg3_tag);
    assign reg3_tag_o = reg3_tag;


    wire[`MemAddrBus] op3;
    held_dff #(32) op3_ff(clk, rst, freeze, hold_en, `ZeroWord, op3_i, op3);
    assign op3_o = op3;

    wire is_security_inst;
    held_dff #(1) is_security_inst_ff(clk, rst, freeze, hold_en, 1'b0, is_security_inst_i, is_security_inst);
    assign is_security_inst_o = is_security_inst;


    wire[`SEC_LEVEL_BUS] reg1_sec_level;
    held_dff #(2) reg1_sec_level_ff(clk, rst, freeze, hold_en, `SEC_LEVEL_LOW, reg1_sec_level_i, reg1_sec_level);
    assign reg1_sec_level_o = reg1_sec_level;

    wire[`SEC_LEVEL_BUS] reg2_sec_level;
    held_dff #(2) reg2_sec_level_ff(clk, rst, freeze, hold_en, `SEC_LEVEL_LOW, reg2_sec_level_i, reg2_sec_level);
    assign reg2_sec_level_o = reg2_sec_level;

    wire[`SEC_LEVEL_BUS] reg3_sec_level;
    held_dff #(2) reg3_sec_level_ff(clk, rst, freeze, hold_en, `SEC_LEVEL_LOW, reg3_sec_level_i, reg3_sec_level);
    assign reg3_sec_level_o = reg3_sec_level;

    wire reg1_trust;
    held_dff #(1) reg1_trust_ff(clk, rst, freeze, hold_en, `TrustDisable, reg1_trust_i, reg1_trust);
    assign reg1_trust_o = reg1_trust;

    wire reg2_trust;
    held_dff #(1) reg2_trust_ff(clk, rst, freeze, hold_en, `TrustDisable, reg2_trust_i, reg2_trust);
    assign reg2_trust_o = reg2_trust;

    wire reg3_trust;
    held_dff #(1) reg3_trust_ff(clk, rst, freeze, hold_en, `TrustDisable, reg3_trust_i, reg3_trust);
    assign reg3_trust_o = reg3_trust;


    wire[`ExtTagBus] ext_tag;
    held_dff #(4) ext_tag_ff(clk, rst, freeze, hold_en, 4'h0, ext_tag_i, ext_tag);
    assign ext_tag_o = ext_tag;

endmodule
