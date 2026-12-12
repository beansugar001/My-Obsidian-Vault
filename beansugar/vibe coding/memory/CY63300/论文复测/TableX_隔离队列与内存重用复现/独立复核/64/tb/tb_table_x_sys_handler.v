`timescale 1ns / 1ps
`include "defines.v"

/* Tests mcu_security_system (memory_security_instruction_handler + mcu_memory_security)
 * Measures handler-wrapped instruction latency AND empirically tests Double Free handshake deadlock!
 */
module tb_table_x_sys_handler;
    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg [31:0] instruction_i = 32'h0;
    reg instruction_valid_i = 1'b0;
    reg [31:0] rs1_data_i = 32'h0;
    reg [31:0] rs2_data_i = 32'h0;
    reg [`TAG_WIDTH-1:0] rs1_tag_i = 4'h0;
    reg [`TAG_WIDTH-1:0] rs2_tag_i = 4'h0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h20007FF0;
    reg [`ADDR_WIDTH-1:0] ptr_query_addr_i = 32'h0;
    reg ptr_query_en_i = 1'b0;

    wire [31:0] result_o;
    wire [`TAG_WIDTH-1:0] result_tag_o;
    wire result_valid_o;
    wire exception_o;
    wire [3:0] exception_code_o;
    wire stack_overflow_o;
    wire ptr_freed_o;
    wire [`GEN_WIDTH-1:0] ptr_gen_o;

    mcu_security_system dut (
        .clk(clk), .rst_n(rst_n),
        .instruction_i(instruction_i), .instruction_valid_i(instruction_valid_i),
        .rs1_data_i(rs1_data_i), .rs2_data_i(rs2_data_i),
        .rs1_tag_i(rs1_tag_i), .rs2_tag_i(rs2_tag_i),
        .stack_ptr_i(stack_ptr_i),
        .result_o(result_o), .result_tag_o(result_tag_o),
        .result_valid_o(result_valid_o), .exception_o(exception_o),
        .exception_code_o(exception_code_o), .stack_overflow_o(stack_overflow_o),
        .ptr_freed_o(ptr_freed_o), .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(ptr_query_addr_i), .ptr_query_en_i(ptr_query_en_i)
    );

    always #5 clk = ~clk;

    localparam [31:0] INST_HALLOC = {7'h0, 5'h2, 5'h1, 3'b001, 5'h3, 7'b0001011};
    localparam [31:0] INST_HFREE  = {7'h0, 5'h0, 5'h1, 3'b010, 5'h0, 7'b0001011};

    task exec_inst(
        input [31:0] inst, input [31:0] r1, input [31:0] r2,
        output integer cyc, output reg done_ok, output reg exc, output [3:0] exc_code, output [31:0] res
    );
        begin
            @(negedge clk);
            instruction_i = inst; rs1_data_i = r1; rs2_data_i = r2;
            instruction_valid_i = 1'b1;
            @(posedge clk); #1;
            instruction_valid_i = 1'b0;
            cyc = 1;
            while (!result_valid_o && cyc < 150) begin
                @(posedge clk); #1;
                cyc = cyc + 1;
            end
            done_ok = result_valid_o;
            exc = exception_o;
            exc_code = exception_code_o;
            res = result_o;
            @(posedge clk); #1;
        end
    endtask

    integer cyc, i;
    reg done_ok, exc;
    reg [3:0] exc_code;
    reg [31:0] res;
    reg [31:0] A [0:10];
    reg [1023:0] vcd_path;

    initial begin
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_table_x_sys_handler);
        end

        $display("=== SYS_HANDLER: mcu_security_system (Handler + HAT) Latency & Error Handshake ===");
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (260) @(posedge clk);

        /* 1. Alloc A0..A8 through instruction handler */
        for (i = 0; i < 9; i = i + 1) begin
            exec_inst(INST_HALLOC, 32'd64, 32'h1, cyc, done_ok, exc, exc_code, res);
            A[i] = res;
            $display("  SYS_HALLOC A%0d: done=%b exc=%b ec=0x%x addr=0x%08x cycles=%0d", i, done_ok, exc, exc_code, res, cyc);
        end

        /* 2. Free A0..A7 (fill quarantine) */
        for (i = 0; i < 8; i = i + 1) begin
            exec_inst(INST_HFREE, A[i], 32'h0, cyc, done_ok, exc, exc_code, res);
            $display("  SYS_HFREE  A%0d: done=%b exc=%b ec=0x%x cycles=%0d", i, done_ok, exc, exc_code, cyc);
        end

        /* 3. Free A8 (9th free - eviction) */
        exec_inst(INST_HFREE, A[8], 32'h0, cyc, done_ok, exc, exc_code, res);
        $display("  SYS_HFREE  A8 (evict): done=%b exc=%b ec=0x%x cycles=%0d", done_ok, exc, exc_code, cyc);

        /* 4. Realloc after eviction */
        exec_inst(INST_HALLOC, 32'd64, 32'h2, cyc, done_ok, exc, exc_code, res);
        $display("  SYS_REALLOC: done=%b exc=%b ec=0x%x addr=0x%08x cycles=%0d", done_ok, exc, exc_code, res, cyc);

        /* 5. Double Free handshake test (fresh reset -> alloc -> free -> free again) */
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1; repeat (260) @(posedge clk);
        exec_inst(INST_HALLOC, 32'd64, 32'h1, cyc, done_ok, exc, exc_code, res); A[0] = res;
        exec_inst(INST_HFREE,  A[0],   32'h0, cyc, done_ok, exc, exc_code, res);
        exec_inst(INST_HFREE,  A[0],   32'h0, cyc, done_ok, exc, exc_code, res);
        if (!done_ok) begin
            $display("  SYS_DF_RESULT: DEADLOCK_TIMEOUT cycles=%0d handler_state=%0d hat_state=%0d hat_err=%b hat_ec=0x%x hat_valid=%b",
                     cyc, dut.inst_handler.state, dut.mem_security.state,
                     dut.mem_security.error_o, dut.mem_security.error_type_o, dut.mem_security.valid_o);
        end else begin
            $display("  SYS_DF_RESULT: COMPLETED done=%b exc=%b ec=0x%x cycles=%0d", done_ok, exc, exc_code, cyc);
        end

        $finish;
    end
endmodule
