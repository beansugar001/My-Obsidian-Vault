`timescale 1ns/1ps
`include "defines.v"
// Targeted, self-checking equivalence test for the shared shifter in ex.v.
// Drives R-type and I-type SLL/SRL/SRA instructions with random operands and
// shift amounts, including an independent op1_i for R-type SLL.
module shift_tb;
reg clk, rst;
reg [31:0] inst_i, inst_addr_i;
reg reg_we_i;
reg [4:0] reg_waddr_i;
reg [31:0] reg1_rdata_i, reg2_rdata_i;
reg csr_we_i;
reg [11:0] csr_waddr_i;
reg [31:0] csr_rdata_i;
reg int_assert_i;
reg [31:0] int_addr_i;
reg [31:0] op1_i, op2_i, op1_jump_i, op2_jump_i;
reg [31:0] mem_rdata_i;
reg div_ready_i;
reg [31:0] div_result_i;
reg div_busy_i;
reg [4:0] div_reg_waddr_i;
reg [31:0] csr_mtvec_i;
reg safety_check_en_i;
reg reg1_tag_i, reg2_tag_i;
reg bnb_check_valid_i;
reg [31:0] seu_result_i;
reg seu_ready_i, is_security_inst_i;
reg [31:0] tcu_result_i;
reg tcu_result_tag_i, tcu_illegal_op_i;
reg [1:0] reg1_sec_level_i, reg2_sec_level_i;
reg reg1_trust_i, reg2_trust_i;
reg [1:0] tcu_result_sec_level_i;
reg tcu_result_trust_i;

wire [31:0] mem_wdata_o, mem_raddr_o, mem_waddr_o;
wire mem_we_o, mem_req_o;
wire [31:0] reg_wdata_o;
wire reg_we_o;
wire [4:0] reg_waddr_o;
wire [31:0] csr_wdata_o;
wire csr_we_o;
wire [11:0] csr_waddr_o;
wire div_start_o;
wire [31:0] div_dividend_o, div_divisor_o;
wire [2:0] div_op_o;
wire [4:0] div_reg_waddr_o;
wire hold_flag_o, jump_flag_o;
wire [31:0] jump_addr_o;
wire bnb_check_en_o, reg_tag_o;
wire tag_we_o;
wire [4:0] tag_addr_o;
wire [1:0] reg_sec_level_o;
wire reg_trust_o;
wire [3:0] ext_tag_o;

ex dut (.*);

integer n, errors;
integer seed;
reg [31:0] r1, r2, alt, imm, shamt;
reg [31:0] value, expected;
reg [31:0] hash;
reg signed [31:0] signed_r1;
reg is_r, is_left, arith;
reg [2:0] f3;
reg [6:0] opcode;

initial begin
    clk = 1'b0;
    rst = 1'b0;
    inst_addr_i = 32'd0;
    reg_we_i = 1'b0;
    reg_waddr_i = 5'd0;
    csr_we_i = 1'b0;
    csr_waddr_i = 12'd0;
    csr_rdata_i = 32'd0;
    int_assert_i = 1'b0;
    int_addr_i = 32'd0;
    op1_jump_i = 32'd0;
    op2_jump_i = 32'd0;
    mem_rdata_i = 32'd0;
    div_ready_i = 1'b0;
    div_result_i = 32'd0;
    div_busy_i = 1'b0;
    div_reg_waddr_i = 5'd0;
    csr_mtvec_i = 32'd0;
    safety_check_en_i = 1'b0;
    reg1_tag_i = 1'b0;
    reg2_tag_i = 1'b0;
    bnb_check_valid_i = 1'b1;
    seu_result_i = 32'd0;
    seu_ready_i = 1'b0;
    is_security_inst_i = 1'b0;
    tcu_result_i = 32'd0;
    tcu_result_tag_i = 1'b0;
    tcu_illegal_op_i = 1'b0;
    reg1_sec_level_i = 2'b00;
    reg2_sec_level_i = 2'b00;
    reg1_trust_i = 1'b0;
    reg2_trust_i = 1'b0;
    tcu_result_sec_level_i = 2'b00;
    tcu_result_trust_i = 1'b0;
    seed = 32'h12345678;
    errors = 0;
    hash = 32'h0;
    for (n = 0; n < 4000; n = n + 1) begin
        is_r = n[0];
        is_left = n[1];
        arith = is_left ? 1'b0 : n[2];
        r1 = $random(seed);
        r2 = $random(seed);
        alt = $random(seed);
        imm = $random(seed);
        f3 = is_left ? 3'b001 : 3'b101;
        opcode = is_r ? 7'b0110011 : 7'b0010011;
        inst_i = 32'd0;
        inst_i[6:0] = opcode;
        inst_i[14:12] = f3;
        inst_i[19:15] = r2[4:0];
        inst_i[24:20] = is_r ? r2[4:0] : imm[4:0];
        inst_i[31:25] = (is_r || !is_left) ? (arith ? 7'b0100000 : 7'b0000000) : 7'b0000000;

        reg1_rdata_i = r1;
        reg2_rdata_i = r2;
        op1_i = (is_r && is_left) ? alt : r1;
        op2_i = r2;
        value = (is_r && is_left) ? alt : r1;
        shamt = is_r ? r2[4:0] : imm[4:0];
        signed_r1 = r1;
        if (is_left)
            expected = value << shamt;
        else if (arith)
            expected = signed_r1 >>> shamt;
        else
            expected = r1 >> shamt;

        #1;
        if (reg_wdata_o !== expected) begin
            errors = errors + 1;
            if (errors <= 10)
                $display("MISMATCH n=%0d r=%0d left=%0d arith=%0d r1=%08x alt=%08x amt=%0d exp=%08x got=%08x",
                         n, is_r, is_left, arith, r1, alt, shamt, expected, reg_wdata_o);
        end
        hash = (hash * 32'd33) ^ reg_wdata_o;
    end
    $display("SHIFT_TB vectors=4000 mismatches=%0d hash=%08x", errors, hash);
    if (errors == 0)
        $display("SHIFT_TB PASS");
    else
        $display("SHIFT_TB FAIL");
    $finish;
end
endmodule
