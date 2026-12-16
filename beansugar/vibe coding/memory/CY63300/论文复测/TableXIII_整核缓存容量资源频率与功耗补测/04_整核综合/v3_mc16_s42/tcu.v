`include "defines.v"

module tcu(

    input wire[`InstBus] inst_i,


    input wire[`RegBus] op1_i,
    input wire[`RegBus] op2_i,
    input wire op1_tag_i,
    input wire op2_tag_i,
    input wire[`SEC_LEVEL_BUS] op1_sec_level_i,
    input wire[`SEC_LEVEL_BUS] op2_sec_level_i,
    input wire op1_trust_i,
    input wire op2_trust_i,


    input wire safety_check_en_i,


    input wire ptr_freed_i,


    output reg[`RegBus] result_o,
    output reg result_tag_o,
    output reg[`SEC_LEVEL_BUS] result_sec_level_o,
    output reg result_trust_o,


    output reg illegal_op_o
);


    wire[6:0] opcode = inst_i[6:0];
    wire[2:0] funct3 = inst_i[14:12];
    wire[6:0] funct7 = inst_i[31:25];


    wire is_r_sub = (funct7 == 7'b0100000 && opcode == `INST_TYPE_R_M && funct3 == `INST_ADD_SUB);


    always @ (*) begin

        result_o = `ZeroWord;
        result_tag_o = `TagDisable;
        result_sec_level_o = `SEC_LEVEL_LOW;
        result_trust_o = `TrustDisable;
        illegal_op_o = `False;


        if (op1_sec_level_i > op2_sec_level_i) begin
            result_sec_level_o = op1_sec_level_i;
        end else begin
            result_sec_level_o = op2_sec_level_i;
        end


        result_trust_o = op1_trust_i & op2_trust_i;


        case (opcode)
            `INST_TYPE_I, `INST_TYPE_R_M: begin

                if ((opcode == `INST_TYPE_R_M) && (funct7 == 7'b0000001)) begin

                    if ((op1_tag_i || op2_tag_i) && safety_check_en_i) begin

                        illegal_op_o = `True;
                        result_o = `ZeroWord;
                        result_tag_o = `TagDisable;
                        result_sec_level_o = `SEC_LEVEL_LOW;
                        result_trust_o = `TrustDisable;
                    end else begin

                        illegal_op_o = `False;
                        result_o = op1_i;

                    end
                end

                else if (funct3 == `INST_ADD_SUB || funct3 == `INST_ADDI) begin

                    if (op1_tag_i == `TagDisable && op2_tag_i == `TagEnable) begin
                        if (is_r_sub && safety_check_en_i) begin

                            result_o = `ZeroWord;
                            result_tag_o = `TagDisable;
                            result_sec_level_o = `SEC_LEVEL_LOW;
                            result_trust_o = `TrustDisable;
                            illegal_op_o = `True;
                        end else begin

                            result_o = op1_i + op2_i;
                            result_tag_o = op2_tag_i;

                            result_sec_level_o = op2_sec_level_i;
                            result_trust_o = op2_trust_i;
                            illegal_op_o = `False;
                        end
                    end

                    else if (op1_tag_i == `TagEnable && op2_tag_i == `TagDisable) begin
                        if (is_r_sub) begin

                            result_o = op1_i - op2_i;
                        end else begin

                            result_o = op1_i + op2_i;
                        end
                        result_tag_o = op1_tag_i;

                        result_sec_level_o = op1_sec_level_i;
                        result_trust_o = op1_trust_i;
                        illegal_op_o = `False;
                    end

                    else if (op1_tag_i == `TagEnable && op2_tag_i == `TagEnable) begin
                        if (is_r_sub) begin

                            result_o = op1_i - op2_i;
                            result_tag_o = `TagDisable;

                            illegal_op_o = `False;
                        end else if (safety_check_en_i) begin

                            result_o = `ZeroWord;
                            result_tag_o = `TagDisable;
                            result_sec_level_o = `SEC_LEVEL_LOW;
                            result_trust_o = `TrustDisable;
                            illegal_op_o = `True;
                        end else begin

                            result_o = op1_i + op2_i;
                            result_tag_o = op1_tag_i;

                            illegal_op_o = `False;
                        end
                    end else begin

                        if (is_r_sub) begin
                            result_o = op1_i - op2_i;
                        end else begin
                            result_o = op1_i + op2_i;
                        end
                        result_tag_o = `TagDisable;

                        illegal_op_o = `False;
                    end
                end

                else begin

                    if (op1_tag_i == `TagEnable && op2_tag_i == `TagDisable) begin
                        case (funct3)
                            `INST_SLL, `INST_SLLI: begin
                                result_o = op1_i << op2_i[4:0];
                                result_tag_o = `TagEnable;
                                illegal_op_o = `False;
                            end
                            `INST_SR: begin

                                if (funct7 == 7'b0000000)
                                    result_o = op1_i >> op2_i[4:0];
                                else
                                    result_o = ($signed(op1_i)) >>> op2_i[4:0];
                                result_tag_o = `TagEnable;
                                illegal_op_o = `False;
                            end
                            `INST_SRI: begin

                                if (inst_i[30] == 1'b0)
                                    result_o = op1_i >> op2_i[4:0];
                                else
                                    result_o = ($signed(op1_i)) >>> op2_i[4:0];
                                result_tag_o = `TagEnable;
                                illegal_op_o = `False;
                            end
                            `INST_AND, `INST_ANDI, `INST_OR, `INST_ORI, `INST_XOR, `INST_XORI: begin

                                case (funct3)
                                    `INST_AND, `INST_ANDI: result_o = op1_i & op2_i;
                                    `INST_OR, `INST_ORI: result_o = op1_i | op2_i;
                                    `INST_XOR, `INST_XORI: result_o = op1_i ^ op2_i;
                                    default: result_o = op1_i;
                                endcase
                                result_tag_o = `TagEnable;
                                illegal_op_o = `False;
                            end
                            default: begin

                                result_o = op1_i;
                                result_tag_o = `TagEnable;
                                illegal_op_o = `False;
                            end
                        endcase
                    end

                    else if (op1_tag_i == `TagEnable && op2_tag_i == `TagEnable && safety_check_en_i) begin

                        result_o = `ZeroWord;
                        result_tag_o = `TagDisable;
                        illegal_op_o = `True;
                    end

                    else begin
                        case (funct3)
                            `INST_SLL, `INST_SLLI: result_o = op1_i << op2_i[4:0];
                            `INST_SR: begin
                                if (funct7 == 7'b0000000)
                                    result_o = op1_i >> op2_i[4:0];
                                else
                                    result_o = ($signed(op1_i)) >>> op2_i[4:0];
                            end
                            `INST_SRI: begin
                                if (inst_i[30] == 1'b0)
                                    result_o = op1_i >> op2_i[4:0];
                                else
                                    result_o = ($signed(op1_i)) >>> op2_i[4:0];
                            end
                            `INST_AND, `INST_ANDI: result_o = op1_i & op2_i;
                            `INST_OR, `INST_ORI: result_o = op1_i | op2_i;
                            `INST_XOR, `INST_XORI: result_o = op1_i ^ op2_i;
                            default: result_o = op1_i;
                        endcase
                        result_tag_o = op1_tag_i;
                        illegal_op_o = `False;
                    end
                end
            end

            `INST_TYPE_L, `INST_TYPE_S: begin

                if (safety_check_en_i && ptr_freed_i) begin

                    illegal_op_o = `True;
                    result_o = op1_i + op2_i;
                    result_tag_o = `TagDisable;
                    result_sec_level_o = op1_sec_level_i;
                    result_trust_o = op1_trust_i;
                end

                else if (opcode == `INST_TYPE_S && safety_check_en_i) begin

                    if (op1_tag_i == `TagEnable && op2_sec_level_i > op1_sec_level_i) begin

                        illegal_op_o = `True;
                        result_o = op1_i + op2_i;
                        result_tag_o = `TagDisable;
                        result_sec_level_o = op1_sec_level_i;
                        result_trust_o = op1_trust_i;
                    end

                    else if (op1_trust_i && !op2_trust_i) begin
                        illegal_op_o = `True;
                        result_o = op1_i + op2_i;
                        result_tag_o = `TagDisable;
                        result_sec_level_o = op1_sec_level_i;
                        result_trust_o = op1_trust_i;
                    end
                    else begin

                        if (op1_tag_i != `TagEnable && safety_check_en_i) begin
                            illegal_op_o = `True;
                            result_o = op1_i + op2_i;
                            result_tag_o = `TagDisable;
                            result_sec_level_o = op1_sec_level_i;
                            result_trust_o = op1_trust_i;
                        end else begin

                            illegal_op_o = `False;
                            result_o = op1_i + op2_i;
                            result_tag_o = `TagDisable;

                        end
                end
                end else if (opcode == `INST_TYPE_L) begin

                    if (op1_tag_i != `TagEnable && safety_check_en_i) begin

                        illegal_op_o = `True;
                        result_o = op1_i + op2_i;
                        result_tag_o = `TagDisable;
                        result_sec_level_o = op1_sec_level_i;
                        result_trust_o = op1_trust_i;
                    end else begin

                        illegal_op_o = `False;
                        result_o = op1_i + op2_i;
                        result_tag_o = `TagDisable;

                    end
                end
            end

            `INST_TYPE_B: begin


                if (op1_tag_i == `TagEnable && op2_tag_i == `TagEnable) begin

                    result_o = (op1_i == op2_i) ? `ZeroWord : 32'h1;
                    result_tag_o = `TagDisable;
                    illegal_op_o = `False;
                end else if ((op1_tag_i == `TagEnable && op2_tag_i == `TagDisable) ||
                           (op1_tag_i == `TagDisable && op2_tag_i == `TagEnable)) begin

                    result_o = `ZeroWord;
                    result_tag_o = `TagDisable;
                    illegal_op_o = safety_check_en_i ? `True : `False;
                end else begin

                    result_o = (op1_i == op2_i) ? `ZeroWord : 32'h1;
                    result_tag_o = `TagDisable;
                    illegal_op_o = `False;
                end
            end

            default: begin

                result_o = `ZeroWord;
                result_tag_o = `TagDisable;
                illegal_op_o = `False;
            end
        endcase
    end

endmodule
