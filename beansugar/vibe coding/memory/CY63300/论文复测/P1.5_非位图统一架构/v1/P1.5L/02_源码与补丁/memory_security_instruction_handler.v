`include "defines.v"

module memory_security_instruction_handler (
    input wire clk,
    input wire rst_n,


    input wire [31:0] instruction_i,
    input wire instruction_valid_i,


    input wire [31:0] rs1_data_i,
    input wire [31:0] rs2_data_i,
    input wire [`TAG_WIDTH-1:0] rs1_tag_i,
    input wire [`TAG_WIDTH-1:0] rs2_tag_i,


    output reg security_enable_o,
    output reg [2:0] security_operation_o,
    output reg [`ADDR_WIDTH-1:0] security_addr_o,
    output reg [`SIZE_WIDTH-1:0] security_size_o,
    output reg [`TAG_WIDTH-1:0] security_tag_o,
    input wire security_valid_i,
    input wire security_error_i,
    input wire [`ADDR_WIDTH-1:0] security_alloc_addr_i,


    output reg [31:0] result_o,
    output reg [`TAG_WIDTH-1:0] result_tag_o,
    output reg result_valid_o,
    output reg exception_o,
    output reg [3:0] exception_code_o
);


    wire [6:0] opcode = instruction_i[6:0];
    wire [2:0] funct3 = instruction_i[14:12];
    wire [6:0] funct7 = instruction_i[31:25];
    wire [4:0] rd = instruction_i[11:7];
    wire [4:0] rs1 = instruction_i[19:15];
    wire [4:0] rs2 = instruction_i[24:20];
    wire [11:0] imm = instruction_i[31:20];


    parameter CUSTOM_OPCODE = 7'b0001011;
    parameter FUNCT3_HALLOC = 3'b001;
    parameter FUNCT3_HFREE = 3'b010;
    parameter FUNCT3_STACK_CHECK = 3'b100;
    parameter FUNCT3_SET_HBR = 3'b101;
    parameter FUNCT3_SET_SBR = 3'b110;
    parameter FUNCT3_GET_MASR = 3'b111;


    reg [2:0] state;
    parameter IDLE = 3'b000,
              DECODE = 3'b001,
              EXECUTE = 3'b010,
              WAIT_RESULT = 3'b011,
              COMPLETE = 3'b100;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
            security_enable_o <= 1'b0;
            security_operation_o <= 3'b000;
            security_addr_o <= 32'h0;
            security_size_o <= 16'h0;
            security_tag_o <= 4'h0;
            result_o <= 32'h0;
            result_tag_o <= 4'h0;
            result_valid_o <= 1'b0;
            exception_o <= 1'b0;
            exception_code_o <= 4'h0;
        end else begin
            case (state)
                IDLE: begin
                    result_valid_o <= 1'b0;
                    exception_o <= 1'b0;
                    security_enable_o <= 1'b0;

                    if (instruction_valid_i) begin
                        state <= DECODE;
                    end
                end

                DECODE: begin
                    if (opcode == CUSTOM_OPCODE) begin
                        case (funct3)
                            FUNCT3_HALLOC: begin


                                security_operation_o <= `OP_HALLOC;
                                security_size_o <= rs1_data_i[15:0];
                                security_tag_o <= rs2_data_i[3:0];
                                security_addr_o <= 32'h0;
                                state <= EXECUTE;
                            end

                            FUNCT3_HFREE: begin


                                security_operation_o <= `OP_HFREE;
                                security_addr_o <= rs1_data_i;
                                security_size_o <= 16'h0;
                                security_tag_o <= 4'h0;
                                state <= EXECUTE;
                            end

                            FUNCT3_STACK_CHECK: begin


                                security_operation_o <= `OP_STACK_CHECK;
                                security_addr_o <= rs1_data_i;
                                security_size_o <= 16'h0;
                                security_tag_o <= 4'h0;
                                state <= EXECUTE;
                            end

                            FUNCT3_SET_HBR: begin


                                result_o <= 32'h1;
                                result_tag_o <= 4'h0;
                                result_valid_o <= 1'b1;
                                state <= COMPLETE;
                            end

                            FUNCT3_SET_SBR: begin


                                result_o <= 32'h1;
                                result_tag_o <= 4'h0;
                                result_valid_o <= 1'b1;
                                state <= COMPLETE;
                            end

                            FUNCT3_GET_MASR: begin


                                result_o <= 32'h0;
                                result_tag_o <= 4'h0;
                                result_valid_o <= 1'b1;
                                state <= COMPLETE;
                            end

                            default: begin
                                exception_o <= 1'b1;
                                exception_code_o <= 4'h1;
                                state <= COMPLETE;
                            end
                        endcase
                    end else begin

                        state <= IDLE;
                    end
                end

                EXECUTE: begin
                    security_enable_o <= 1'b1;
                    state <= WAIT_RESULT;
                end

                WAIT_RESULT: begin
                    /* REV4a: Deassert security_enable_o after 1-cycle pulse to prevent phantom re-trigger */
                    security_enable_o <= 1'b0;
                    /* REV4b: Exit WAIT_RESULT on EITHER security_valid_i OR security_error_i (prevents deadlock) */
                    if (security_valid_i || security_error_i) begin
                        if (security_error_i) begin
                            exception_o <= 1'b1;
                            exception_code_o <= 4'h2;
                        end else begin
                            case (security_operation_o)
                                `OP_HALLOC: begin
                                    result_o <= security_alloc_addr_i;
                                    result_tag_o <= 4'h1;
                                end
                                `OP_HFREE: begin
                                    result_o <= 32'h1;
                                    result_tag_o <= 4'h0;
                                end
                                `OP_STACK_CHECK: begin
                                    result_o <= 32'h1;
                                    result_tag_o <= 4'h0;
                                end
                                default: begin
                                    result_o <= 32'h0;
                                    result_tag_o <= 4'h0;
                                end
                            endcase
                        end
                        result_valid_o <= 1'b1;
                        state <= COMPLETE;
                    end
                end

                COMPLETE: begin
                    security_enable_o <= 1'b0;
                    result_valid_o    <= 1'b0;
                    exception_o       <= 1'b0;
                    state             <= IDLE;
                end

                default: begin
                    state <= IDLE;
                end
            endcase
        end
    end

endmodule
