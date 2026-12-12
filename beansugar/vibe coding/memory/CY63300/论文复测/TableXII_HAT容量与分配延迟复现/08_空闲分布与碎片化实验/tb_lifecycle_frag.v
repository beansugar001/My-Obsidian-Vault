`timescale 1ns / 1ps
`include "defines.v"

`ifndef CAP
`define CAP 256
`endif

/* Phase 7 (Distributions #5 & #9): Pure OP_HALLOC + OP_HFREE real lifecycle fragmentation & steady-state TB.
 * Zero snapshots — every single slot transition goes through real V3 quarantine + FIFO eviction!
 * Note: Because depth-8 quarantine holds up to 8 HAT slots, steady-state with full quarantine caps live_count at CAP-8.
 */
module tb_lifecycle_frag;
    localparam integer CAP_N = `CAP;

    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg enable_i = 1'b0;
    reg [2:0] operation_i = 3'b000;
    reg [31:0] addr_i = 32'h0;
    reg [15:0] size_i = 16'd64;
    reg [3:0]  tag_i  = 4'h1;

    wire [31:0] alloc_addr_o;
    wire valid_o, error_o, so_o, pf_o;
    wire [3:0] errc_o;
    wire [15:0] pgen_o;

    mcu_memory_security #(.HAT_ENTRIES(CAP_N), .POOL_BLOCKS(CAP_N)) dut (
        .clk(clk), .rst_n(rst_n),
        .enable_i(enable_i), .operation_i(operation_i),
        .addr_i(addr_i), .size_i(size_i), .tag_i(tag_i),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(alloc_addr_o), .valid_o(valid_o),
        .error_o(error_o), .error_type_o(errc_o),
        .stack_overflow_o(so_o),
        .ptr_freed_o(pf_o), .ptr_gen_o(pgen_o),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );

    always #5 clk = ~clk;

    reg [31:0] live_list [0:1023];
    integer live_n, target_m, n_rounds, seed, r, idx, lat, ok_cnt, err_cnt, sum_lat, min_lat, max_lat;
    reg [31:0] tmp_addr;
    reg op_ok;

    task automatic do_halloc(output reg ok, output [31:0] out_a, output integer cyc);
    begin
        @(negedge clk);
        operation_i = `OP_HALLOC; addr_i = 32'h0; size_i = 16'd64; tag_i = 4'h1; enable_i = 1'b1;
        @(posedge clk); #1; enable_i = 1'b0;
        cyc = 1;
        while (!valid_o && !error_o && cyc < (CAP_N + 64)) begin @(posedge clk); #1; cyc = cyc + 1; end
        ok = valid_o && !error_o;
        out_a = alloc_addr_o;
        @(posedge clk); #1;
    end
    endtask

    task automatic do_hfree(input [31:0] a, output reg ok, output integer cyc);
    begin
        @(negedge clk);
        operation_i = `OP_HFREE; addr_i = a; size_i = 16'h0; tag_i = 4'h0; enable_i = 1'b1;
        @(posedge clk); #1; enable_i = 1'b0;
        cyc = 1;
        while (!valid_o && !error_o && cyc < (CAP_N + 64)) begin @(posedge clk); #1; cyc = cyc + 1; end
        ok = valid_o && !error_o;
        @(posedge clk); #1;
    end
    endtask

    initial begin
        if (!$value$plusargs("TARGET_M=%d", target_m)) target_m = CAP_N / 2;
        if (!$value$plusargs("ROUNDS=%d", n_rounds)) n_rounds = 200;
        if (!$value$plusargs("SEED=%d", seed)) seed = 12345;

        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (CAP_N + 12) @(posedge clk);

        /* Step 1: Allocate target_m + 9 objects (capped at CAP_N) so we can prime depth-8 quarantine + 1 free slot */
        live_n = 0;
        for (r = 0; r < (target_m + 9) && r < CAP_N; r = r + 1) begin
            do_halloc(op_ok, tmp_addr, lat);
            if (op_ok) begin
                live_list[live_n] = tmp_addr;
                live_n = live_n + 1;
            end
        end

        /* Step 2: Free pseudo-random live objects down to target_m (filling quarantine to 8 & creating real holes) */
        while (live_n > target_m) begin
            seed = (seed * 1103515245 + 12345) & 32'h7fffffff;
            idx = seed % live_n;
            do_hfree(live_list[idx], op_ok, lat);
            if (op_ok) begin
                live_list[idx] = live_list[live_n - 1];
                live_n = live_n - 1;
            end
        end

        /* Step 3: Warm up 32 steady-state alloc/free pairs so quarantine & holes reach true steady state */
        for (r = 0; r < 32; r = r + 1) begin
            do_halloc(op_ok, tmp_addr, lat);
            if (op_ok) begin
                live_list[live_n] = tmp_addr;
                live_n = live_n + 1;
                seed = (seed * 1103515245 + 12345) & 32'h7fffffff;
                idx = seed % live_n;
                do_hfree(live_list[idx], op_ok, lat);
                if (op_ok) begin
                    live_list[idx] = live_list[live_n - 1];
                    live_n = live_n - 1;
                end
            end
        end

        /* Step 4: Measure n_rounds real steady-state halloc at live_count == target_m */
        ok_cnt = 0; err_cnt = 0; sum_lat = 0; min_lat = 999999; max_lat = 0;
        for (r = 0; r < n_rounds; r = r + 1) begin
            do_halloc(op_ok, tmp_addr, lat);
            if (op_ok) begin
                ok_cnt = ok_cnt + 1;
                sum_lat = sum_lat + lat;
                if (lat < min_lat) min_lat = lat;
                if (lat > max_lat) max_lat = lat;
                $display("LC_SAMPLE,%0d,%0d,%0d,%0d,%0d,%0d", CAP_N, target_m, r, dut.live_count - 1, dut.quarantine_count, lat);
                live_list[live_n] = tmp_addr;
                live_n = live_n + 1;
                /* Free 1 random object to maintain steady-state live_count == target_m */
                seed = (seed * 1103515245 + 12345) & 32'h7fffffff;
                idx = seed % live_n;
                do_hfree(live_list[idx], op_ok, lat);
                if (op_ok) begin
                    live_list[idx] = live_list[live_n - 1];
                    live_n = live_n - 1;
                end
            end else begin
                err_cnt = err_cnt + 1;
                $display("LC_ERR,%0d,%0d,%0d,0x%x,%0d,%0d", CAP_N, target_m, r, errc_o, dut.live_count, dut.quarantine_count);
            end
        end

        $display("LC_SUMMARY,cap=%0d,target_m=%0d,ok=%0d,err=%0d,mean=%.4f,min=%0d,max=%0d,qcnt=%0d",
            CAP_N, target_m, ok_cnt, err_cnt,
            (ok_cnt > 0) ? ((sum_lat * 1.0) / ok_cnt) : -1.0,
            (ok_cnt > 0) ? min_lat : -1,
            (ok_cnt > 0) ? max_lat : -1,
            dut.quarantine_count);
        $finish;
    end
endmodule
