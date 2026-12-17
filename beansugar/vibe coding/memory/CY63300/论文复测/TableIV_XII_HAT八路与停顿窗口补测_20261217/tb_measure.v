`timescale 1ns/1ps
`include "defines.v"

/* Full-CPU Table XII Allocation Testbench
 * - Runs REAL tinyriscv + rib + ram + MetaCache + hat_core_param (`HAT_ENTRIES=64/128/256/512)
 * - Loads shared layout bitmasks from +LAYOUTS=<hex file> (each line = 512-bit hex mask of live slots)
 *   so V2_W4, V1_serial, V4_hier_g16_p0 run on the EXACT SAME layouts!
 * - Also supports +REAL_INIT=1 mode (no TB layout preset: CPU executes real HALLOCs from reset)
 * - Captures per-HALLOC: search_start, search_groups, first_free_slot, alloc_ok, ex_lat, commit_lat, t1_hat_lat
 */
module tb_table_xii_alloc_fullcpu;
    parameter integer CAP = `HAT_ENTRIES;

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

    /* Up to 1,024 layouts per run, each 512-bit live mask */
    reg [511:0] layouts [0:1023];
    reg [57:0]  saved_hat_snapshot [0:511];

    reg [1023:0] rom_path, layout_path, csv_path, vcd_path, cfg_name;
    integer n_layouts, full_expect, real_init_mode;
    integer idx, k, cyc, fd, xz_cnt, ok_cnt, err_cnt, meta_corrupt_cnt;
    integer first_free, n_live_actual;
    integer t_ex_start, t_req_acc, t_hat_upd, t_ex_done, t_commit;
    reg     seen_ex, seen_req, seen_hat, seen_done, hat_err_latched;
    reg [3:0] hat_err_code_latched;
    reg [15:0] grp_scanned_latched;
    reg [31:0] ret_addr_latched, prev_x28, addr_tmp;
    reg [3:0]  chk_tmp;
    integer    op_ok, vcd_active;

    integer t_wb, freeze_edges, mc_stall_edges, rib_hold_edges, overlap_edges, trace_flag;
    reg [31:0] wb_data;
    reg edge_alloc, edge_freeze, edge_mc, edge_rib, edge_write;
    always @(posedge clk) begin
        edge_alloc = dut.alloc_ex;
        edge_freeze = dut.freeze;
        edge_mc = dut.mc_stall;
        edge_rib = rib_hold;
        edge_write = dut.alloc_ex && dut.final_reg_we && dut.final_reg_waddr == 5'd8;
        if (edge_write) wb_data = dut.final_reg_wdata;
    end

    wire [31:0] x31_val = dut.u_regs.regs[31];
    wire [31:0] x28_val = dut.u_regs.regs[28];
    wire [31:0] x8_val  = dut.u_regs.regs[8];

    function [3:0] calc_chk;
        input [31:0] a;
        input [15:0] sz;
        input [3:0]  tg;
        input [15:0] cnt;
        begin
            calc_chk = (a[3:0] ^ a[11:8]) ^ (sz[3:0] ^ sz[11:8]) ^ tg ^ cnt[3:0];
        end
    endfunction

    task apply_layout;
        input [511:0] mask;
        begin
            first_free = -1;
            n_live_actual = 0;
            for (k = 0; k < CAP; k = k + 1) begin
                addr_tmp = 32'h20000000 + (k << 6);
                if (mask[k]) begin
                    chk_tmp = calc_chk(addr_tmp, 16'd16, 4'd5, 16'd1);
                    dut.u_hat.u_hat_par.hat_table[k]        = {addr_tmp, 16'd16, `MEM_ALLOC, 4'd5, chk_tmp};
                    dut.u_hat.u_hat_par.avail_bitmap[k]     = 1'b0;
                    dut.u_hat.u_hat_par.memory_pool_bitmap[k] = 1'b1;
                    dut.u_hat.u_hat_par.ptr_magic_table[k]  = `PTR_MAGIC;
                    dut.u_hat.u_hat_par.ptr_alloc_count[k]  = 16'd1;
                    dut.u_hat.u_hat_par.ptr_free_count[k]   = 16'd0;
                    saved_hat_snapshot[k]                   = {addr_tmp, 16'd16, `MEM_ALLOC, 4'd5, chk_tmp};
                    n_live_actual = n_live_actual + 1;
                end else begin
                    if (first_free < 0) first_free = k;
                    dut.u_hat.u_hat_par.hat_table[k]        = 58'd0;
                    dut.u_hat.u_hat_par.avail_bitmap[k]     = 1'b1;
                    dut.u_hat.u_hat_par.memory_pool_bitmap[k] = 1'b0;
                    dut.u_hat.u_hat_par.ptr_magic_table[k]  = 8'd0;
                    dut.u_hat.u_hat_par.ptr_alloc_count[k]  = 16'd0;
                    dut.u_hat.u_hat_par.ptr_free_count[k]   = 16'd0;
                    saved_hat_snapshot[k]                   = 58'd0;
                end
            end
            dut.u_hat.u_hat_par.live_count       = n_live_actual;
            dut.u_hat.u_hat_par.quarantine_count = 4'd0;
            dut.u_hat.u_hat_par.quarantine_head  = 3'd0;
            dut.u_hat.u_hat_par.quarantine_tail  = 3'd0;
            dut.u_hat.u_hat_par.search_index     = 0;
            dut.u_hat.u_hat_par.group_cursor     = 10'd0;
            dut.u_hat.u_hat_par.last_freed_addrs[0] = 32'h0;
            dut.u_hat.u_hat_par.last_freed_addrs[1] = 32'h0;
            dut.u_hat.u_hat_par.last_freed_addrs[2] = 32'h0;
            dut.u_hat.u_hat_par.last_freed_addrs[3] = 32'h0;
        end
    endtask

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: missing +ROM"); $finish; end
        if (!$value$plusargs("CSV=%s", csv_path)) csv_path = "txii_alloc.csv";
        if (!$value$plusargs("CFG=%s", cfg_name)) cfg_name = "v2w4";
        if (!$value$plusargs("NLAYOUTS=%d", n_layouts)) n_layouts = 10;
        if (!$value$plusargs("FULL_EXPECT=%d", full_expect)) full_expect = 0;
        if (!$value$plusargs("REAL_INIT=%d", real_init_mode)) real_init_mode = 0;

        for (k = 0; k < 4096; k = k + 1) rom[k] = 32'h00000013;
        $readmemh(rom_path, rom);

        if (!real_init_mode) begin
            if (!$value$plusargs("LAYOUTS=%s", layout_path)) begin $display("ERR: missing +LAYOUTS"); $finish; end
            $readmemh(layout_path, layouts);
        end

        fd = $fopen(csv_path, "w");
        $fwrite(fd, "idx,cap,n_live,first_free,search_start,search_groups,alloc_ok,hat_err,err_code,ex_start,req_acc,hat_upd,ex_done,commit_cyc,ex_lat,commit_lat,t1_hat_lat,ret_addr,wb_edge,freeze_edges,mc_stall_edges,rib_hold_edges,freeze_rib_overlap,wb_addr\n");

        trace_flag = $test$plusargs("TRACE");
        vcd_active = 0;
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_table_xii_alloc_fullcpu);
            vcd_active = 1;
        end

        for (k = 0; k < 32; k = k + 1) dut.u_regs.regs[k] = 32'h0;
        rst = 1'b0;
        repeat (4) @(negedge clk);
        rst = 1'b1;

        cyc = 0; xz_cnt = 0; ok_cnt = 0; err_cnt = 0; meta_corrupt_cnt = 0;
        prev_x28 = 32'h0;
        seen_ex = 0; seen_req = 0; seen_hat = 0; seen_done = 0;
        t_ex_start = -1; t_req_acc = -1; t_hat_upd = -1; t_ex_done = -1; t_commit = -1;
        hat_err_latched = 0; hat_err_code_latched = 4'd0;
        grp_scanned_latched = 16'd0; ret_addr_latched = 32'h0;

        if (!real_init_mode) begin
            for (idx = 0; idx < n_layouts; idx = idx + 1) begin
                if (vcd_active && idx == 2) $dumpoff;

                /* Wait for CPU loop to signal x31==1 (ready for layout preset) */
                while (x31_val !== 32'd1) begin
                    @(posedge clk); #1;
                    cyc = cyc + 1;
                    if ((^{m0_req, m0_we, fault_o, dut.freeze}) === 1'bx) xz_cnt = xz_cnt + 1;
                    if (cyc > 2000000) begin $display("TIMEOUT_WAIT_READY idx=%0d", idx); $finish; end
                end

                /* Preset HAT layout atomically while CPU executes 3 NOPs before HALLOC */
                apply_layout(layouts[idx]);

                t_wb = -1; freeze_edges = 0; mc_stall_edges = 0; rib_hold_edges = 0; overlap_edges = 0;
                /* Wait for HALLOC execution & commit (x31==3) */
                seen_ex = 0; seen_req = 0; seen_hat = 0; seen_done = 0;
                t_ex_start = -1; t_req_acc = -1; t_hat_upd = -1; t_ex_done = -1; t_commit = -1;
                hat_err_latched = 0; hat_err_code_latched = 4'd0;
                grp_scanned_latched = 16'd0; ret_addr_latched = 32'h0;

                while (x31_val !== 32'd3) begin
                    @(posedge clk); #1;
                    cyc = cyc + 1;
                    if ((^{m0_req, m0_we, fault_o, dut.freeze}) === 1'bx) xz_cnt = xz_cnt + 1;
                    if (!seen_ex && dut.alloc_ex) begin
                        seen_ex = 1; t_ex_start = cyc;
                    end
                    if (seen_ex && !seen_req && dut.hat_enable) begin
                        seen_req = 1; t_req_acc = cyc;
                    end
                    if (seen_req && !seen_hat && (dut.hat_valid || dut.hat_error)) begin
                        seen_hat = 1; t_hat_upd = cyc;
                        hat_err_latched = dut.hat_error;
                        hat_err_code_latched = dut.u_hat.u_hat_par.error_type_o;
                        grp_scanned_latched = dut.u_hat.u_hat_par.search_groups_o;
                    end
                    if (seen_ex && !seen_done && dut.finish_op) begin
                        seen_done = 1; t_ex_done = cyc;
                        ret_addr_latched = dut.hresult;
                    end
                    if (edge_alloc && t_wb < 0) begin
                        if ((^{edge_freeze,edge_mc,edge_rib,edge_write}) === 1'bx) xz_cnt = xz_cnt + 1;
                        if (edge_freeze) freeze_edges = freeze_edges + 1;
                        if (edge_mc) mc_stall_edges = mc_stall_edges + 1;
                        if (edge_rib) rib_hold_edges = rib_hold_edges + 1;
                        if (edge_freeze && edge_rib) overlap_edges = overlap_edges + 1;
                        if (edge_write) t_wb = cyc;
                    end
                    if (trace_flag && seen_ex && t_commit < 0)
                        $display("EDGE idx=%0d cyc=%0d pre_alloc=%0b pre_freeze=%0b pre_mc=%0b pre_rib=%0b pre_wb=%0b post_alloc=%0b post_req=%0b post_hat_valid=%0b post_finish=%0b x28=%0d",
                        idx,cyc,edge_alloc,edge_freeze,edge_mc,edge_rib,edge_write,dut.alloc_ex,dut.hat_enable,dut.hat_valid,dut.finish_op,x28_val);
                    if (seen_done && x28_val !== prev_x28) begin
                        t_commit = cyc;
                        prev_x28 = x28_val;
                    end
                    if (cyc > 2000000) begin $display("TIMEOUT_WAIT_DONE idx=%0d", idx); $finish; end
                end

                /* Verify result */
                op_ok = 1;
                if (full_expect) begin
                    if (!hat_err_latched || hat_err_code_latched != `ERR_HAT_FULL) op_ok = 0;
                    for (k = 0; k < CAP; k = k + 1) begin
                        if (dut.u_hat.u_hat_par.hat_table[k] !== saved_hat_snapshot[k]) begin
                            meta_corrupt_cnt = meta_corrupt_cnt + 1;
                            op_ok = 0;
                        end
                    end
                end else begin
                    if (hat_err_latched) op_ok = 0;
                    if (ret_addr_latched !== (32'h20000000 + (first_free << 6))) op_ok = 0;
                    if (x8_val !== ret_addr_latched) op_ok = 0;
                    if (t_wb < 0 || wb_data !== ret_addr_latched) op_ok = 0;
                    /* Check all previously live entries are untouched */
                    for (k = 0; k < CAP; k = k + 1) begin
                        if (layouts[idx][k] && dut.u_hat.u_hat_par.hat_table[k] !== saved_hat_snapshot[k]) begin
                            meta_corrupt_cnt = meta_corrupt_cnt + 1;
                            op_ok = 0;
                        end
                    end
                end
                if (op_ok) ok_cnt = ok_cnt + 1; else err_cnt = err_cnt + 1;

                $fwrite(fd, "%0d,%0d,%0d,%0d,0,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,0x%08x,%0d,%0d,%0d,%0d,%0d,0x%08x\n",
                    idx, CAP, n_live_actual, first_free, grp_scanned_latched,
                    op_ok, hat_err_latched, hat_err_code_latched,
                    t_ex_start, t_req_acc, t_hat_upd, t_ex_done, t_commit,
                    (t_ex_done - t_ex_start + 1),
                    (t_commit - t_ex_start),
                    (t_hat_upd - t_req_acc + 1),
                    ret_addr_latched,t_wb,freeze_edges,mc_stall_edges,rib_hold_edges,overlap_edges,wb_data);
            end
        end else begin
            /* REAL_INIT=1 mode: CPU initializes HAT using real HALLOC/HFREE, then marks x31=10..13 for timed HALLOCs */
            idx = 0;
            while (x31_val !== 32'd99 && cyc < 500000) begin
                @(posedge clk); #1;
                cyc = cyc + 1;
                if ((^{m0_req, m0_we, fault_o, dut.freeze}) === 1'bx) xz_cnt = xz_cnt + 1;
                if (x31_val >= 32'd10 && x31_val <= 32'd19) begin
                    if (!seen_ex && dut.alloc_ex) begin
                        seen_ex = 1; t_ex_start = cyc;
                        n_live_actual = dut.u_hat.u_hat_par.live_count;
                        first_free = -1;
                        for (k = 0; k < CAP; k = k + 1)
                            if (first_free < 0 && dut.u_hat.u_hat_par.avail_bitmap[k]) first_free = k;
                    end
                    if (seen_ex && !seen_req && dut.hat_enable) begin
                        seen_req = 1; t_req_acc = cyc;
                    end
                    if (seen_req && !seen_hat && (dut.hat_valid || dut.hat_error)) begin
                        seen_hat = 1; t_hat_upd = cyc;
                        hat_err_latched = dut.hat_error;
                        hat_err_code_latched = dut.u_hat.u_hat_par.error_type_o;
                        grp_scanned_latched = dut.u_hat.u_hat_par.search_groups_o;
                    end
                    if (seen_ex && !seen_done && dut.finish_op) begin
                        seen_done = 1; t_ex_done = cyc;
                        ret_addr_latched = dut.hresult;
                    end
                    if (seen_done && x28_val !== prev_x28) begin
                        t_commit = cyc; prev_x28 = x28_val;
                        op_ok = (!hat_err_latched && ret_addr_latched === (32'h20000000 + (first_free << 6))) ? 1 : 0;
                        if (op_ok) ok_cnt = ok_cnt + 1; else err_cnt = err_cnt + 1;
                        $fwrite(fd, "%0d,%0d,%0d,%0d,0,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,0x%08x\n",
                            idx, CAP, n_live_actual, first_free, grp_scanned_latched,
                            op_ok, hat_err_latched, hat_err_code_latched,
                            t_ex_start, t_req_acc, t_hat_upd, t_ex_done, t_commit,
                            (t_ex_done - t_ex_start + 1),
                            (t_commit - t_ex_start),
                            (t_hat_upd - t_req_acc + 1),
                            ret_addr_latched);
                        idx = idx + 1;
                        seen_ex = 0; seen_req = 0; seen_hat = 0; seen_done = 0;
                    end
                end
            end
        end

        $fclose(fd);
        $display("TXII_ALLOC_SUMMARY cfg=%0s cap=%0d total=%0d ok=%0d err=%0d meta_corrupt=%0d total_cyc=%0d xz=%0d",
                 cfg_name, CAP, (ok_cnt + err_cnt), ok_cnt, err_cnt, meta_corrupt_cnt, cyc, xz_cnt);
        $finish;
    end
endmodule
