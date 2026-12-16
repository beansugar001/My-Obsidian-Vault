`timescale 1ns/1ps
`include "defines.v"

/* Full-CPU Table X Testbench (1,000 independent rounds x 10 timed ops = 10,000 ops/run):
 * - Runs real tinyriscv + untouched rib.v + 64KB ram + 16KB rom + 8-entry MetaCache + hat_core_param (16B blocks)
 * - Captures passive cycle-accurate timestamps for EVERY HFREE (A0..A7, A8) and reuse HALLOC:
 *     t_ex_start : instruction enters EX (alloc_ex / free_ex)
 *     t_req_acc  : HAT enable_i asserted
 *     t_hat_upd  : HAT valid_o / error_o asserted (state & quarantine FIFO updated)
 *     t_ex_done  : CPU finish_op asserted (pipeline unfreezes)
 *     t_commit   : next marker instruction (addi x28, x28, 1) enters EX after op completes
 * - Separately verifies and counts:
 *     alloc_err_cnt, fifo_order_err_cnt, uaf_det_cnt/uaf_att_cnt,
 *     gen_det_cnt/gen_att_cnt, sram_corrupt_cnt, new_rw_ok_cnt, xz_cnt
 */
module tb_table_x_fullcpu;
    reg clk = 1'b0;
    reg rst = 1'b0;
    always #5 clk = ~clk;

    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire        m0_req, m0_we, m0_tag_we;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] m1_addr, m1_rdata;
    wire        rib_hold;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    wire [31:0] s0_addr, s0_wdata, s0_rdata;
    wire        s0_we;
    wire [31:0] s1_addr, s1_wdata;
    wire        s1_we, s1_tag_we;
    wire [3:0]  s1_tag_o;
    wire [31:0] s2_addr, s2_wdata, s2_rdata;
    wire        s2_we;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s3_we, s4_we, s5_we, s6_we, s6_clr;

    reg [31:0] rom [0:4095];
    assign s0_rdata = rom[s0_addr[13:2]];

    wire [3:0] ram_tag_o;
    ram u_ram (
        .clk(clk), .rst(rst),
        .we_i(s2_we), .addr_i(s2_addr - 32'h20000000), .data_i(s2_wdata), .data_o(s2_rdata),
        .tag_we_i(1'b0), .tag_i(4'h0), .tag_o(ram_tag_o)
    );

    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(32'h0), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(4'h0), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(32'h0), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(32'h0), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(32'h0), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold),
        .s6_addr_o(s6_addr), .s6_data_o(s6_wdata), .s6_data_i(32'h0), .s6_we_o(s6_we),
        .s6_clear_o(s6_clr), .s6_ptr_id_o(s6_pid)
    );

    tinyriscv dut (
        .clk(clk), .rst(rst),
        .fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

    reg [1023:0] rom_path, csv_path, vcd_path, cfg_name;
    integer n_rounds, r, cyc, total_sim_cyc, fd, i, qk;
    integer alloc_err_cnt, fifo_err_cnt, uaf_att_cnt, uaf_det_cnt, gen_att_cnt, gen_det_cnt;
    integer sram_corrupt_cnt, new_rw_ok_cnt, xz_cnt, rounds_completed;

    wire [31:0] x31_val = dut.u_regs.regs[31];
    wire [31:0] x28_val = dut.u_regs.regs[28];
    wire [31:0] x25_val = dut.u_regs.regs[25]; /* A0_new */
    wire [31:0] x26_val = dut.u_regs.regs[26]; /* readback 1 (0xCAFEBABE) */
    wire [31:0] x27_val = dut.u_regs.regs[27]; /* readback 2 (0x55AA3344) */
    wire [31:0] x8_val  = dut.u_regs.regs[8];  /* A0_old */

    reg [31:0] cur_marker, prev_x28;
    reg        op_armed, op_seen_ex, op_seen_req, op_seen_hat, op_seen_done;
    integer    t_ex_start, t_req_acc, t_hat_upd, t_ex_done, t_commit;
    reg [31:0] op_ret_addr;
    reg [15:0] op_gen;
    integer    op_obj_idx;
    reg [7:0]  op_stage; /* "A", "B", "C" */
    integer    fifo_ok_now, alloc_ok_now;
    integer    uaf_seen_this_round, gen_seen_this_round;

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: missing +ROM"); $finish; end
        if (!$value$plusargs("CSV=%s", csv_path)) csv_path = "tx_ops.csv";
        if (!$value$plusargs("CFG=%s", cfg_name)) cfg_name = "v8a";
        if (!$value$plusargs("ROUNDS=%d", n_rounds)) n_rounds = 10;

        for (i = 0; i < 4096; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);

        fd = $fopen(csv_path, "w");
        $fwrite(fd, "round,stage,obj_idx,ex_start,req_acc,hat_upd,ex_done,commit_cyc,ex_lat,commit_lat,t1_hat_lat,full_vis_lat,q_occ,q_head,q_tail,fifo_ok,alloc_ok,ret_addr,gen_val\n");

        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_table_x_fullcpu);
        end

        alloc_err_cnt = 0; fifo_err_cnt = 0;
        uaf_att_cnt = 0; uaf_det_cnt = 0;
        gen_att_cnt = 0; gen_det_cnt = 0;
        sram_corrupt_cnt = 0; new_rw_ok_cnt = 0;
        xz_cnt = 0; rounds_completed = 0; total_sim_cyc = 0;

        for (r = 0; r < n_rounds; r = r + 1) begin
            if (r == 1 && $test$plusargs("VCD_ROUND0_ONLY")) $dumpoff;
            /* Clean hardware reset per independent round */
            rst = 1'b0;
            for (i = 0; i < 64; i = i + 1) u_ram._ram[i] = 32'h0;
            for (i = 0; i < 32; i = i + 1) dut.u_regs.regs[i] = 32'h0;
            repeat (4) @(negedge clk);
            rst = 1'b1;

            cur_marker = 32'h0; prev_x28 = 32'h0;
            op_armed = 0; op_seen_ex = 0; op_seen_req = 0; op_seen_hat = 0; op_seen_done = 0;
            uaf_seen_this_round = 0; gen_seen_this_round = 0;

            for (cyc = 1; cyc <= 2000; cyc = cyc + 1) begin
                @(posedge clk); #1;
                total_sim_cyc = total_sim_cyc + 1;
                if ((^{m0_req, m0_we, fault_o, dut.freeze}) === 1'bx) xz_cnt = xz_cnt + 1;

                /* Track hardware faults during UAF/GEN phases */
                if (fault_o) begin
                    if (x31_val == 32'd19 || x31_val == 32'd21) begin
                        if (fault_code_o == `ERR_USE_AFTER_FREE) uaf_seen_this_round = uaf_seen_this_round + 1;
                    end else if (x31_val == 32'd31) begin
                        if (fault_code_o == `ERR_GEN_MISMATCH) gen_seen_this_round = gen_seen_this_round + 1;
                    end
                end

                /* Detect arming of timed Stage A (10..17), Stage B (20), Stage C (30) */
                if (x31_val != cur_marker) begin
                    cur_marker = x31_val;
                    if ((cur_marker >= 32'd10 && cur_marker <= 32'd17) || cur_marker == 32'd20 || cur_marker == 32'd30) begin
                        op_armed = 1;
                        op_seen_ex = 0; op_seen_req = 0; op_seen_hat = 0; op_seen_done = 0;
                        t_ex_start = -1; t_req_acc = -1; t_hat_upd = -1; t_ex_done = -1; t_commit = -1;
                        op_ret_addr = 32'h0; op_gen = 16'h0;
                        if (cur_marker >= 32'd10 && cur_marker <= 32'd17) begin
                            op_stage = "A"; op_obj_idx = cur_marker - 10;
                        end else if (cur_marker == 32'd20) begin
                            op_stage = "B"; op_obj_idx = 8;
                        end else begin
                            op_stage = "C"; op_obj_idx = 0;
                        end
                    end
                end

                if (op_armed) begin
                    if (!op_seen_ex && ((op_stage == "C" && dut.alloc_ex) || (op_stage != "C" && dut.free_ex))) begin
                        op_seen_ex = 1;
                        t_ex_start = cyc;
                    end
                    if (op_seen_ex && !op_seen_req && dut.hat_enable) begin
                        op_seen_req = 1;
                        t_req_acc = cyc;
                    end
                    if (op_seen_req && !op_seen_hat && (dut.hat_valid || dut.hat_error)) begin
                        op_seen_hat = 1;
                        t_hat_upd = cyc;
                    end
                    if (op_seen_ex && !op_seen_done && dut.finish_op) begin
                        op_seen_done = 1;
                        t_ex_done = cyc;
                        op_ret_addr = dut.hresult;
                        op_gen = dut.issued;
                    end
                    /* Commit occurs when subsequent marker instruction increments x28 */
                    if (op_seen_done && x28_val != prev_x28) begin
                        t_commit = cyc;
                        prev_x28 = x28_val;
                        op_armed = 0;

                        /* Check FIFO ordering and allocation correctness at commit */
                        fifo_ok_now = 1;
                        alloc_ok_now = 1;
                        if (op_stage == "A") begin
                            if (dut.u_hat.u_hat_par.quarantine_count != (op_obj_idx + 1)) fifo_ok_now = 0;
                            for (qk = 0; qk <= op_obj_idx; qk = qk + 1) begin
                                if (dut.u_hat.u_hat_par.quarantine_queue[qk] != (32'h20000000 + (qk * 16))) fifo_ok_now = 0;
                            end
                        end else if (op_stage == "B") begin
                            if (dut.u_hat.u_hat_par.quarantine_count != 4'd8) fifo_ok_now = 0;
                            if (dut.u_hat.u_hat_par.quarantine_head != 3'd1) fifo_ok_now = 0;
                            /* Queue order from head: A1..A8 */
                            for (qk = 0; qk < 8; qk = qk + 1) begin
                                if (dut.u_hat.u_hat_par.quarantine_queue[(dut.u_hat.u_hat_par.quarantine_head + qk) & 7] != (32'h20000000 + ((qk + 1) * 16)))
                                    fifo_ok_now = 0;
                            end
                        end else if (op_stage == "C") begin
                            if (op_ret_addr != 32'h20000000) alloc_ok_now = 0;
                            if (op_gen != 16'd2) alloc_ok_now = 0;
                            if (dut.u_hat.u_hat_par.quarantine_count != 4'd8) fifo_ok_now = 0;
                            for (qk = 0; qk < 8; qk = qk + 1) begin
                                if (dut.u_hat.u_hat_par.quarantine_queue[(dut.u_hat.u_hat_par.quarantine_head + qk) & 7] != (32'h20000000 + ((qk + 1) * 16)))
                                    fifo_ok_now = 0;
                            end
                        end
                        if (!fifo_ok_now) fifo_err_cnt = fifo_err_cnt + 1;
                        if (!alloc_ok_now) alloc_err_cnt = alloc_err_cnt + 1;

                        $fwrite(fd, "%0d,%c,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,0x%08x,%0d\n",
                            r, op_stage, op_obj_idx,
                            t_ex_start, t_req_acc, t_hat_upd, t_ex_done, t_commit,
                            (t_ex_done - t_ex_start + 1),
                            (t_commit - t_ex_start),
                            (t_hat_upd - t_req_acc + 1),
                            ((t_hat_upd > t_commit) ? (t_hat_upd - t_ex_start) : (t_commit - t_ex_start)),
                            dut.u_hat.u_hat_par.quarantine_count,
                            dut.u_hat.u_hat_par.quarantine_head,
                            dut.u_hat.u_hat_par.quarantine_tail,
                            fifo_ok_now, alloc_ok_now, op_ret_addr, op_gen);
                    end
                end

                if (x31_val == 32'd99 && cyc > 100) begin
                    /* End of round functional audit */
                    uaf_att_cnt = uaf_att_cnt + 9;
                    uaf_det_cnt = uaf_det_cnt + uaf_seen_this_round;
                    gen_att_cnt = gen_att_cnt + 1;
                    gen_det_cnt = gen_det_cnt + gen_seen_this_round;
                    /* Verify A1..A8 preserved original data 0x1001..0x1008 in SRAM */
                    for (qk = 1; qk <= 8; qk = qk + 1) begin
                        if (u_ram._ram[qk * 4] !== (32'h00001000 + qk)) sram_corrupt_cnt = sram_corrupt_cnt + 1;
                    end
                    /* Verify A0_new == A0_old, readback1 == 0xCAFEBABE (protected from stale alias), readback2 == 0x55AA3344 */
                    if (x25_val === x8_val && x26_val === 32'hCAFEBABE && x27_val === 32'h55AA3344 && u_ram._ram[0] === 32'h55AA3344)
                        new_rw_ok_cnt = new_rw_ok_cnt + 1;
                    else
                        sram_corrupt_cnt = sram_corrupt_cnt + 1;
                    rounds_completed = rounds_completed + 1;
                    cyc = 999999; /* break round loop */
                end
            end
        end

        $fclose(fd);
        $display("TX_SUMMARY cfg=%0s rounds=%0d/%0d total_sim_cyc=%0d alloc_err=%0d fifo_err=%0d uaf=%0d/%0d gen=%0d/%0d sram_corrupt=%0d new_rw_ok=%0d/%0d xz=%0d",
                 cfg_name, rounds_completed, n_rounds, total_sim_cyc,
                 alloc_err_cnt, fifo_err_cnt, uaf_det_cnt, uaf_att_cnt, gen_det_cnt, gen_att_cnt,
                 sram_corrupt_cnt, new_rw_ok_cnt, n_rounds, xz_cnt);
        $finish;
    end
endmodule
