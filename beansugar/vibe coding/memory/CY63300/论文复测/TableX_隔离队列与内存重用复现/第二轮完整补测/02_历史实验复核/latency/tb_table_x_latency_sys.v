`timescale 1ns / 1ps
`include "defines.v"

/* Phase 4B: Handler-Wrapped mcu_security_system Cycle Latency Benchmark
 * Same exact protocol as tb_table_x_latency_mod.v, measuring instruction-handler-level latency
 * (IDLE -> DECODE -> EXECUTE -> WAIT_RESULT -> COMPLETE).
 */
module tb_table_x_latency_sys;
    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg [31:0] instruction_i = 32'h0;
    reg instruction_valid_i = 1'b0;
    reg [31:0] rs1_data_i = 32'h0;
    reg [31:0] rs2_data_i = 32'h0;
    reg [`TAG_WIDTH-1:0] rs1_tag_i = 4'h0;
    reg [`TAG_WIDTH-1:0] rs2_tag_i = 4'h0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h20007FF0;

    wire [31:0] result_o;
    wire [`TAG_WIDTH-1:0] result_tag_o;
    wire result_valid_o, exception_o, stack_overflow_o, ptr_freed_o;
    wire [3:0] exception_code_o;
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
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );

    always #5 clk = ~clk;

    localparam [31:0] INST_HALLOC = {7'h0, 5'h2, 5'h1, 3'b001, 5'h3, 7'b0001011};
    localparam [31:0] INST_HFREE  = {7'h0, 5'h0, 5'h1, 3'b010, 5'h0, 7'b0001011};

    task hard_reset;
        begin
            instruction_valid_i = 1'b0; instruction_i = 32'h0; rs1_data_i = 32'h0; rs2_data_i = 32'h0;
            rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
            repeat (260) @(posedge clk);
        end
    endtask

    task exec_inst(
        input [31:0] inst, input [31:0] r1, input [31:0] r2,
        output integer lat, output reg ok, output reg err, output [3:0] ec, output [31:0] res
    );
        begin
            @(negedge clk);
            instruction_i = inst; rs1_data_i = r1; rs2_data_i = r2;
            instruction_valid_i = 1'b1;
            @(posedge clk); #1;
            instruction_valid_i = 1'b0;
            lat = 1;
            while (!result_valid_o && lat < 150) begin
                @(posedge clk); #1;
                lat = lat + 1;
            end
            ok = result_valid_o && !exception_o;
            err = exception_o || !result_valid_o;
            ec = result_valid_o ? exception_code_o : 4'hF; /* 0xF = deadlock timeout */
            res = result_o;
            @(posedge clk); #1;
        end
    endtask

    integer t, i, lat;
    reg ok, err;
    reg [3:0] ec;
    reg [31:0] res, xaddr;
    reg [31:0] A [0:10];

    initial begin
        $display("LAT_HEADER,stage,idx,cycles,valid,error,err_code,addr");

        for (t = 0; t < 20; t = t + 1) begin
            hard_reset();
            for (i = 0; i < 9; i = i + 1) begin
                exec_inst(INST_HALLOC, 32'd16, 32'h1, lat, ok, err, ec, res);
                A[i] = res;
                $display("LAT,init_alloc,%0d,%0d,%b,%b,0x%x,0x%08x", t*9 + i, lat, ok, err, ec, res);
            end
            for (i = 0; i < 8; i = i + 1) begin
                exec_inst(INST_HFREE, A[i], 32'h0, lat, ok, err, ec, res);
                $display("LAT,fill_free_A0_A7,%0d,%0d,%b,%b,0x%x,0x%08x", t*8 + i, lat, ok, err, ec, A[i]);
            end
            exec_inst(INST_HFREE, A[8], 32'h0, lat, ok, err, ec, res);
            $display("LAT,evict_free_A8,%0d,%0d,%b,%b,0x%x,0x%08x", t, lat, ok, err, ec, A[8]);

            exec_inst(INST_HALLOC, 32'd16, 32'h2, lat, ok, err, ec, res);
            $display("LAT,reuse_alloc_A0,%0d,%0d,%b,%b,0x%x,0x%08x", t, lat, ok, err, ec, res);
        end

        /* Steady-state quarantine_long_run */
        hard_reset();
        for (i = 0; i < 9; i = i + 1) begin
            exec_inst(INST_HALLOC, 32'd16, 32'h1, lat, ok, err, ec, res);
            A[i] = res;
        end
        for (i = 0; i < 9; i = i + 1) begin
            exec_inst(INST_HFREE, A[i], 32'h0, lat, ok, err, ec, res);
        end
        for (i = 0; i < 16; i = i + 1) begin
            exec_inst(INST_HALLOC, 32'd16, 32'h1, lat, ok, err, ec, xaddr);
            exec_inst(INST_HFREE, xaddr, 32'h0, lat, ok, err, ec, res);
        end
        for (i = 0; i < 200; i = i + 1) begin
            exec_inst(INST_HALLOC, 32'd16, 32'h1, lat, ok, err, ec, xaddr);
            $display("LAT,steady_alloc,%0d,%0d,%b,%b,0x%x,0x%08x", i, lat, ok, err, ec, xaddr);
            exec_inst(INST_HFREE, xaddr, 32'h0, lat, ok, err, ec, res);
            $display("LAT,steady_free,%0d,%0d,%b,%b,0x%x,0x%08x", i, lat, ok, err, ec, xaddr);
        end

        $finish;
    end
endmodule
