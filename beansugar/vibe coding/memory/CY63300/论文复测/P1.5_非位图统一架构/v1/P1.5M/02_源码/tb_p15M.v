`timescale 1ns/1ps
`include "defines.v"

module d3;
    reg clk = 0, rst = 0;
    always #5 clk = ~clk;

    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire        m0_req, m0_we, m0_tag_we;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] m1_addr, m1_rdata;
    wire        rib_hold, fault_o;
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

    reg [31:0] rom [0:8191];
    assign s0_rdata = rom[s0_addr[14:2]];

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

    /* ========================================================================
     * M1 Upgraded Passive Monitor (tb_p15M.v):
     *  - Strict per-op separation of alloc vs free first_hit (NO ST_ALLOCATE fallback,
     *    NO g0_found false-trigger on OP_HFREE!).
     *  - Separately tracks: ex_start, hat_accept, first_hit (with hit_src & locked_slot),
     *    commit_cyc, finish_cyc, missing flags (-1 in CSV when unobserved).
     *  - Records CSR 0x7C3 (dut.sec_stall_cnt) delta alongside freeze/hat/mc stalls.
     *  - Latches trap writeback target (reg_waddr, reg_wdata, rd, is_load, mem_we) on trap_take.
     *  - Optional per-event MetaCache logger (+LOG_MC=1 +MCCSV=mc.csv) for Table XIV.
     * ======================================================================== */
    reg [1023:0] romfile, opcsv, mccsv;
    integer i, limit, log_ops, log_mc, wave_en, allow_fault, fd_op, fd_mc;
    reg [63:0] cyc;

    reg [63:0] cnt_freeze, cnt_sec_stall, cnt_bus_overlap, cnt_non_sec_stall;
    reg [63:0] cnt_mc_stall, cnt_hat_stall;
    reg [63:0] cnt_alloc_sec_stall, cnt_free_sec_stall;
    reg [63:0] cnt_alloc_ex_sum, cnt_free_ex_sum;
    reg [63:0] cnt_alloc_first_ex_sum, cnt_alloc_first_hat_sum;
    reg [63:0] cnt_free_first_ex_sum, cnt_free_first_hat_sum;
    reg [63:0] cnt_alloc_hit_seen, cnt_alloc_hit_miss, cnt_free_hit_seen, cnt_free_hit_miss;
    reg [63:0] cnt_alloc_ok, cnt_alloc_err, cnt_free_ok, cnt_free_err;
    reg [63:0] cnt_fresh_slot, cnt_reuse_slot, cnt_fresh_blk, cnt_reuse_blk;
    reg [63:0] cnt_faults, cnt_traps, cnt_trap_rets;

    reg [63:0] s_cyc, s_freeze, s_sec_stall, s_bus_ov, s_non_sec, s_mc_st, s_hat_st;
    reg [63:0] s_alloc_sec, s_free_sec, s_alloc_ex, s_free_ex;
    reg [63:0] s_alloc_first_ex, s_alloc_first_hat, s_free_first_ex, s_free_first_hat;
    reg [63:0] s_alloc_hit_seen, s_alloc_hit_miss, s_free_hit_seen, s_free_hit_miss;
    reg [63:0] s_fresh_slot, s_reuse_slot, s_fresh_blk, s_reuse_blk;
    reg [31:0] s_mc_hit, s_mc_miss, s_csr_7c3;
    reg [63:0] s_alloc_ok, s_alloc_err, s_free_ok, s_free_err, s_faults, s_traps;
    reg        in_region;

    /* Per-transaction state */
    reg        op_active, op_is_alloc;
    reg        op_accept_seen, op_hit_seen, op_commit_seen;
    reg [63:0] op_st_cyc, op_accept_cyc, op_first_hit_cyc, op_commit_cyc, op_id;
    reg [2:0]  op_hit_src; /* 0=missing, 1=g0_found, 2=search_found, 3=free_wr_found, 4=free_df_reject */
    reg [9:0]  op_locked_slot;
    reg [31:0] op_freeze_c, op_sec_c, op_bus_c, op_addr_in, op_pc_in;
    reg [10:0] op_live_before;
    reg [3:0]  op_q_before;

    /* Fault-edge latched metadata */
    reg        in_trap;
    reg [63:0] trap_detect_cyc, trap_entry_cyc, trap_id;
    reg [3:0]  lat_fault_code;
    reg [31:0] lat_fault_pc, lat_fault_addr, lat_reg_wdata;
    reg [15:0] lat_snap_gen, lat_hat_gen;
    reg [4:0]  lat_reg_waddr, lat_inst_rd;
    reg        lat_reg_we, lat_mem_we, lat_is_load;

    reg [63:0] mc_ev_id;

    initial begin
        if (!$value$plusargs("ROM=%s", romfile)) $fatal(1, "Missing +ROM=");
        if (!$value$plusargs("LIMIT=%d", limit)) limit = 80000000;
        if (!$value$plusargs("LOG_OPS=%d", log_ops)) log_ops = 0;
        if (!$value$plusargs("LOG_MC=%d", log_mc)) log_mc = 0;
        if (!$value$plusargs("ALLOW_FAULT=%d", allow_fault)) allow_fault = 0;
        if (!$value$plusargs("WAVE=%d", wave_en)) wave_en = 0;
        if (!$value$plusargs("OPCSV=%s", opcsv)) opcsv = "ops.csv";
        if (!$value$plusargs("MCCSV=%s", mccsv)) mccsv = "mc.csv";

        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(romfile, rom);

        if (log_ops) begin
            fd_op = $fopen(opcsv, "w");
            $fdisplay(fd_op, "op_id,pc,in_region,is_alloc,failed,err_code,ex_start,hat_accept,first_hit,commit_cyc,finish_cyc,ex_lat_incl,ex_lat_semi,wait_hit_ex,wait_hit_hat,hit_to_commit,commit_to_fin,hit_src,locked_slot,commit_slot,freeze_c,sec_stall_c,bus_ov_c,groups,live_before,q_before,gen,addr");
        end
        if (log_mc) begin
            fd_mc = $fopen(mccsv, "w");
            $fdisplay(fd_mc, "ev_id,cyc,in_region,is_hit,query_oid,slot_idx,evict_valid,evict_oid,saved_tag,valid_mask,age0,age1,age2,age3");
        end
        if (wave_en) begin
            $dumpfile("window.vcd");
            $dumpvars(2, d3);
        end

        cyc = 0; op_id = 0; trap_id = 0; mc_ev_id = 0;
        cnt_freeze = 0; cnt_sec_stall = 0; cnt_bus_overlap = 0; cnt_non_sec_stall = 0;
        cnt_mc_stall = 0; cnt_hat_stall = 0;
        cnt_alloc_sec_stall = 0; cnt_free_sec_stall = 0;
        cnt_alloc_ex_sum = 0; cnt_free_ex_sum = 0;
        cnt_alloc_first_ex_sum = 0; cnt_alloc_first_hat_sum = 0;
        cnt_free_first_ex_sum = 0; cnt_free_first_hat_sum = 0;
        cnt_alloc_hit_seen = 0; cnt_alloc_hit_miss = 0;
        cnt_free_hit_seen = 0; cnt_free_hit_miss = 0;
        cnt_alloc_ok = 0; cnt_alloc_err = 0; cnt_free_ok = 0; cnt_free_err = 0;
        cnt_fresh_slot = 0; cnt_reuse_slot = 0; cnt_fresh_blk = 0; cnt_reuse_blk = 0;
        cnt_faults = 0; cnt_traps = 0; cnt_trap_rets = 0;
        in_region = 0; op_active = 0; in_trap = 0;
        op_accept_seen = 0; op_hit_seen = 0; op_commit_seen = 0;

        repeat(4) @(negedge clk);
        rst = 1;
    end

`ifndef BASE_MODE
    wire is_marker     = rst && !dut.freeze && (dut.ie_inst_o[19:0] == 20'h00d93);
    wire [11:0] mark_imm = dut.ie_inst_o[31:20];
    wire hat_stall_w   = dut.lifecycle && !dut.finish_op;
    wire alloc_stall_w = dut.alloc_ex && !dut.finish_op;
    wire free_stall_w  = dut.free_ex  && !dut.finish_op;
    wire mc_stall_w    = dut.mc_stall;
    wire sec_stall_w   = hat_stall_w || mc_stall_w;
    wire bus_ov_w      = sec_stall_w && m0_req;
    wire non_sec_w     = (dut.ctrl_hold_flag_o != `Hold_None) && !sec_stall_w;
    wire freeze_w      = dut.freeze;
    wire [3:0] live_fault_code = dut.reject ? dut.reason :
                                 ((dut.finish_op && dut.hfailed) ? dut.u_hat.u_hat_par.error_type_o : 4'h0);

    /* Exact handshake & real first-hit combinational probes */
    wire hat_accept_now = (dut.u_hat.u_hat_par.state == 4'd0) && dut.u_hat.u_hat_par.enable_i;
    wire alloc_g0_hit_now = hat_accept_now && (dut.u_hat.u_hat_par.operation_i == `OP_HALLOC) &&
                            (dut.u_hat.u_hat_par.size_i != 0) &&
                            (dut.u_hat.u_hat_par.size_i <= dut.u_hat.u_hat_par.POOL_BLOCK_SIZE) &&
                            dut.u_hat.u_hat_par.can_pop && dut.u_hat.u_hat_par.g0_found;
    wire alloc_srch_hit_now = (dut.u_hat.u_hat_par.state == 4'd1) && dut.u_hat.u_hat_par.found;
    wire free_hit_now       = (dut.u_hat.u_hat_par.state == 4'd4) && dut.u_hat.u_hat_par.wr_found;
    wire commit_now         = dut.u_hat.u_hat_par.commit_alloc ||
                              dut.u_hat.u_hat_par.free_commit_single ||
                              dut.u_hat.u_hat_par.free_commit_staged;
`else
    wire is_marker     = rst && (dut.ie_inst_o[19:0] == 20'h00d93);
    wire [11:0] mark_imm = dut.ie_inst_o[31:20];
    wire hat_stall_w   = 1'b0;
    wire alloc_stall_w = 1'b0;
    wire free_stall_w  = 1'b0;
    wire mc_stall_w    = 1'b0;
    wire sec_stall_w   = 1'b0;
    wire bus_ov_w      = 1'b0;
    wire non_sec_w     = (dut.ctrl_hold_flag_o != `Hold_None);
    wire freeze_w      = 1'b0;
    wire [3:0] live_fault_code = 4'h0;
`endif

    /* Helper temporaries for same-cycle finish accounting */
    reg        fin_accept_seen, fin_hit_seen, fin_commit_seen;
    reg [63:0] fin_accept_cyc, fin_hit_cyc, fin_commit_cyc;
    reg [2:0]  fin_hit_src;
    reg [9:0]  fin_locked_slot;

    always @(posedge clk) if (rst) begin
        cyc <= cyc + 1;
        if (cyc > limit) begin
            $display("SIM_TIMEOUT cyc=%0d", cyc);
            if (log_ops) $fclose(fd_op);
            if (log_mc)  $fclose(fd_mc);
            $fatal(1, "TIMEOUT");
        end

        if (freeze_w)      cnt_freeze          <= cnt_freeze + 1;
        if (sec_stall_w)   cnt_sec_stall       <= cnt_sec_stall + 1;
        if (hat_stall_w)   cnt_hat_stall       <= cnt_hat_stall + 1;
        if (alloc_stall_w) cnt_alloc_sec_stall <= cnt_alloc_sec_stall + 1;
        if (free_stall_w)  cnt_free_sec_stall  <= cnt_free_sec_stall + 1;
        if (mc_stall_w)    cnt_mc_stall        <= cnt_mc_stall + 1;
        if (bus_ov_w)      cnt_bus_overlap     <= cnt_bus_overlap + 1;
        if (non_sec_w)     cnt_non_sec_stall   <= cnt_non_sec_stall + 1;

        if (fault_o) begin
            cnt_faults <= cnt_faults + 1;
            if (!allow_fault) begin
                $display("UNEXPECTED_FAULT cyc=%0d code=%0d pc=%h", cyc, fault_code_o, fault_pc_o);
                if (log_ops) $fclose(fd_op);
                if (log_mc)  $fclose(fd_mc);
                $fatal(1, "UNEXPECTED_FAULT");
            end
        end

`ifndef BASE_MODE
        /* Optional per-event MetaCache logger (for Table XIV per-access alignment) */
        if (log_mc) begin
            if (dut.u_mc_t4.touch) begin
                mc_ev_id <= mc_ev_id + 1;
                $fdisplay(fd_mc, "%0d,%0d,%0d,1,%0d,%0d,0,0,%0d,%h,%0d,%0d,%0d,%0d",
                    mc_ev_id + 1, cyc, in_region,
                    dut.u_mc_t4.oid, dut.u_mc_t4.hitidx,
                    dut.u_mc_t4.tag[dut.u_mc_t4.hitidx], dut.u_mc_t4.valid,
                    dut.u_mc_t4.age[0], dut.u_mc_t4.age[1], dut.u_mc_t4.age[2], dut.u_mc_t4.age[3]);
            end else if (dut.u_mc_t4.install) begin
                mc_ev_id <= mc_ev_id + 1;
                $fdisplay(fd_mc, "%0d,%0d,%0d,0,%0d,%0d,%0d,%0d,%0d,%h,%0d,%0d,%0d,%0d",
                    mc_ev_id + 1, cyc, in_region,
                    dut.u_mc_t4.saved_oid, dut.u_mc_t4.victim,
                    dut.u_mc_t4.valid[dut.u_mc_t4.victim], dut.u_mc_t4.line_oid[dut.u_mc_t4.victim],
                    dut.u_mc_t4.saved[5:2], dut.u_mc_t4.valid,
                    dut.u_mc_t4.age[0], dut.u_mc_t4.age[1], dut.u_mc_t4.age[2], dut.u_mc_t4.age[3]);
            end
        end

        /* Fault-edge latch (now includes reg_waddr, reg_wdata, rd, is_load!) */
        if (dut.trap_take && !in_trap) begin
            in_trap         <= 1;
            trap_id         <= trap_id + 1;
            cnt_traps       <= cnt_traps + 1;
            trap_detect_cyc <= cyc;
            trap_entry_cyc  <= 0;
            lat_fault_code  <= live_fault_code;
            lat_fault_pc    <= dut.ie_inst_addr_o;
            lat_fault_addr  <= dut.reject ? dut.check_addr : dut.ie_reg1_rdata_o;
            lat_snap_gen    <= dut.snap;
            lat_hat_gen     <= dut.eff_gen;
            lat_reg_we      <= dut.final_reg_we;
            lat_reg_waddr   <= dut.final_reg_waddr;
            lat_reg_wdata   <= dut.final_reg_wdata;
            lat_inst_rd     <= dut.ie_inst_o[11:7];
            lat_is_load     <= (dut.ie_inst_o[6:0] == 7'h03);
            lat_mem_we      <= m0_we;
        end else if (in_trap) begin
            if (trap_entry_cyc == 0 && dut.ie_inst_addr_o == dut.csr_mtvec_val)
                trap_entry_cyc <= cyc;
            if (!dut.freeze && dut.ie_inst_o == 32'h000f0067) begin
                cnt_trap_rets <= cnt_trap_rets + 1;
                $display("TRAP_EVENT id=%0d detect=%0d entry=%0d ret=%0d entry_lat=%0d total=%0d code=%0d pc=%h addr=%h snap_gen=%0d hat_gen=%0d reg_we=%0d waddr=%0d wdata=%h rd=%0d is_ld=%0d mem_we=%0d",
                         trap_id, trap_detect_cyc, trap_entry_cyc, cyc,
                         (trap_entry_cyc > 0 ? (trap_entry_cyc - trap_detect_cyc) : 0),
                         (cyc - trap_detect_cyc + 1), lat_fault_code, lat_fault_pc, lat_fault_addr,
                         lat_snap_gen, lat_hat_gen, lat_reg_we, lat_reg_waddr, lat_reg_wdata,
                         lat_inst_rd, lat_is_load, lat_mem_we);
                in_trap <= 0;
            end
        end

        /* Real fresh vs reuse tracking on commit_alloc */
        if (dut.u_hat.u_hat_par.commit_alloc) begin
            if (dut.u_hat.u_hat_par.hat_table[dut.u_hat.u_hat_par.commit_slot][9:8] == `MEM_FREE)
                cnt_fresh_slot <= cnt_fresh_slot + 1;
            else
                cnt_reuse_slot <= cnt_reuse_slot + 1;
            if (dut.u_hat.u_hat_par.chain_reuse_head)
                cnt_reuse_blk <= cnt_reuse_blk + 1;
            else
                cnt_fresh_blk <= cnt_fresh_blk + 1;
        end

        /* Per-op HAT lifecycle tracker (strictly separated alloc vs free, same-cycle start support) */
        if (dut.start) begin
            op_id            <= op_id + 1;
            op_active        <= 1;
            op_is_alloc      <= dut.alloc_ex;
            op_st_cyc        <= cyc;
            op_accept_seen   <= hat_accept_now;
            op_accept_cyc    <= hat_accept_now ? cyc : 64'd0;
            op_hit_seen      <= (dut.alloc_ex && alloc_g0_hit_now);
            op_first_hit_cyc <= (dut.alloc_ex && alloc_g0_hit_now) ? cyc : 64'd0;
            op_hit_src       <= (dut.alloc_ex && alloc_g0_hit_now) ? 3'd1 : 3'd0;
            op_locked_slot   <= (dut.alloc_ex && alloc_g0_hit_now) ? {{(10-dut.u_hat.u_hat_par.HAT_IDX_W){1'b0}}, dut.u_hat.u_hat_par.g0_winner} : 10'd0;
            op_commit_seen   <= commit_now;
            op_commit_cyc    <= commit_now ? cyc : 64'd0;
            op_freeze_c      <= dut.freeze ? 1 : 0;
            op_sec_c         <= sec_stall_w ? 1 : 0;
            op_bus_c         <= bus_ov_w ? 1 : 0;
            op_addr_in       <= dut.ie_reg1_rdata_o;
            op_pc_in         <= dut.ie_inst_addr_o;
            op_live_before   <= dut.u_hat.u_hat_par.live_count_o;
            op_q_before      <= dut.u_hat.u_hat_par.quarantine_count_o;
        end else if (op_active) begin
            if (dut.freeze)  op_freeze_c <= op_freeze_c + 1;
            if (sec_stall_w) op_sec_c    <= op_sec_c + 1;
            if (bus_ov_w)    op_bus_c    <= op_bus_c + 1;

            if (!op_accept_seen && hat_accept_now) begin
                op_accept_seen <= 1'b1;
                op_accept_cyc  <= cyc;
            end
            if (!op_hit_seen) begin
                if (op_is_alloc && alloc_g0_hit_now) begin
                    op_hit_seen      <= 1'b1;
                    op_first_hit_cyc <= cyc;
                    op_hit_src       <= 3'd1;
                    op_locked_slot   <= {{(10-dut.u_hat.u_hat_par.HAT_IDX_W){1'b0}}, dut.u_hat.u_hat_par.g0_winner};
                end else if (op_is_alloc && alloc_srch_hit_now) begin
                    op_hit_seen      <= 1'b1;
                    op_first_hit_cyc <= cyc;
                    op_hit_src       <= 3'd2;
                    op_locked_slot   <= {{(10-dut.u_hat.u_hat_par.HAT_IDX_W){1'b0}}, dut.u_hat.u_hat_par.winner};
                end else if (!op_is_alloc && free_hit_now) begin
                    op_hit_seen      <= 1'b1;
                    op_first_hit_cyc <= cyc;
                    op_hit_src       <= 3'd3;
                    op_locked_slot   <= {{(10-dut.u_hat.u_hat_par.HAT_IDX_W){1'b0}}, dut.u_hat.u_hat_par.wr_slot};
                end
            end
            if (!op_commit_seen && commit_now) begin
                op_commit_seen <= 1'b1;
                op_commit_cyc  <= cyc;
            end
        end

        if (dut.finish_op) begin
            fin_accept_seen = op_accept_seen;
            fin_accept_cyc  = op_accept_cyc;
            fin_hit_seen    = op_hit_seen;
            fin_hit_cyc     = op_first_hit_cyc;
            fin_hit_src     = op_hit_src;
            fin_locked_slot = op_locked_slot;
            fin_commit_seen = op_commit_seen;
            fin_commit_cyc  = op_commit_cyc;

            if (dut.alloc_ex) begin
                cnt_alloc_ex_sum <= cnt_alloc_ex_sum + (cyc - op_st_cyc + 1);
                if (fin_hit_seen) begin
                    cnt_alloc_hit_seen      <= cnt_alloc_hit_seen + 1;
                    cnt_alloc_first_ex_sum  <= cnt_alloc_first_ex_sum + (fin_hit_cyc - op_st_cyc);
                    if (fin_accept_seen)
                        cnt_alloc_first_hat_sum <= cnt_alloc_first_hat_sum + (fin_hit_cyc - fin_accept_cyc);
                end else begin
                    cnt_alloc_hit_miss <= cnt_alloc_hit_miss + 1;
                end
                if (!dut.hfailed) cnt_alloc_ok  <= cnt_alloc_ok + 1;
                else              cnt_alloc_err <= cnt_alloc_err + 1;
            end else begin
                cnt_free_ex_sum <= cnt_free_ex_sum + (cyc - op_st_cyc + 1);
                if (fin_hit_seen) begin
                    cnt_free_hit_seen      <= cnt_free_hit_seen + 1;
                    cnt_free_first_ex_sum  <= cnt_free_first_ex_sum + (fin_hit_cyc - op_st_cyc);
                    if (fin_accept_seen)
                        cnt_free_first_hat_sum <= cnt_free_first_hat_sum + (fin_hit_cyc - fin_accept_cyc);
                end else begin
                    cnt_free_hit_miss <= cnt_free_hit_miss + 1;
                end
                if (!dut.hfailed) cnt_free_ok   <= cnt_free_ok + 1;
                else              cnt_free_err  <= cnt_free_err + 1;
            end

            if (log_ops) begin
                $fdisplay(fd_op, "%0d,%h,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%h",
                    op_id, op_pc_in, in_region, dut.alloc_ex, dut.hfailed, dut.u_hat.u_hat_par.error_type_o,
                    op_st_cyc,
                    fin_accept_seen ? $signed(fin_accept_cyc) : -1,
                    fin_hit_seen    ? $signed(fin_hit_cyc)    : -1,
                    fin_commit_seen ? $signed(fin_commit_cyc) : -1,
                    cyc,
                    (cyc - op_st_cyc + 1),
                    (cyc - op_st_cyc),
                    fin_hit_seen ? $signed(fin_hit_cyc - op_st_cyc) : -1,
                    (fin_hit_seen && fin_accept_seen) ? $signed(fin_hit_cyc - fin_accept_cyc) : -1,
                    (fin_commit_seen && fin_hit_seen) ? $signed(fin_commit_cyc - fin_hit_cyc) : -1,
                    fin_commit_seen ? $signed(cyc - fin_commit_cyc) : -1,
                    fin_hit_src,
                    fin_hit_seen ? $signed({22'd0, fin_locked_slot}) : -1,
                    dut.u_hat.u_hat_par.last_slot_o,
                    op_freeze_c, op_sec_c, op_bus_c,
                    dut.u_hat.u_hat_par.search_groups_o,
                    op_live_before, op_q_before,
                    dut.u_hat.u_hat_par.issued,
                    dut.alloc_ex ? dut.hresult : op_addr_in);
            end
            op_active <= 0;
        end
`endif

        if (is_marker) begin
            if (mark_imm == 12'd1) begin
                in_region         <= 1;
                s_cyc             <= cyc;
                s_freeze          <= cnt_freeze;
                s_sec_stall       <= cnt_sec_stall;
                s_bus_ov          <= cnt_bus_overlap;
                s_non_sec         <= cnt_non_sec_stall;
                s_mc_st           <= cnt_mc_stall;
                s_hat_st          <= cnt_hat_stall;
                s_alloc_sec       <= cnt_alloc_sec_stall;
                s_free_sec        <= cnt_free_sec_stall;
                s_alloc_ex        <= cnt_alloc_ex_sum;
                s_free_ex         <= cnt_free_ex_sum;
                s_alloc_first_ex  <= cnt_alloc_first_ex_sum;
                s_alloc_first_hat <= cnt_alloc_first_hat_sum;
                s_free_first_ex   <= cnt_free_first_ex_sum;
                s_free_first_hat  <= cnt_free_first_hat_sum;
                s_alloc_hit_seen  <= cnt_alloc_hit_seen;
                s_alloc_hit_miss  <= cnt_alloc_hit_miss;
                s_free_hit_seen   <= cnt_free_hit_seen;
                s_free_hit_miss   <= cnt_free_hit_miss;
                s_fresh_slot      <= cnt_fresh_slot;
                s_reuse_slot      <= cnt_reuse_slot;
                s_fresh_blk       <= cnt_fresh_blk;
                s_reuse_blk       <= cnt_reuse_blk;
`ifndef BASE_MODE
                s_mc_hit          <= dut.mc_hit_cnt;
                s_mc_miss         <= dut.mc_miss_cnt;
                s_csr_7c3         <= dut.sec_stall_cnt;
`else
                s_mc_hit <= 0; s_mc_miss <= 0; s_csr_7c3 <= 0;
`endif
                s_alloc_ok        <= cnt_alloc_ok;
                s_alloc_err       <= cnt_alloc_err;
                s_free_ok         <= cnt_free_ok;
                s_free_err        <= cnt_free_err;
                s_faults          <= cnt_faults;
                s_traps           <= cnt_traps;
            end else if (mark_imm == 12'd2) begin
                in_region <= 0;
`ifndef BASE_MODE
                $display("REGION_END d_cyc=%0d d_freeze=%0d d_csr_7c3=%0d d_sec_stall=%0d d_hat_stall=%0d d_alloc_sec=%0d d_free_sec=%0d d_alloc_ex=%0d d_free_ex=%0d d_alloc_first_ex=%0d d_alloc_first_hat=%0d d_free_first_ex=%0d d_free_first_hat=%0d d_alloc_hit=%0d d_alloc_miss=%0d d_free_hit=%0d d_free_miss=%0d d_mc_stall=%0d d_bus_ov=%0d d_non_sec=%0d d_mc_hit=%0d d_mc_miss=%0d d_alloc=%0d d_alloc_err=%0d d_free=%0d d_free_err=%0d d_fault=%0d d_trap=%0d d_fresh_slot=%0d d_reuse_slot=%0d d_fresh_blk=%0d d_reuse_blk=%0d mbox0=%0d mbox1=%0d mbox2=%0d mbox3=%0d mbox4=%0d mbox5=%0d",
                    cyc - s_cyc, cnt_freeze - s_freeze, dut.sec_stall_cnt - s_csr_7c3,
                    cnt_sec_stall - s_sec_stall, cnt_hat_stall - s_hat_st,
                    cnt_alloc_sec_stall - s_alloc_sec, cnt_free_sec_stall - s_free_sec,
                    cnt_alloc_ex_sum - s_alloc_ex, cnt_free_ex_sum - s_free_ex,
                    cnt_alloc_first_ex_sum - s_alloc_first_ex, cnt_alloc_first_hat_sum - s_alloc_first_hat,
                    cnt_free_first_ex_sum - s_free_first_ex, cnt_free_first_hat_sum - s_free_first_hat,
                    cnt_alloc_hit_seen - s_alloc_hit_seen, cnt_alloc_hit_miss - s_alloc_hit_miss,
                    cnt_free_hit_seen - s_free_hit_seen, cnt_free_hit_miss - s_free_hit_miss,
                    cnt_mc_stall - s_mc_st, cnt_bus_overlap - s_bus_ov, cnt_non_sec_stall - s_non_sec,
                    dut.mc_hit_cnt - s_mc_hit, dut.mc_miss_cnt - s_mc_miss,
                    cnt_alloc_ok - s_alloc_ok, cnt_alloc_err - s_alloc_err,
                    cnt_free_ok - s_free_ok, cnt_free_err - s_free_err,
                    cnt_faults - s_faults, cnt_traps - s_traps,
                    cnt_fresh_slot - s_fresh_slot, cnt_reuse_slot - s_reuse_slot,
                    cnt_fresh_blk - s_fresh_blk, cnt_reuse_blk - s_reuse_blk,
                    u_ram._ram[15872], u_ram._ram[15873], u_ram._ram[15874], u_ram._ram[15875],
                    u_ram._ram[15876], u_ram._ram[15877]);
`else
                $display("REGION_END d_cyc=%0d d_freeze=%0d d_csr_7c3=0 d_sec_stall=0 d_hat_stall=0 d_alloc_sec=0 d_free_sec=0 d_alloc_ex=0 d_free_ex=0 d_alloc_first_ex=0 d_alloc_first_hat=0 d_free_first_ex=0 d_free_first_hat=0 d_alloc_hit=0 d_alloc_miss=0 d_free_hit=0 d_free_miss=0 d_mc_stall=0 d_bus_ov=0 d_non_sec=%0d d_mc_hit=0 d_mc_miss=0 d_alloc=0 d_alloc_err=0 d_free=0 d_free_err=0 d_fault=0 d_trap=0 d_fresh_slot=0 d_reuse_slot=0 d_fresh_blk=0 d_reuse_blk=0 mbox0=%0d mbox1=%0d mbox2=%0d mbox3=%0d mbox4=%0d mbox5=%0d",
                    cyc - s_cyc, cnt_freeze - s_freeze, cnt_non_sec_stall - s_non_sec,
                    u_ram._ram[15872], u_ram._ram[15873], u_ram._ram[15874], u_ram._ram[15875],
                    u_ram._ram[15876], u_ram._ram[15877]);
`endif
            end else if (mark_imm == 12'd99) begin
                $display("SIM_PASS cyc=%0d alloc_ok=%0d alloc_err=%0d free_ok=%0d free_err=%0d faults=%0d traps=%0d trap_rets=%0d mbox0=%0d mbox1=%0d mbox2=%0d mbox3=%0d mbox4=%0d mbox5=%0d",
                    cyc, cnt_alloc_ok, cnt_alloc_err, cnt_free_ok, cnt_free_err,
                    cnt_faults, cnt_traps, cnt_trap_rets,
                    u_ram._ram[15872], u_ram._ram[15873], u_ram._ram[15874], u_ram._ram[15875],
                    u_ram._ram[15876], u_ram._ram[15877]);
                if (log_ops) $fclose(fd_op);
                if (log_mc)  $fclose(fd_mc);
                $finish;
            end else if (mark_imm == 12'd98) begin
                $display("SIM_FAIL cyc=%0d mbox0=%0d mbox1=%0d mbox2=%0d",
                    cyc, u_ram._ram[15872], u_ram._ram[15873], u_ram._ram[15874]);
                if (log_ops) $fclose(fd_op);
                if (log_mc)  $fclose(fd_mc);
                $fatal(1, "FW_FAIL");
            end
        end
    end
endmodule
