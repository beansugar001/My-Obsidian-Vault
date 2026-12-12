`timescale 1ns / 1ps
`include "defines.v"

/* Phase 1 (Exp A2): Single-variable proof on V1 (ONLY memory_pool_bitmap expanded 32->256).
 * Proves 32-bit bitmap was direct cause of 33rd failure, and exposes 8-bit mem_alloc_status_reg wrap at 256.
 */
module tb_v1_bitmap_only;
    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg enable_i = 1'b0;
    reg [2:0] operation_i = 3'b000;
    reg [`ADDR_WIDTH-1:0] addr_i = 32'h0;
    reg [`SIZE_WIDTH-1:0] size_i = 16'h0;
    reg [`TAG_WIDTH-1:0]  tag_i  = 4'h0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h20007FF0;

    wire [`ADDR_WIDTH-1:0] alloc_addr_o;
    wire valid_o, error_o, stack_overflow_o, ptr_freed_o;
    wire [3:0] error_type_o;
    wire [`GEN_WIDTH-1:0] ptr_gen_o;

    mcu_memory_security dut (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i),
        .stack_ptr_i(stack_ptr_i),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o),
        .error_o(error_o), .error_type_o(error_type_o),
        .stack_overflow_o(stack_overflow_o),
        .ptr_freed_o(ptr_freed_o), .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );

    always #5 clk = ~clk;

    integer i, lat, ok_cnt, err_cnt;
    initial begin
        ok_cnt = 0; err_cnt = 0;
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (260) @(posedge clk);

        for (i = 1; i <= 260; i = i + 1) begin
            @(negedge clk);
            operation_i = `OP_HALLOC; size_i = 16'd64; tag_i = 4'h1; enable_i = 1'b1;
            @(posedge clk); #1;
            enable_i = 1'b0;
            lat = 1;
            while (!valid_o && !error_o && lat < 600) begin
                @(posedge clk); #1;
                lat = lat + 1;
            end
            if (valid_o) ok_cnt = ok_cnt + 1;
            if (error_o) err_cnt = err_cnt + 1;
            if (i == 1 || i == 32 || i == 33 || i == 128 || i == 192 || i == 230 || i == 253 || i == 255 || i == 256 || i == 257 || i == 260) begin
                $display("V1_MILESTONE,seq=%0d,valid=%b,error=%b,err_code=0x%x,addr=0x%08x,status_lo8=%0d,lat=%0d",
                    i, valid_o, error_o, error_type_o, alloc_addr_o, dut.mem_alloc_status_reg[7:0], lat);
            end
            @(posedge clk); #1;
        end
        $display("V1_SUMMARY,ok_cnt=%0d,err_cnt=%0d", ok_cnt, err_cnt);
        $finish;
    end
endmodule
