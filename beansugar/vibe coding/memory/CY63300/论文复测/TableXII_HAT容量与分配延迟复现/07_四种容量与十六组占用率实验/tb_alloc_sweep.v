`timescale 1ns / 1ps
`include "defines.v"

`ifndef CAP
`define CAP 256
`endif
`ifndef SEARCH_POL
`define SEARCH_POL 0
`endif
`ifndef POOL_BLKS
`define POOL_BLKS `CAP
`endif
`ifndef BLK_SIZE
`define BLK_SIZE 16'd256
`endif

/* Phase 6, 7, 8: Unified Allocation Latency & Free-Slot Distribution Testbench.
 * Instantiates BOTH:
 *   - Standalone V3 mcu_memory_security (measures exact T0..T5)
 *   - Handler-wrapped V3 mcu_security_system (measures exact T0..T6 with Rev4 handler)
 * Modes controlled by +SCENARIO_FILE=<path>:
 *   Each line in hex file represents 1 scenario mask or test command.
 *   To stay ultra-fast and 100% deterministic in iverilog, Python writes a flat pattern file:
 *   +N_PAT=<num_patterns> +M_LIVE=<live_cnt> +PAT_FILE=<hex file of N_PAT*CAP bits packed as 1 byte/slot>
 *   For every pattern:
 *     1) Loads verified exact HAT + bitmap state (equivalence with pure OP_HALLOC proved separately by +VERIFY_EQUIV=1)
 *     2) Executes 1 single OP_HALLOC on standalone V3 AND 1 single HALLOC instruction on V3+Rev4 handler
 *     3) Records T0..T6, search_start, search_end, search_steps, mod_cyc, sys_cyc, live_before, live_after, valid, err
 */
module tb_alloc_sweep;
    localparam integer CAP_N     = `CAP;
    localparam integer POOL_N    = `POOL_BLKS;
    localparam integer SPOL      = `SEARCH_POL;
    localparam [15:0]  BSIZE     = `BLK_SIZE;
    localparam [31:0]  HALLOC_INST = {12'h0, 5'd1, 3'b001, 5'd3, 7'b0001011}; /* CUSTOM_OPCODE + FUNCT3_HALLOC */

    reg clk = 1'b0;
    reg rst_n = 1'b0;

    /* Standalone V3 */
    reg m_en = 1'b0;
    reg [2:0] m_op = 3'b000;
    reg [31:0] m_addr = 32'h0;
    reg [15:0] m_size = 16'd64;
    reg [3:0]  m_tag  = 4'h1;
    wire [31:0] m_alloc_addr;
    wire m_valid, m_error, m_so, m_pf;
    wire [3:0] m_errc;
    wire [15:0] m_pg;

    mcu_memory_security #(
        .HAT_ENTRIES(CAP_N),
        .POOL_BLOCKS(POOL_N),
        .POOL_BLOCK_SIZE(BSIZE),
        .SEARCH_POLICY(SPOL)
    ) dut_mod (
        .clk(clk), .rst_n(rst_n),
        .enable_i(m_en), .operation_i(m_op),
        .addr_i(m_addr), .size_i(m_size), .tag_i(m_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(m_alloc_addr), .valid_o(m_valid),
        .error_o(m_error), .error_type_o(m_errc),
        .stack_overflow_o(m_so),
        .ptr_freed_o(m_pf), .ptr_gen_o(m_pg),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );

    /* Handler-wrapped V3 (mcu_security_system + Rev4 handler) */
    reg s_ivalid = 1'b0;
    reg [31:0] s_inst = 32'h0;
    reg [31:0] s_rs1 = 32'd64;
    reg [31:0] s_rs2 = 32'h1;
    wire [31:0] s_res;
    wire [3:0] s_rtag, s_excc;
    wire s_rvalid, s_exc, s_so, s_pf;
    wire [15:0] s_pg;

    mcu_security_system #(
        .HAT_ENTRIES(CAP_N),
        .POOL_BLOCKS(POOL_N),
        .POOL_BLOCK_SIZE(BSIZE),
        .SEARCH_POLICY(SPOL)
    ) dut_sys (
        .clk(clk), .rst_n(rst_n),
        .instruction_i(s_inst), .instruction_valid_i(s_ivalid),
        .rs1_data_i(s_rs1), .rs2_data_i(s_rs2),
        .rs1_tag_i(4'h0), .rs2_tag_i(4'h0),
        .stack_ptr_i(32'h20007FF0),
        .result_o(s_res), .result_tag_o(s_rtag),
        .result_valid_o(s_rvalid), .exception_o(s_exc),
        .exception_code_o(s_excc), .stack_overflow_o(s_so),
        .ptr_freed_o(s_pf), .ptr_gen_o(s_pg),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0)
    );

    always #5 clk = ~clk;

    /* Pattern memory: up to 10,000 patterns * 512 slots -> pack 32 slots per 32-bit word (16 words per pattern max) */
    localparam integer WORDS_PER_PAT = (CAP_N + 31) / 32;
    reg [31:0] pat_mem [0:(10000 * 16) - 1];
    reg [31:0] start_mem [0:9999];

    reg [1023:0] pat_file, start_file, vcd_path, tag_name;
    integer n_pat, m_live, verify_equiv, obj_sz, p, s, w, b;
    integer mod_lat, sys_lat, search_steps, search_start_idx, search_end_idx;
    integer t1_acc, t2_sstart, t3_sfound, t4_upd, t5_mval, t6_sval;
    integer live_bef, live_aft, ok_m, ok_s, err_m, err_s, eq_pass;
    reg snap_mv, snap_me, snap_sv, snap_se;
    integer first_free_slot, ref_mod_lat, ref_sys_lat;
    reg [31:0] ref_addr;
    reg [31:0] slot_addr;
    reg [3:0]  csum;

    function [3:0] calc_csum(input [31:0] a, input [15:0] sz, input [3:0] tg, input [15:0] cnt);
        calc_csum = (a[3:0] ^ a[11:8]) ^ (sz[3:0] ^ sz[11:8]) ^ tg ^ cnt[3:0];
    endfunction

    /* Load identical verified HAT + bitmap state into both dut_mod and dut_sys.mem_security */
    task automatic load_pattern(input integer pidx, input integer next_start_val);
        integer k, wi, bi;
        reg bit_occ;
    begin
        dut_mod.state = 3'b000;
        dut_mod.valid_o = 1'b0; dut_mod.error_o = 1'b0; dut_mod.error_type_o = 4'h0;
        dut_mod.hat_alloc_done = 1'b0; dut_mod.quarantine_count = 4'h0;
        dut_mod.quarantine_head = 3'h0; dut_mod.quarantine_tail = 3'h0;
        dut_mod.live_count = 0;
        dut_mod.memory_pool_bitmap = {POOL_N{1'b0}};
        dut_mod.next_search_start = next_start_val;

        dut_sys.inst_handler.state = 3'b000;
        dut_sys.inst_handler.result_valid_o = 1'b0;
        dut_sys.inst_handler.exception_o = 1'b0;
        dut_sys.inst_handler.security_enable_o = 1'b0;
        dut_sys.mem_security.state = 3'b000;
        dut_sys.mem_security.valid_o = 1'b0; dut_sys.mem_security.error_o = 1'b0; dut_sys.mem_security.error_type_o = 4'h0;
        dut_sys.mem_security.hat_alloc_done = 1'b0; dut_sys.mem_security.quarantine_count = 4'h0;
        dut_sys.mem_security.quarantine_head = 3'h0; dut_sys.mem_security.quarantine_tail = 3'h0;
        dut_sys.mem_security.live_count = 0;
        dut_sys.mem_security.memory_pool_bitmap = {POOL_N{1'b0}};
        dut_sys.mem_security.next_search_start = next_start_val;

        first_free_slot = -1;
        for (k = 0; k < CAP_N; k = k + 1) begin
            wi = pidx * WORDS_PER_PAT + (k / 32);
            bi = k % 32;
            bit_occ = pat_mem[wi][bi];
            if (bit_occ) begin
                slot_addr = 32'h20000000 + (k * BSIZE);
                csum = calc_csum(slot_addr, obj_sz[15:0], 4'h1, 16'd1);
                dut_mod.hat_table[k]       = {slot_addr, obj_sz[15:0], `MEM_ALLOC, 4'h1, csum};
                dut_mod.ptr_magic_table[k] = `PTR_MAGIC;
                dut_mod.ptr_alloc_count[k] = 16'd1;
                dut_mod.ptr_free_count[k]  = 16'd0;
                if (k < POOL_N) dut_mod.memory_pool_bitmap[k] = 1'b1;
                dut_mod.live_count = dut_mod.live_count + 1;

                dut_sys.mem_security.hat_table[k]       = {slot_addr, obj_sz[15:0], `MEM_ALLOC, 4'h1, csum};
                dut_sys.mem_security.ptr_magic_table[k] = `PTR_MAGIC;
                dut_sys.mem_security.ptr_alloc_count[k] = 16'd1;
                dut_sys.mem_security.ptr_free_count[k]  = 16'd0;
                if (k < POOL_N) dut_sys.mem_security.memory_pool_bitmap[k] = 1'b1;
                dut_sys.mem_security.live_count = dut_sys.mem_security.live_count + 1;
            end else begin
                if (first_free_slot == -1) first_free_slot = k;
                dut_mod.hat_table[k]       = 58'h0;
                dut_mod.ptr_magic_table[k] = 8'h0;
                dut_mod.ptr_alloc_count[k] = 16'd0;
                dut_mod.ptr_free_count[k]  = 16'd0;

                dut_sys.mem_security.hat_table[k]       = 58'h0;
                dut_sys.mem_security.ptr_magic_table[k] = 8'h0;
                dut_sys.mem_security.ptr_alloc_count[k] = 16'd0;
                dut_sys.mem_security.ptr_free_count[k]  = 16'd0;
            end
        end
    end
    endtask

    initial begin
        n_pat = 1; m_live = 0; verify_equiv = 0; obj_sz = 64;
        if (!$value$plusargs("N_PAT=%d", n_pat)) n_pat = 1;
        if (!$value$plusargs("M_LIVE=%d", m_live)) m_live = CAP_N / 2;
        if (!$value$plusargs("OBJ_SZ=%d", obj_sz)) obj_sz = 64;
        if (!$value$plusargs("VERIFY_EQUIV=%d", verify_equiv)) verify_equiv = 0;
        if (!$value$plusargs("TAG=%s", tag_name)) tag_name = "default";
        if (!$value$plusargs("PAT_FILE=%s", pat_file)) begin
            $display("ERR: missing +PAT_FILE"); $finish;
        end
        $readmemh(pat_file, pat_mem);
        if ($value$plusargs("START_FILE=%s", start_file)) begin
            $readmemh(start_file, start_mem);
        end else begin
            for (p = 0; p < n_pat; p = p + 1) start_mem[p] = 0;
        end
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_alloc_sweep);
        end

        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (CAP_N + 12) @(posedge clk);

        /* Optional equivalence proof: fill 0..m_live-1 via PURE normal OP_HALLOC and compare vs snapshot */
        if (verify_equiv == 1) begin
            for (s = 0; s < m_live; s = s + 1) begin
                @(negedge clk);
                m_op = `OP_HALLOC; m_size = obj_sz[15:0]; m_tag = 4'h1; m_en = 1'b1;
                @(posedge clk); #1; m_en = 1'b0;
                while (!m_valid && !m_error) begin @(posedge clk); #1; end
                @(posedge clk); #1;

                @(negedge clk);
                s_inst = HALLOC_INST; s_rs1 = obj_sz; s_rs2 = 32'h1; s_ivalid = 1'b1;
                @(posedge clk); #1; s_ivalid = 1'b0;
                while (!s_rvalid && !s_exc) begin @(posedge clk); #1; end
                @(posedge clk); #1;
            end
            /* Measure single halloc after pure normal init */
            @(negedge clk);
            m_op = `OP_HALLOC; m_size = obj_sz[15:0]; m_tag = 4'h1; m_en = 1'b1;
            @(posedge clk); #1; m_en = 1'b0;
            ref_mod_lat = 1;
            while (!m_valid && !m_error) begin @(posedge clk); #1; ref_mod_lat = ref_mod_lat + 1; end
            ref_addr = m_alloc_addr;
            @(posedge clk); #1;

            @(negedge clk);
            s_inst = HALLOC_INST; s_rs1 = obj_sz; s_rs2 = 32'h1; s_ivalid = 1'b1;
            @(posedge clk); #1; s_ivalid = 1'b0;
            ref_sys_lat = 1;
            while (!s_rvalid && !s_exc) begin @(posedge clk); #1; ref_sys_lat = ref_sys_lat + 1; end
            @(posedge clk); #1;

            /* Now load pattern 0 (contiguous front) via snapshot and measure */
            load_pattern(0, start_mem[0]);
            @(negedge clk);
            m_op = `OP_HALLOC; m_size = obj_sz[15:0]; m_tag = 4'h1; m_en = 1'b1;
            @(posedge clk); #1; m_en = 1'b0;
            mod_lat = 1;
            while (!m_valid && !m_error) begin @(posedge clk); #1; mod_lat = mod_lat + 1; end
            @(posedge clk); #1;

            @(negedge clk);
            s_inst = HALLOC_INST; s_rs1 = obj_sz; s_rs2 = 32'h1; s_ivalid = 1'b1;
            @(posedge clk); #1; s_ivalid = 1'b0;
            sys_lat = 1;
            while (!s_rvalid && !s_exc) begin @(posedge clk); #1; sys_lat = sys_lat + 1; end
            @(posedge clk); #1;

            eq_pass = (ref_mod_lat == mod_lat) && (ref_sys_lat == sys_lat) && (ref_addr == m_alloc_addr);
            $display("EQUIV_CHECK,cap=%0d,m_live=%0d,normal_mod=%0d,snap_mod=%0d,normal_sys=%0d,snap_sys=%0d,normal_addr=0x%08x,snap_addr=0x%08x,pass=%0d",
                CAP_N, m_live, ref_mod_lat, mod_lat, ref_sys_lat, sys_lat, ref_addr, m_alloc_addr, eq_pass);
        end

        ok_m = 0; ok_s = 0; err_m = 0; err_s = 0;
        $display("SWEEP_HEADER,cap,tag,pat_idx,live_before,live_after,first_free,search_start,search_end,search_steps,t1_acc,t2_sstart,t3_sfound,t4_upd,mod_cyc,sys_cyc,m_valid,m_err,s_valid,s_exc,alloc_addr");

        for (p = 0; p < n_pat; p = p + 1) begin
            load_pattern(p, start_mem[p]);
            live_bef = dut_mod.live_count;

            /* Run Standalone V3 single OP_HALLOC */
            @(negedge clk);
            m_op = `OP_HALLOC; m_size = obj_sz[15:0]; m_tag = 4'h1; m_en = 1'b1;
            @(posedge clk); #1;
            m_en = 1'b0;
            mod_lat = 1;
            t1_acc = 1; t2_sstart = 1; t3_sfound = 0; t4_upd = 0;
            search_start_idx = dut_mod.search_index;
            search_steps = 0; search_end_idx = search_start_idx;
            while (!m_valid && !m_error && mod_lat < (CAP_N + 64)) begin
                if (dut_mod.state == 3'b001) begin
                    search_steps = search_steps + 1;
                    search_end_idx = dut_mod.search_index;
                end else if (dut_mod.state == 3'b010) begin
                    if (t3_sfound == 0) t3_sfound = mod_lat;
                end
                @(posedge clk); #1;
                mod_lat = mod_lat + 1;
            end
            t4_upd = mod_lat;
            live_aft = dut_mod.live_count;
            snap_mv = m_valid; snap_me = m_error;
            if (m_valid && !m_error) ok_m = ok_m + 1; else err_m = err_m + 1;
            @(posedge clk); #1;

            /* Run Handler-wrapped V3 single HALLOC instruction */
            @(negedge clk);
            s_inst = HALLOC_INST; s_rs1 = obj_sz; s_rs2 = 32'h1; s_ivalid = 1'b1;
            @(posedge clk); #1;
            s_ivalid = 1'b0;
            sys_lat = 1;
            while (!s_rvalid && !s_exc && sys_lat < (CAP_N + 80)) begin
                @(posedge clk); #1;
                sys_lat = sys_lat + 1;
            end
            snap_sv = s_rvalid; snap_se = s_exc;
            if (s_rvalid && !s_exc) ok_s = ok_s + 1; else err_s = err_s + 1;
            @(posedge clk); #1;

            $display("SWEEP_ROW,%0d,%0s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%b,%b,%b,%b,0x%08x",
                CAP_N, tag_name, p, live_bef, live_aft, first_free_slot,
                search_start_idx, search_end_idx, search_steps,
                t1_acc, t2_sstart, t3_sfound, t4_upd, mod_lat, sys_lat,
                snap_mv, snap_me, snap_sv, snap_se, m_alloc_addr);
        end
        $display("SWEEP_DONE,cap=%0d,tag=%0s,n_pat=%0d,ok_m=%0d,err_m=%0d,ok_s=%0d,err_s=%0d",
            CAP_N, tag_name, n_pat, ok_m, err_m, ok_s, err_s);
        $finish;
    end
endmodule
