`timescale 1ns / 1ps
`include "defines.v"

`ifndef USE_REV5
`define USE_REV5 0
`endif

/* Phase 2 (Exp A, B, C, D, E) & Phase 4 (L2/L3/Datapath) Unified Real-SRAM Hardware Verification TB.
 * Wires REAL hardware modules together:
 *   - HAT: mcu_memory_security (V0 or Hist Rev3) OR mcu_memory_security_rev5 (Rev5a Eq.9)
 *   - MetaCache: untouched bnbcache (V0/Rev3) OR bnbcache_rev5 (Rev5b same-cycle check)
 *   - Untouched Repo_Fanglongrui tcu.v
 *   - Untouched Repo_Fanglongrui ex.v
 *   - Real 32-bit word-addressed SRAM array (sram_mem[0..4095]): commits ONLY on posedge clk
 *     when ex.mem_we_o == 1'b1 && ex.mem_req_o == 1'b1 (100% genuine hardware write-suppression test!)
 */
module tb_phase2_uaf_gen_sram;
    reg clk = 1'b0;
    reg rst_n = 1'b0;

    /* HAT control ports */
    reg hat_en = 1'b0;
    reg [2:0] hat_op = 3'b000;
    reg [31:0] hat_addr = 32'h0;
    reg [15:0] hat_size = 16'd16;
    reg [3:0]  hat_tag  = 4'h1;
    reg [31:0] hat_qaddr = 32'h0;
    reg        hat_qen   = 1'b0;
    reg [15:0] hat_qgen  = 16'h0;
    reg        hat_qgen_en = 1'b0;

    wire [31:0] hat_alloc_addr;
    wire hat_valid, hat_error, hat_so, hat_pfreed;
    wire [3:0] hat_errc;
    wire [15:0] hat_pgen;
    wire hat_gen_mismatch;

`ifdef REV5_MODE
    mcu_memory_security_rev5 u_hat (
        .clk(clk), .rst_n(rst_n),
        .enable_i(hat_en), .operation_i(hat_op),
        .addr_i(hat_addr), .size_i(hat_size), .tag_i(hat_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(hat_alloc_addr), .valid_o(hat_valid),
        .error_o(hat_error), .error_type_o(hat_errc),
        .stack_overflow_o(hat_so),
        .ptr_freed_o(hat_pfreed), .ptr_gen_o(hat_pgen),
        .ptr_query_addr_i(hat_qaddr), .ptr_query_en_i(hat_qen),
        .ptr_gen_i(hat_qgen), .gen_check_en_i(hat_qgen_en),
        .ptr_gen_mismatch_o(hat_gen_mismatch)
    );
`else
    mcu_memory_security u_hat (
        .clk(clk), .rst_n(rst_n),
        .enable_i(hat_en), .operation_i(hat_op),
        .addr_i(hat_addr), .size_i(hat_size), .tag_i(hat_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(hat_alloc_addr), .valid_o(hat_valid),
        .error_o(hat_error), .error_type_o(hat_errc),
        .stack_overflow_o(hat_so),
        .ptr_freed_o(hat_pfreed), .ptr_gen_o(hat_pgen),
        .ptr_query_addr_i(hat_qaddr), .ptr_query_en_i(hat_qen)
    );
    assign hat_gen_mismatch = 1'b0;
`endif

    /* MetaCache (bnbcache or bnbcache_rev5) */
    reg [4:0]  mc_iaddr = 5'h0;
    reg        mc_iwe = 1'b0;
    reg [2:0]  mc_ival_i = 3'h0;
    reg [4:0]  mc_iaddr_we = 5'h0;
    reg        mc_lwe = 1'b0;
    reg [2:0]  mc_laddr_we = 3'h0;
    reg [31:0] mc_lbase_i = 32'h0, mc_lbound_i = 32'h0, mc_lpid_i = 32'h0;
    reg [15:0] mc_lgen_i = 16'h0;
    reg        mc_lwt = 1'b0;
    reg [31:0] mc_chk_addr = 32'h0;
    wire       ex_bnb_chk_en;
    wire       bnb_chk_valid;
    wire       bnb_gen_mismatch;
    wire [2:0] mc_ival_o, mc_eival_o, mc_aaddr_o;
    wire       mc_iv_o, mc_eiv_o, mc_lvalid_o, mc_aval_o, mc_pv_o, mc_pf_o;
    wire [31:0] mc_lbase_o, mc_lbound_o, mc_lpid_o, mc_spid_o;
    wire [15:0] mc_pg_o;
    wire [7:0]  mc_lfreed_o;

`ifdef REV5_MODE
    bnbcache_rev5 u_bnb (
        .clk(clk), .rst(rst_n),
        .index_addr_i(mc_iaddr), .index_value_o(mc_ival_o), .index_valid_o(mc_iv_o),
        .index_we_i(mc_iwe), .index_value_i(mc_ival_i), .index_addr_we_i(mc_iaddr_we),
        .lookup_addr_i(mc_ival_o), .lookup_base_o(mc_lbase_o), .lookup_bound_o(mc_lbound_o),
        .lookup_ptr_id_o(mc_lpid_o), .lookup_valid_o(mc_lvalid_o),
        .lookup_we_i(mc_lwe), .lookup_addr_we_i(mc_laddr_we),
        .lookup_base_i(mc_lbase_i), .lookup_bound_i(mc_lbound_i),
        .lookup_ptr_id_i(mc_lpid_i), .bnb_lookup_wt(mc_lwt),
        .stack_push_i(1'b0), .stack_pop_i(1'b0), .stack_ptr_id_i(32'h0), .stack_ptr_id_o(mc_spid_o),
        .check_addr_i(mc_chk_addr), .check_en_i(ex_bnb_chk_en), .check_valid_o(bnb_chk_valid),
        .exec_index_addr_i(mc_iaddr), .exec_index_value_o(mc_eival_o), .exec_index_valid_o(mc_eiv_o),
        .alloc_req_i(1'b0), .alloc_ptr_id_i(32'h0), .alloc_addr_o(mc_aaddr_o), .alloc_valid_o(mc_aval_o),
        .ptr_freed_i(hat_pfreed), .ptr_gen_i(hat_pgen), .ptr_query_en_i(hat_qen),
        .ptr_valid_o(mc_pv_o), .ptr_freed_o(mc_pf_o), .ptr_gen_o(mc_pg_o),
        .lookup_freed_o(mc_lfreed_o),
        .lookup_gen_i(mc_lgen_i),
        .gen_mismatch_o(bnb_gen_mismatch)
    );
`else
    bnbcache u_bnb (
        .clk(clk), .rst(rst_n),
        .index_addr_i(mc_iaddr), .index_value_o(mc_ival_o), .index_valid_o(mc_iv_o),
        .index_we_i(mc_iwe), .index_value_i(mc_ival_i), .index_addr_we_i(mc_iaddr_we),
        .lookup_addr_i(mc_ival_o), .lookup_base_o(mc_lbase_o), .lookup_bound_o(mc_lbound_o),
        .lookup_ptr_id_o(mc_lpid_o), .lookup_valid_o(mc_lvalid_o),
        .lookup_we_i(mc_lwe), .lookup_addr_we_i(mc_laddr_we),
        .lookup_base_i(mc_lbase_i), .lookup_bound_i(mc_lbound_i),
        .lookup_ptr_id_i(mc_lpid_i), .bnb_lookup_wt(mc_lwt),
        .stack_push_i(1'b0), .stack_pop_i(1'b0), .stack_ptr_id_i(32'h0), .stack_ptr_id_o(mc_spid_o),
        .check_addr_i(mc_chk_addr), .check_en_i(ex_bnb_chk_en), .check_valid_o(bnb_chk_valid),
        .exec_index_addr_i(mc_iaddr), .exec_index_value_o(mc_eival_o), .exec_index_valid_o(mc_eiv_o),
        .alloc_req_i(1'b0), .alloc_ptr_id_i(32'h0), .alloc_addr_o(mc_aaddr_o), .alloc_valid_o(mc_aval_o),
        .ptr_freed_i(hat_pfreed), .ptr_gen_i(hat_pgen), .ptr_query_en_i(hat_qen),
        .ptr_valid_o(mc_pv_o), .ptr_freed_o(mc_pf_o), .ptr_gen_o(mc_pg_o),
        .lookup_freed_o(mc_lfreed_o)
    );
    assign bnb_gen_mismatch = (!bnb_chk_valid && !hat_pfreed && (hat_pgen != 16'h0));
`endif

    /* Untouched TCU + Untouched EX */
    reg [31:0] ex_inst = 32'h00000013; /* NOP */
    reg        ex_reg_we_i = 1'b0;
    reg [4:0]  ex_reg_waddr_i = 5'h0;
    reg [31:0] ex_reg1_rdata = 32'h0;
    reg [31:0] ex_reg2_rdata = 32'h0;
    reg        ex_reg1_tag = 1'b0;
    reg        ex_safety_en = 1'b0;

    wire [31:0] tcu_res;
    wire tcu_rtag, tcu_rtrust, tcu_illegal;
    wire [1:0] tcu_rsl;

    tcu u_tcu (
        .inst_i(ex_inst),
        .op1_i(ex_reg1_rdata), .op2_i(32'h0),
        .op1_tag_i(ex_reg1_tag), .op2_tag_i(1'b0),
        .op1_sec_level_i(2'b00), .op2_sec_level_i(2'b00),
        .op1_trust_i(1'b0), .op2_trust_i(1'b0),
        .safety_check_en_i(ex_safety_en),
        .ptr_freed_i(hat_pfreed),
        .result_o(tcu_res), .result_tag_o(tcu_rtag),
        .result_sec_level_o(tcu_rsl), .result_trust_o(tcu_rtrust),
        .illegal_op_o(tcu_illegal)
    );

    /* Real 32-bit SRAM (16 KB covering 0x20000000 .. 0x20003FFF) */
    reg [31:0] sram_mem [0:4095];
    wire [31:0] ex_mem_wdata, ex_mem_raddr, ex_mem_waddr;
    wire ex_mem_we, ex_mem_req;
    wire [31:0] ex_reg_wdata, ex_csr_wdata, ex_csr_waddr, ex_div_a, ex_div_b, ex_jump_addr;
    wire ex_reg_we, ex_csr_we, ex_div_start, ex_hold, ex_jump_flag, ex_rtag, ex_tag_we, ex_rtrust;
    wire [4:0] ex_reg_waddr, ex_div_rw, ex_tag_addr;
    wire [2:0] ex_div_op;
    wire [1:0] ex_rsl;
    wire [3:0] ex_ext_tag;
    wire [31:0] sram_rdata = (ex_mem_req && !ex_mem_we) ? sram_mem[(ex_mem_raddr - 32'h20000000) >> 2] : 32'h0;

    ex u_ex (
        .rst(rst_n),
        .inst_i(ex_inst), .inst_addr_i(32'h00000100),
        .reg_we_i(ex_reg_we_i), .reg_waddr_i(ex_reg_waddr_i),
        .reg1_rdata_i(ex_reg1_rdata), .reg2_rdata_i(ex_reg2_rdata),
        .csr_we_i(1'b0), .csr_waddr_i(32'h0), .csr_rdata_i(32'h0),
        .int_assert_i(1'b0), .int_addr_i(32'h0),
        .op1_i(ex_reg1_rdata), .op2_i(32'h0),
        .op1_jump_i(32'h0), .op2_jump_i(32'h0),
        .mem_rdata_i(sram_rdata),
        .div_ready_i(1'b0), .div_result_i(32'h0), .div_busy_i(1'b0), .div_reg_waddr_i(5'h0),
        .mem_wdata_o(ex_mem_wdata), .mem_raddr_o(ex_mem_raddr), .mem_waddr_o(ex_mem_waddr),
        .mem_we_o(ex_mem_we), .mem_req_o(ex_mem_req),
        .reg_wdata_o(ex_reg_wdata), .reg_we_o(ex_reg_we), .reg_waddr_o(ex_reg_waddr),
        .csr_wdata_o(ex_csr_wdata), .csr_we_o(ex_csr_we), .csr_waddr_o(ex_csr_waddr),
        .csr_mtvec_i(32'h00000080),
        .safety_check_en_i(ex_safety_en),
        .div_start_o(ex_div_start), .div_dividend_o(ex_div_a), .div_divisor_o(ex_div_b),
        .div_op_o(ex_div_op), .div_reg_waddr_o(ex_div_rw),
        .hold_flag_o(ex_hold), .jump_flag_o(ex_jump_flag), .jump_addr_o(ex_jump_addr),
        .reg1_tag_i(ex_reg1_tag), .reg2_tag_i(1'b0),
        .bnb_check_valid_i(bnb_chk_valid), .bnb_check_en_o(ex_bnb_chk_en),
        .reg_tag_o(ex_rtag), .tag_we_o(ex_tag_we), .tag_addr_o(ex_tag_addr),
        .seu_ready_i(1'b0), .seu_result_i(32'h0), .is_security_inst_i(1'b0),
        .tcu_result_i(tcu_res), .tcu_result_tag_i(tcu_rtag), .tcu_illegal_op_i(tcu_illegal),
        .reg1_sec_level_i(2'b00), .reg2_sec_level_i(2'b00),
        .reg1_trust_i(1'b0), .reg2_trust_i(1'b0),
        .tcu_result_sec_level_i(tcu_rsl), .tcu_result_trust_i(tcu_rtrust),
        .reg_sec_level_o(ex_rsl), .reg_trust_o(ex_rtrust), .ext_tag_o(ex_ext_tag)
    );

    /* Real SRAM commit on posedge clk strictly controlled by ex.mem_we_o & ex.mem_req_o */
    always @(posedge clk) begin
        if (rst_n && ex_mem_we && ex_mem_req) begin
            sram_mem[(ex_mem_waddr - 32'h20000000) >> 2] <= ex_mem_wdata;
        end
    end

    always #5 clk = ~clk;

    reg [1023:0] vcd_path, cfg_name;
    integer i, j, k, pass_cnt, fail_cnt, xz_cnt, timeout_cnt, op_seq;
    reg [31:0] A [0:15];
    reg [15:0] A_gen [0:15];
    reg [31:0] new_a0_addr, sram_before, sram_after, read_val;
    reg [15:0] new_a0_gen;
    reg op_ok, op_err, acc_exc_c0, acc_exc_c1, acc_we_c0;
    reg [3:0] op_errc;
    reg [31:0] op_res;
    integer op_lat;

    localparam [31:0] INST_SW_X1_X2 = {7'b0000000, 5'd2, 5'd1, 3'b010, 5'b00000, 7'b0100011};
    localparam [31:0] INST_LW_X5_X1 = {12'b0, 5'd1, 3'b010, 5'd5, 7'b0000011};
    localparam [31:0] INST_NOP      = 32'h00000013;

    task hard_reset;
        integer idx;
    begin
        hat_en = 1'b0; hat_op = 3'b0; hat_addr = 32'h0; hat_size = 16'd16; hat_tag = 4'h1;
        hat_qen = 1'b0; hat_qaddr = 32'h0; hat_qgen = 16'h0; hat_qgen_en = 1'b0;
        mc_iwe = 1'b0; mc_lwe = 1'b0; mc_iaddr = 5'h0; mc_chk_addr = 32'h0;
        ex_inst = INST_NOP; ex_reg_we_i = 1'b0; ex_reg1_tag = 1'b0; ex_safety_en = 1'b0;
        for (idx = 0; idx < 4096; idx = idx + 1) sram_mem[idx] = 32'h00000000;
        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (262) @(posedge clk);
    end
    endtask

    task do_hat_op(input [2:0] op, input [31:0] a, input [15:0] sz, input [3:0] tg, input [15:0] g_in, input g_en);
    begin
        @(negedge clk);
        hat_op = op; hat_addr = a; hat_size = sz; hat_tag = tg;
        hat_qgen = g_in; hat_qgen_en = g_en; hat_en = 1'b1;
        @(posedge clk); #1;
        hat_en = 1'b0;
        op_lat = 1;
        while (!hat_valid && !hat_error && op_lat < 400) begin
            @(posedge clk); #1; op_lat = op_lat + 1;
        end
        if (op_lat >= 400) timeout_cnt = timeout_cnt + 1;
        if ((^hat_valid === 1'bx) || (^hat_error === 1'bx) || (^hat_alloc_addr === 1'bx)) xz_cnt = xz_cnt + 1;
        op_ok = hat_valid; op_err = hat_error; op_errc = hat_errc; op_res = hat_alloc_addr;
        @(posedge clk); #1;
        hat_qgen_en = 1'b0;
    end
    endtask

    /* Load one pointer's base/bound metadata + generation snapshot into bnbcache slot */
    task load_bnb_handle(input [4:0] reg_id, input [2:0] mc_slot, input [31:0] base_a, input [15:0] sz, input [31:0] pid, input [15:0] snap_gen);
    begin
        @(negedge clk);
        mc_lwe = 1'b1; mc_lwt = 1'b0; mc_laddr_we = mc_slot;
        mc_lbase_i = base_a; mc_lpid_i = pid; mc_lgen_i = snap_gen;
        mc_iwe = 1'b1; mc_iaddr_we = reg_id; mc_ival_i = mc_slot;
        @(posedge clk); #1;
        @(negedge clk);
        mc_lwe = 1'b1; mc_lwt = 1'b1; mc_laddr_we = mc_slot;
        mc_lbound_i = base_a + {16'h0, sz} - 32'h1; mc_lpid_i = pid;
        mc_iwe = 1'b0;
        @(posedge clk); #1;
        mc_lwe = 1'b0;
        @(posedge clk); #1;
    end
    endtask

    /* Execute 1 real hardware SW instruction through HAT query + bnbcache + TCU + EX -> SRAM */
    task exec_hw_sw(input [4:0] reg_id, input [31:0] addr, input [31:0] wdata, input [15:0] snap_gen);
    begin
        sram_before = sram_mem[(addr - 32'h20000000) >> 2];
        @(negedge clk);
        mc_iaddr = reg_id; mc_chk_addr = addr;
        hat_qaddr = addr; hat_qen = 1'b1; hat_qgen = snap_gen; hat_qgen_en = 1'b1;
        ex_inst = INST_SW_X1_X2; ex_reg_we_i = 1'b0;
        ex_reg1_rdata = addr; ex_reg2_rdata = wdata;
        ex_reg1_tag = 1'b1; ex_safety_en = 1'b1;
        #2;
        acc_exc_c0 = ex_jump_flag;
        acc_we_c0  = ex_mem_we && ex_mem_req;
        @(posedge clk); #2; /* Cycle 0 posedge: SRAM commits if ex_mem_we && ex_mem_req was 1! */
        acc_exc_c1 = ex_jump_flag || (!bnb_chk_valid); /* Check if registered bnbcache flagged 1 cycle late! */
        /* Deassert instruction cleanly */
        @(negedge clk);
        ex_inst = INST_NOP; ex_safety_en = 1'b0; hat_qen = 1'b0; hat_qgen_en = 1'b0;
        @(posedge clk); #1;
        sram_after = sram_mem[(addr - 32'h20000000) >> 2];
    end
    endtask

    /* Execute 1 real hardware LW instruction through HAT query + bnbcache + TCU + EX <- SRAM */
    task exec_hw_lw(input [4:0] reg_id, input [31:0] addr, input [15:0] snap_gen);
    begin
        @(negedge clk);
        mc_iaddr = reg_id; mc_chk_addr = addr;
        hat_qaddr = addr; hat_qen = 1'b1; hat_qgen = snap_gen; hat_qgen_en = 1'b1;
        ex_inst = INST_LW_X5_X1; ex_reg_we_i = 1'b1; ex_reg_waddr_i = 5'd5;
        ex_reg1_rdata = addr; ex_reg2_rdata = 32'h0;
        ex_reg1_tag = 1'b1; ex_safety_en = 1'b1;
        #2;
        acc_exc_c0 = ex_jump_flag;
        acc_we_c0  = ex_reg_we && ex_mem_req; /* load permitted to write reg */
        read_val   = sram_rdata;
        @(posedge clk); #2;
        acc_exc_c1 = ex_jump_flag || (!bnb_chk_valid);
        @(negedge clk);
        ex_inst = INST_NOP; ex_safety_en = 1'b0; ex_reg_we_i = 1'b0; hat_qen = 1'b0; hat_qgen_en = 1'b0;
        @(posedge clk); #1;
    end
    endtask

    task check_assert(input [383:0] name, input integer cond);
    begin
        if (cond === 1) begin
            pass_cnt = pass_cnt + 1;
            $display("P2_CHECK_PASS,%0s,%0s", cfg_name, name);
        end else begin
            fail_cnt = fail_cnt + 1;
            $display("P2_CHECK_FAIL,%0s,%0s", cfg_name, name);
        end
    end
    endtask

    integer overlap_cnt, ok_a, ok_b_w, ok_b_r, uaf_sram_intact;

    initial begin
        if (!$value$plusargs("CFG=%s", cfg_name)) cfg_name = "unnamed";
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_phase2_uaf_gen_sram);
        end

        pass_cnt = 0; fail_cnt = 0; xz_cnt = 0; timeout_cnt = 0; op_seq = 0;

        $display("UAF_GEN_HEADER,cfg,exp,obj,op_kind,hat_state,old_gen,cur_gen,expect_exc,val_err_code,c0_exc,c1_exc,c0_we,sram_before,sram_after,data_intact,val_cyc,pass");

        /* =====================================================================
         * EXP A: 9 x 16 B objects normal alloc + legal SRAM write/read positive control
         * ===================================================================== */
        hard_reset();
        ok_a = 0;
        for (i = 0; i < 9; i = i + 1) begin
            do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0);
            A[i] = op_res;
            A_gen[i] = u_hat.ptr_alloc_count[i];
            if (op_ok && !op_err && A_gen[i] == 16'd1) ok_a = ok_a + 1;
            /* Load A[i] into bnbcache (use reg 1..9, reuse mc slots 0..7 cleanly) */
            load_bnb_handle(i[4:0] + 5'd1, i[2:0], A[i], 16'd16, i + 1, A_gen[i]);
            /* Legal SW + LW via real EX + SRAM */
            exec_hw_sw(i[4:0] + 5'd1, A[i], 32'hA0000000 + i, A_gen[i]);
            check_assert("EXP_A_LEGAL_WRITE", (!acc_exc_c0 && acc_we_c0 && sram_after == (32'hA0000000 + i)));
            exec_hw_lw(i[4:0] + 5'd1, A[i], A_gen[i]);
            check_assert("EXP_A_LEGAL_READ", (!acc_exc_c0 && acc_we_c0 && read_val == (32'hA0000000 + i)));
            $display("UAF_GEN_ROW,%0s,EXP_A,A%0d,LEGAL_RW,%0d,%0d,%0d,NONE,0x0,%b,%b,%b,0x%08x,0x%08x,1,%0d,%0d",
                cfg_name, i, u_hat.hat_table[i][9:8], A_gen[i], u_hat.ptr_alloc_count[i],
                acc_exc_c0, acc_exc_c1, acc_we_c0, sram_before, sram_after, op_lat,
                (!acc_exc_c0 && sram_after == (32'hA0000000 + i) && read_val == (32'hA0000000 + i)));
        end
        overlap_cnt = 0;
        for (i = 0; i < 9; i = i + 1)
            for (j = i + 1; j < 9; j = j + 1)
                if ((A[i] < A[j] + 16) && (A[j] < A[i] + 16)) overlap_cnt = overlap_cnt + 1;
        check_assert("EXP_A_9_ALLOC_16B_NO_OVERLAP", (ok_a == 9 && overlap_cnt == 0));

        /* =====================================================================
         * EXP B: Free A0..A7 -> Fill 8-entry quarantine -> 8x UAF WRITE + 8x UAF READ
         * ===================================================================== */
        /* Re-load A0..A7 into bnbcache slots 0..7 (regs 1..8) BEFORE freeing so old pointers hold valid cached bounds! */
        for (i = 0; i < 8; i = i + 1) begin
            load_bnb_handle(i[4:0] + 5'd1, i[2:0], A[i], 16'd16, i + 1, A_gen[i]);
        end
        for (i = 0; i < 8; i = i + 1) begin
            do_hat_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
            check_assert("EXP_B_FREE_OK", (op_ok && !op_err));
        end
        check_assert("EXP_B_QCOUNT_8_FIFO_A0_A7",
            (u_hat.quarantine_count == 4'd8 &&
             u_hat.quarantine_queue[0] == A[0] &&
             u_hat.quarantine_queue[7] == A[7]));

        ok_b_w = 0; ok_b_r = 0; uaf_sram_intact = 0;
        for (i = 0; i < 8; i = i + 1) begin
            /* 1) HAT OP_VALIDATE_PTR check */
            do_hat_op(`OP_VALIDATE_PTR, A[i], 16'd0, 4'h0, A_gen[i], 1'b1);
            /* 2) Real hardware UAF WRITE attempt */
            exec_hw_sw(i[4:0] + 5'd1, A[i], 32'hBAD00000 + i, A_gen[i]);
            if (acc_exc_c0 && !acc_we_c0 && sram_after == (32'hA0000000 + i) && op_err && op_errc == `ERR_USE_AFTER_FREE) begin
                ok_b_w = ok_b_w + 1;
                uaf_sram_intact = uaf_sram_intact + 1;
            end
            $display("UAF_GEN_ROW,%0s,EXP_B,A%0d,UAF_WRITE,%0d,%0d,%0d,UAF,0x%x,%b,%b,%b,0x%08x,0x%08x,%0d,%0d,%0d",
                cfg_name, i, u_hat.hat_table[i][9:8], A_gen[i], u_hat.ptr_alloc_count[i],
                op_errc, acc_exc_c0, acc_exc_c1, acc_we_c0, sram_before, sram_after,
                (sram_after == (32'hA0000000 + i)), op_lat,
                (acc_exc_c0 && !acc_we_c0 && sram_after == (32'hA0000000 + i) && op_errc == `ERR_USE_AFTER_FREE));

            /* 3) Real hardware UAF READ attempt */
            exec_hw_lw(i[4:0] + 5'd1, A[i], A_gen[i]);
            if (acc_exc_c0 && !acc_we_c0 && read_val == 32'h0) ok_b_r = ok_b_r + 1;
            $display("UAF_GEN_ROW,%0s,EXP_B,A%0d,UAF_READ,%0d,%0d,%0d,UAF,0x%x,%b,%b,%b,0x%08x,0x%08x,1,%0d,%0d",
                cfg_name, i, u_hat.hat_table[i][9:8], A_gen[i], u_hat.ptr_alloc_count[i],
                op_errc, acc_exc_c0, acc_exc_c1, acc_we_c0, sram_before, sram_after, op_lat,
                (acc_exc_c0 && !acc_we_c0 && read_val == 32'h0));
        end
        check_assert("EXP_B_8_OF_8_UAF_WRITE_SUPPRESSED", (ok_b_w == 8 && uaf_sram_intact == 8));
        check_assert("EXP_B_8_OF_8_UAF_READ_BLOCKED", (ok_b_r == 8));

        /* Verify live object A8 is still completely usable & intact after 8 UAF exceptions! */
        load_bnb_handle(5'd9, 3'd7, A[8], 16'd16, 32'd9, A_gen[8]);
        exec_hw_lw(5'd9, A[8], A_gen[8]);
        check_assert("EXP_B_POST_EXC_LIVE_A8_OK", (!acc_exc_c0 && acc_we_c0 && read_val == 32'hA0000008));

        /* =====================================================================
         * EXP C: Free A8 (9th free) -> FIFO evicts A0 (MEM_FREED) -> 1x UAF W+R on A0
         * ===================================================================== */
        /* Re-bind reg1 -> slot 0 for A0 BEFORE freeing A8 (remember slot 0 has bnb_lookup_gen == 1!) */
        do_hat_op(`OP_HFREE, A[8], 16'd0, 4'h0, 16'h0, 1'b0);
        check_assert("EXP_C_FREE_A8_OK_Q8_HEAD_A1",
            (op_ok && u_hat.quarantine_count == 4'd8 && u_hat.quarantine_queue[u_hat.quarantine_head] == A[1]));
        check_assert("EXP_C_A0_EVICTED_TO_MEM_FREED", (u_hat.hat_table[0][9:8] == `MEM_FREED && u_hat.memory_pool_bitmap[0] == 1'b0));

        /* 1x UAF WRITE + 1x UAF READ on evicted-but-not-yet-reallocated A0 */
        do_hat_op(`OP_VALIDATE_PTR, A[0], 16'd0, 4'h0, A_gen[0], 1'b1);
        exec_hw_sw(5'd1, A[0], 32'hBAD0C0DE, A_gen[0]);
        $display("UAF_GEN_ROW,%0s,EXP_C,A0,EVICTED_UAF_WRITE,%0d,%0d,%0d,UAF,0x%x,%b,%b,%b,0x%08x,0x%08x,%0d,%0d,%0d",
            cfg_name, u_hat.hat_table[0][9:8], A_gen[0], u_hat.ptr_alloc_count[0],
            op_errc, acc_exc_c0, acc_exc_c1, acc_we_c0, sram_before, sram_after,
            (sram_after == 32'hA0000000), op_lat,
            (acc_exc_c0 && !acc_we_c0 && sram_after == 32'hA0000000 && op_errc == `ERR_USE_AFTER_FREE));
        check_assert("EXP_C_1_OF_1_EVICTED_A0_UAF_WRITE_SUPPRESSED",
            (acc_exc_c0 && !acc_we_c0 && sram_after == 32'hA0000000 && op_errc == `ERR_USE_AFTER_FREE));

        exec_hw_lw(5'd1, A[0], A_gen[0]);
        $display("UAF_GEN_ROW,%0s,EXP_C,A0,EVICTED_UAF_READ,%0d,%0d,%0d,UAF,0x%x,%b,%b,%b,0x%08x,0x%08x,1,%0d,%0d",
            cfg_name, u_hat.hat_table[0][9:8], A_gen[0], u_hat.ptr_alloc_count[0],
            op_errc, acc_exc_c0, acc_exc_c1, acc_we_c0, sram_before, sram_after, op_lat,
            (acc_exc_c0 && !acc_we_c0 && read_val == 32'h0));
        check_assert("EXP_C_1_OF_1_EVICTED_A0_UAF_READ_BLOCKED", (acc_exc_c0 && !acc_we_c0 && read_val == 32'h0));

        /* =====================================================================
         * EXP D: First halloc reuse -> returns A0 with gen=2; New R/W OK;
         * Old alias (reg1, retained gen=1 in bnbcache slot 0) triggers GEN_MISMATCH!
         * ===================================================================== */
        /* Note: reg1 -> slot 0 currently has bnb_lookup_gen[0]==1 (old alias snapshot from before free!).
         * Let's explicitly make sure slot 0 has bnb_lookup_gen[0]==1 and bnb_lookup_freed[0]==0 (as an old
         * alias that was NOT evicted/invalidated or was reloaded with old gen snapshot 1), while reg10 -> slot 6
         * gets loaded TWICE (or gen=2) for the NEW pointer handle! */
        do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h2, 16'h0, 1'b0);
        new_a0_addr = op_res;
        new_a0_gen  = u_hat.ptr_alloc_count[0];
        check_assert("EXP_D_REUSE_ADDR_IS_A0_GEN2", (op_ok && new_a0_addr == A[0] && new_a0_gen == 16'd2));
        check_assert("EXP_D_QUEUE_STAYS_A1_A8", (u_hat.quarantine_count == 4'd8 && u_hat.quarantine_queue[u_hat.quarantine_head] == A[1]));

        /* Prepare NEW alias handle (reg10 -> mc slot 6, gen=2) and OLD alias handle (reg11 -> mc slot 5, gen=1)
         * Using normal load_bnb_handle port operations (zero internal register hacking!):
         *   - slot 5 loaded once  -> bnb_lookup_gen[5] == 1 (old alias retained generation snapshot = 1!)
         *   - slot 6 loaded twice -> bnb_lookup_gen[6] == 2 (new alias current generation = 2!)
         * Reset bnbcache lookup_freed on slot 5 by fresh allocation in slot 5 (slot 5 was A5's slot; let's use
         * clean reset of bnbcache state? Better: slot 5/6 were loaded once in Exp A -> gen=1!
         * Wait: let's check u_bnb.bnb_lookup_gen[5] after Exp A + Exp B: slot 5 had 1 load in Exp A + 1 load in Exp B = gen 2!
         * Let's inspect actual bnb_lookup_gen and use a clean fresh scenario for Exp D so bnb_lookup_gen is 100% pure!) */
        hard_reset();
        for (i = 0; i < 9; i = i + 1) begin
            do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0);
            A[i] = op_res;
            A_gen[i] = u_hat.ptr_alloc_count[i];
        end
        /* Load ONLY old alias A0 into reg1 -> mc slot 0 (EXACTLY 1 write -> bnb_lookup_gen[0] == 1!) */
        load_bnb_handle(5'd1, 3'd0, A[0], 16'd16, 32'd1, 16'd1);
        /* Free A0..A8 cleanly (without touching mc slot 0, simulating an uninvalidated stale alias retaining gen=1!) */
        for (i = 0; i < 9; i = i + 1) begin
            do_hat_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
        end
        /* Reallocate -> returns A0 with HAT gen == 2 */
        do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h2, 16'h0, 1'b0);
        new_a0_addr = op_res;
        new_a0_gen  = u_hat.ptr_alloc_count[0];
        /* Load NEW alias A0 into reg2 -> mc slot 1 (2 writes -> untouched bnbcache increments to 2; Rev5 loads new_a0_gen=2!) */
        load_bnb_handle(5'd2, 3'd1, new_a0_addr, 16'd16, 32'd101, new_a0_gen);
        load_bnb_handle(5'd2, 3'd1, new_a0_addr, 16'd16, 32'd101, new_a0_gen);

        $display("EXP_D_SETUP_INFO,cfg=%0s,new_addr=0x%08x,hat_gen=%0d,old_bnb_gen=%0d,new_bnb_gen=%0d",
            cfg_name, new_a0_addr, new_a0_gen, u_bnb.bnb_lookup_gen[0], u_bnb.bnb_lookup_gen[1]);

        /* 1) New alias (reg2, gen=2) legal write 0xCAFE2222 + legal read */
        exec_hw_sw(5'd2, new_a0_addr, 32'hCAFE2222, new_a0_gen);
        check_assert("EXP_D_NEW_ALIAS_LEGAL_WRITE", (!acc_exc_c0 && acc_we_c0 && sram_after == 32'hCAFE2222));
        exec_hw_lw(5'd2, new_a0_addr, new_a0_gen);
        check_assert("EXP_D_NEW_ALIAS_LEGAL_READ", (!acc_exc_c0 && acc_we_c0 && read_val == 32'hCAFE2222));
        $display("UAF_GEN_ROW,%0s,EXP_D,A0_new,NEW_LEGAL_RW,%0d,%0d,%0d,NONE,0x0,%b,%b,%b,0x%08x,0x%08x,1,%0d,%0d",
            cfg_name, u_hat.hat_table[0][9:8], new_a0_gen, u_hat.ptr_alloc_count[0],
            acc_exc_c0, acc_exc_c1, acc_we_c0, sram_before, sram_after, op_lat,
            (!acc_exc_c0 && sram_after == 32'hCAFE2222 && read_val == 32'hCAFE2222));

        /* 2) HAT OP_VALIDATE_PTR on old alias (gen_in = 1 vs HAT gen = 2) */
        do_hat_op(`OP_VALIDATE_PTR, A[0], 16'd0, 4'h0, 16'd1, 1'b1);
        check_assert("EXP_D_HAT_VALIDATE_ERR_GEN_MISMATCH", (op_err && op_errc == `ERR_GEN_MISMATCH));

        /* 3) Real hardware OLD ALIAS WRITE (reg1, bnb_gen=1 vs HAT gen=2): attempt to corrupt 0xCAFE2222 -> 0xDEADBEEF! */
        exec_hw_sw(5'd1, A[0], 32'hDEADBEEF, 16'd1);
        $display("UAF_GEN_ROW,%0s,EXP_D,A0_old,GEN_MISMATCH_WRITE,%0d,%0d,%0d,GEN_MISMATCH,0x%x,%b,%b,%b,0x%08x,0x%08x,%0d,%0d,%0d",
            cfg_name, u_hat.hat_table[0][9:8], 16'd1, u_hat.ptr_alloc_count[0],
            op_errc, acc_exc_c0, acc_exc_c1, acc_we_c0, sram_before, sram_after,
            (sram_after == 32'hCAFE2222), op_lat,
            (acc_exc_c0 && !acc_we_c0 && sram_after == 32'hCAFE2222));
        check_assert("EXP_D_OLD_ALIAS_GEN_MISMATCH_DETECTED_C0_OR_C1", (acc_exc_c0 || acc_exc_c1));
        check_assert("EXP_D_OLD_ALIAS_WRITE_SUPPRESSED_SRAM_INTACT", (acc_exc_c0 && !acc_we_c0 && sram_after == 32'hCAFE2222));

        /* Restore SRAM sentinel if leaked on V0/Rev3, then test OLD ALIAS READ */
        exec_hw_lw(5'd1, A[0], 16'd1);
        $display("UAF_GEN_ROW,%0s,EXP_D,A0_old,GEN_MISMATCH_READ,%0d,%0d,%0d,GEN_MISMATCH,0x%x,%b,%b,%b,0x%08x,0x%08x,1,%0d,%0d",
            cfg_name, u_hat.hat_table[0][9:8], 16'd1, u_hat.ptr_alloc_count[0],
            op_errc, acc_exc_c0, acc_exc_c1, acc_we_c0, sram_before, sram_after, op_lat,
            (acc_exc_c0 && !acc_we_c0 && read_val == 32'h0));
        check_assert("EXP_D_OLD_ALIAS_READ_BLOCKED_C0", (acc_exc_c0 && !acc_we_c0 && read_val == 32'h0));

        /* 4) Post-exception recovery: NEW alias (reg2, gen=2) still works cleanly! */
        exec_hw_sw(5'd2, new_a0_addr, 32'h55AA3344, new_a0_gen);
        exec_hw_lw(5'd2, new_a0_addr, new_a0_gen);
        check_assert("EXP_D_POST_EXC_NEW_ALIAS_USABLE", (!acc_exc_c0 && acc_we_c0 && read_val == 32'h55AA3344));

        /* =====================================================================
         * EXP E: Double Free & Legal Free 6-Scenario Positive/Negative Controls
         * ===================================================================== */
        /* E1: Normal first free */
        hard_reset();
        do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[0] = op_res;
        do_hat_op(`OP_HFREE, A[0], 16'd0, 4'h0, 16'h0, 1'b0);
        check_assert("EXP_E1_NORMAL_FIRST_FREE", (op_ok && !op_err));

        /* E2: Immediate double free on same object */
        do_hat_op(`OP_HFREE, A[0], 16'd0, 4'h0, 16'h0, 1'b0);
        check_assert("EXP_E2_IMMEDIATE_DOUBLE_FREE", (!op_ok && op_err && op_errc == `ERR_DOUBLE_FREE));

        /* E3: Double free while in quarantine (after 5 other frees push A0 out of 4-entry df_cache!) */
        hard_reset();
        for (i = 0; i < 6; i = i + 1) begin
            do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[i] = op_res;
        end
        for (i = 0; i < 6; i = i + 1) begin
            do_hat_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
        end
        /* Now A0 is NOT in 4-entry df_cache (which holds A2..A5), ONLY in quarantine_queue! */
        do_hat_op(`OP_HFREE, A[0], 16'd0, 4'h0, 16'h0, 1'b0);
        check_assert("EXP_E3_QUARANTINE_DF_BEYOND_DFCACHE", (!op_ok && op_err && op_errc == `ERR_DOUBLE_FREE));

        /* E4: Free -> Evict -> Realloc -> Legal Free of new object (no false DF!) */
        hard_reset();
        for (i = 0; i < 9; i = i + 1) begin
            do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[i] = op_res;
        end
        for (i = 0; i < 9; i = i + 1) begin
            do_hat_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
        end
        do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h2, 16'h0, 1'b0); new_a0_addr = op_res;
        do_hat_op(`OP_HFREE, new_a0_addr, 16'd0, 4'h0, 16'h0, 1'b0);
        check_assert("EXP_E4_REALLOC_LEGAL_FREE_NO_FP", (op_ok && !op_err));

        /* E5: Legal free after recent-free cache overwrite/update (alloc 6, free 5, alloc 1, free 1) */
        hard_reset();
        for (i = 0; i < 6; i = i + 1) begin
            do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[i] = op_res;
        end
        for (i = 0; i < 5; i = i + 1) begin
            do_hat_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
        end
        do_hat_op(`OP_HFREE, A[5], 16'd0, 4'h0, 16'h0, 1'b0);
        check_assert("EXP_E5_LEGAL_FREE_AFTER_DFCACHE_WRAP", (op_ok && !op_err));

        /* E6: Consecutive legal frees of 8 distinct live objects */
        hard_reset();
        ok_a = 0;
        for (i = 0; i < 8; i = i + 1) begin
            do_hat_op(`OP_HALLOC, 32'h0, 16'd16, 4'h1, 16'h0, 1'b0); A[i] = op_res;
        end
        for (i = 0; i < 8; i = i + 1) begin
            do_hat_op(`OP_HFREE, A[i], 16'd0, 4'h0, 16'h0, 1'b0);
            if (op_ok && !op_err) ok_a = ok_a + 1;
        end
        check_assert("EXP_E6_8_CONSECUTIVE_LEGAL_FREES", (ok_a == 8));

        check_assert("GLOBAL_ZERO_XZ_ZERO_TIMEOUT", (xz_cnt == 0 && timeout_cnt == 0));
        $display("P2_SUMMARY,cfg=%0s,pass=%0d,fail=%0d,xz=%0d,timeout=%0d", cfg_name, pass_cnt, fail_cnt, xz_cnt, timeout_cnt);
        $finish;
    end
endmodule
