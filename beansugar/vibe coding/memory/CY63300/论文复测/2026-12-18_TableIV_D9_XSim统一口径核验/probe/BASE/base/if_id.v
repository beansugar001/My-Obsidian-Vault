
`include "defines.v"


module if_id(

    input wire clk, input wire freeze,
    input wire rst,

    input wire[`InstBus] inst_i,
    input wire[`InstAddrBus] inst_addr_i,

    input wire[`Hold_Flag_Bus] hold_flag_i,

    input wire[`INT_BUS] int_flag_i,
    output wire[`INT_BUS] int_flag_o,

    output wire[`InstBus] inst_o,
    output wire[`InstAddrBus] inst_addr_o

    );

    wire hold_en = (hold_flag_i >= `Hold_If);

    wire[`InstBus] inst;
    held_dff #(32) inst_ff(clk, rst, freeze, hold_en, `INST_NOP, inst_i, inst);
    assign inst_o = inst;

    wire[`InstAddrBus] inst_addr;
    held_dff #(32) inst_addr_ff(clk, rst, freeze, hold_en, `ZeroWord, inst_addr_i, inst_addr);
    assign inst_addr_o = inst_addr;

    wire[`INT_BUS] int_flag;
    held_dff #(8) int_ff(clk, rst, freeze, hold_en, `INT_NONE, int_flag_i, int_flag);
    assign int_flag_o = int_flag;

endmodule
