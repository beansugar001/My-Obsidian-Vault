`timescale 1ns/1ps
module tb_cap_bug_check;
    reg clk=0, rst=0, en=0, hat_found=0, ready_in=1;
    reg [31:0] qaddr=0, hbase=0;
    reg [15:0] hsize=16, hgen=1;
    reg [3:0] tag_in=4'h8;
    wire mc_hit, mc_stall, mc_refill_done, mc_freed, mc_life;
    wire [31:0] mc_base, mc_hit_cnt, mc_miss_cnt;
    wire [15:0] mc_size, mc_gen;
    always #5 clk = ~clk;
    metacache_t4 dut(
        .ready_in(ready_in), .tag_in(tag_in), .clk(clk), .rst(rst),
        .en_i(en), .is_ldmeta_i(1'b1), .query_addr_i(qaddr),
        .inv_en_i(1'b0), .inv_addr_i(32'd0),
        .realloc_inv_en_i(1'b0), .realloc_inv_addr_i(32'd0),
        .hat_found_i(hat_found), .hat_base_i(hbase), .hat_size_i(hsize),
        .hat_gen_i(hgen), .hat_freed_i(1'b0), .hat_life_i(1'b1),
        .mc_hit_o(mc_hit), .mc_stall_o(mc_stall), .mc_refill_done_o(mc_refill_done),
        .mc_base_o(mc_base), .mc_size_o(mc_size), .mc_gen_o(mc_gen),
        .mc_freed_o(mc_freed), .mc_life_o(mc_life),
        .mc_hit_cnt_o(mc_hit_cnt), .mc_miss_cnt_o(mc_miss_cnt)
    );
    integer k, hits_r1, hits_ws8, hits_ws4, timeout_cnt;
    task access_obj;
        input integer idx;
        begin
            qaddr = 32'h20000000 + (idx << 6);
            hbase = qaddr;
            hat_found = 1'b1;
            en = 1'b1;
            timeout_cnt = 0;
            @(posedge clk); #1;
            while (mc_stall === 1'b1 && timeout_cnt < 20) begin
                @(posedge clk); #1;
                timeout_cnt = timeout_cnt + 1;
            end
            en = 1'b0;
            @(posedge clk); #1;
        end
    endtask
    initial begin
        rst = 0; repeat(3) @(posedge clk); rst = 1; @(posedge clk); #1;
        // Phase A: Fill 4 objects and re-access 4 objects (all CAP>=4 must hit 4/4)
        for (k = 0; k < 4; k = k + 1) access_obj(k);
        hits_ws4 = mc_hit_cnt;
        for (k = 0; k < 4; k = k + 1) access_obj(k);
        hits_ws4 = mc_hit_cnt - hits_ws4;

        // Reset and Phase B: Fill 8 objects and re-access 8 objects (CAP=4 -> 0/8, CAP=8/16 -> 8/8)
        rst = 0; repeat(3) @(posedge clk); rst = 1; @(posedge clk); #1;
        for (k = 0; k < 8; k = k + 1) access_obj(k);
        hits_ws8 = mc_hit_cnt;
        for (k = 0; k < 8; k = k + 1) access_obj(k);
        hits_ws8 = mc_hit_cnt - hits_ws8;

        // Reset and Phase C: Fill 16 objects and re-access 16 objects (CAP=4/8 -> 0/16, CAP=16 -> 16/16)
        rst = 0; repeat(3) @(posedge clk); rst = 1; @(posedge clk); #1;
        for (k = 0; k < 16; k = k + 1) access_obj(k);
        hits_r1 = mc_hit_cnt;
        for (k = 0; k < 16; k = k + 1) access_obj(k);
        $display("CAP=%0d ws4_reaccess_hits=%0d/4 ws8_reaccess_hits=%0d/8 ws16_reaccess_hits=%0d/16 mc_hit_is_x=%0d",
            `CAP, hits_ws4, hits_ws8, mc_hit_cnt - hits_r1, (mc_hit === 1'bx ? 1 : 0));
        $finish;
    end
endmodule
