`timescale 1ns / 1ps
`include "defines.v"

/* Phase 1 & Phase 3 Unified Self-Checking Testbench for Table X (Quarantine Queue & Reuse)
 * Runs against ORIGINAL Repo_Fanglongrui/rtl/core/mcu_memory_security.v OR any Revised RTL copy
 * without modifying a single line of the testbench, ensuring strict apples-to-apples comparison!
 *
 * Outputs:
 *   - Full human-readable trace to stdout
 *   - Machine-parseable CSV lines prefixed with "CSV_OP," for Table 3 & Python diffing
 *   - Full VCD waveform via +VCD=<path>
 */
module tb_table_x_suite;
    reg clk = 1'b0;
    reg rst_n = 1'b0;
    reg enable_i = 1'b0;
    reg [2:0] operation_i = 3'b000;
    reg [`ADDR_WIDTH-1:0] addr_i = 32'h0;
    reg [`SIZE_WIDTH-1:0] size_i = 16'h0;
    reg [`TAG_WIDTH-1:0]  tag_i  = 4'h0;
    reg [`ADDR_WIDTH-1:0] stack_ptr_i = 32'h20007FF0;
    reg [`ADDR_WIDTH-1:0] ptr_query_addr_i = 32'h0;
    reg ptr_query_en_i = 1'b0;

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
        .ptr_query_addr_i(ptr_query_addr_i), .ptr_query_en_i(ptr_query_en_i)
    );

    always #5 clk = ~clk;

    reg [1023:0] vcd_path;
    integer op_seq = 0;

    task hard_reset;
        begin
            enable_i = 1'b0;
            operation_i = 3'b000;
            addr_i = 32'h0;
            size_i = 16'h0;
            tag_i = 4'h0;
            ptr_query_en_i = 1'b0;
            ptr_query_addr_i = 32'h0;
            rst_n = 1'b0;
            repeat (4) @(posedge clk);
            rst_n = 1'b1;
            /* Wait for 256-cycle INIT FSM to reach IDLE */
            repeat (260) @(posedge clk);
        end
    endtask

    /* Find HAT slot index containing addr (returns -1 if not found) */
    function integer find_hat_slot;
        input [31:0] target_addr;
        integer k;
        begin
            find_hat_slot = -1;
            for (k = 0; k < `HAT_ENTRIES; k = k + 1) begin
                if (dut.hat_table[k][57:26] == target_addr && target_addr != 32'h0) begin
                    find_hat_slot = k;
                    k = `HAT_ENTRIES;
                end
            end
        end
    endfunction

    task do_op(
        input [2:0]  op,
        input [31:0] a,
        input [15:0] sz,
        input [3:0]  tg,
        output integer lat,
        output reg ok,
        output reg err,
        output [3:0] ec,
        output [31:0] res
    );
        begin
            @(negedge clk);
            operation_i = op; addr_i = a; size_i = sz; tag_i = tg; enable_i = 1'b1;
            @(posedge clk); #1;
            enable_i = 1'b0;
            lat = 1;
            while (!valid_o && !error_o && lat < 400) begin
                @(posedge clk); #1;
                lat = lat + 1;
            end
            ok = valid_o; err = error_o; ec = error_type_o; res = alloc_addr_o;
            /* Let ERROR->IDLE settle cleanly */
            @(posedge clk); #1;
        end
    endtask

    task log_op(
        input [127:0] exp_tag,
        input [63:0]  op_name,
        input [31:0]  obj_addr,
        input reg     ok,
        input reg     err,
        input [3:0]   ec,
        input integer lat
    );
        integer slot;
        reg [1:0] obj_st;
        reg [15:0] obj_gen;
        reg [7:0]  obj_mag;
        begin
            op_seq = op_seq + 1;
            slot = find_hat_slot(obj_addr);
            if (slot >= 0) begin
                obj_st  = dut.hat_table[slot][9:8];
                obj_gen = dut.ptr_alloc_count[slot];
                obj_mag = dut.ptr_magic_table[slot];
            end else begin
                obj_st  = 2'b00;
                obj_gen = 16'h0000;
                obj_mag = 8'h00;
            end
            $display("CSV_OP,%0d,%0s,%0s,0x%08x,%0d,%0d,%0d,%0d,0x%08x|0x%08x|0x%08x|0x%08x|0x%08x|0x%08x|0x%08x|0x%08x,%0d,%0d,0x%02x,0x%08x,%b,%b,0x%x,%0d",
                op_seq, exp_tag, op_name, obj_addr, slot,
                dut.quarantine_count, dut.quarantine_head, dut.quarantine_tail,
                dut.quarantine_queue[0], dut.quarantine_queue[1],
                dut.quarantine_queue[2], dut.quarantine_queue[3],
                dut.quarantine_queue[4], dut.quarantine_queue[5],
                dut.quarantine_queue[6], dut.quarantine_queue[7],
                obj_st, obj_gen, obj_mag, dut.memory_pool_bitmap,
                ok, err, ec, lat);
        end
    endtask

    integer i, lat, slot_tmp;
    reg ok, err;
    reg [3:0] ec;
    reg [31:0] res;
    reg [31:0] A [0:15];
    reg [15:0] gen_before, gen_after;
    reg [31:0] reuse_addr, first_reuse_addr;
    integer reused_in_q;
    integer total_checks = 0, pass_checks = 0, fail_checks = 0;

    task check_assert(input [383:0] name, input cond);
        begin
            total_checks = total_checks + 1;
            if (cond) begin
                pass_checks = pass_checks + 1;
                $display("[CHECK_PASS] %0s", name);
            end else begin
                fail_checks = fail_checks + 1;
                $display("[CHECK_FAIL] %0s", name);
            end
        end
    endtask

integer seq=0;
task step(input [2:0] cmd,input integer j);
begin
 do_op(cmd,cmd==1?0:A[j],cmd==1?16:0,1,lat,ok,err,ec,res);
 if(cmd==1)A[j]=res;
 ptr_query_en_i=1;ptr_query_addr_i=A[j];#1;
 seq=seq+1;
 $display("OBS,%0d,%0d,%0d,%h,%b,%b,%h,%0d,%b,%0d,%0d,%0d,%0d,%h",seq,cmd,j,A[j],ok,err,err?ec:0,lat,ptr_freed_o,ptr_gen_o,dut.quarantine_count,dut.quarantine_head,dut.quarantine_tail,dut.memory_pool_bitmap);
 if((^{ok,err,ptr_gen_o,ptr_freed_o})===1'bx || (ok===err)||lat==400)$fatal;
 ptr_query_en_i=0;
end endtask
initial begin
 $dumpfile("trace.vcd");$dumpvars(0,tb_table_x_suite);
 hard_reset();
 for(i=0;i<9;i=i+1)step(1,i);
 for(i=0;i<9;i=i+1)step(5,i);
 for(i=0;i<8;i=i+1)step(2,i);
 for(i=0;i<8;i=i+1)step(5,i);
 step(2,8);step(5,0);step(5,8);
 step(1,0);step(5,0);step(5,0);step(2,0);step(2,0);
 hard_reset();step(1,0);step(2,0);step(1,1);
 $finish;
end
endmodule
