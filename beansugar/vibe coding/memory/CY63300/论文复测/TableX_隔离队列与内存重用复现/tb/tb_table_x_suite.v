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

    initial begin
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_table_x_suite);
        end

        $display("CSV_HEADER,seq,exp,op,addr,hat_slot,q_count,q_head,q_tail,q_raw_0_7,obj_state,obj_gen,obj_magic,pool_bitmap,valid,error,err_code,cycles");

        /* =========================================================================
         * EXP 1 + EXP 2: Alloc 10 objects A0..A9, then Free A0..A7 (fill Q=8)
         * ========================================================================= */
        $display("=== EXP1_EXP2: Alloc A0..A9, then sequential Free A0..A7 ===");
        hard_reset();
        for (i = 0; i < 10; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
            A[i] = res;
            log_op("EXP1_ALLOC10", "HALLOC", res, ok, err, ec, lat);
        end
        check_assert("E1_alloc10_all_unique_valid",
            (A[0] == 32'h20000000 && A[9] == 32'h20000900 && dut.memory_pool_bitmap == 32'h000003FF));

        for (i = 0; i < 8; i = i + 1) begin
            do_op(`OP_HFREE, A[i], 16'd0, 4'h0, lat, ok, err, ec, res);
            log_op("EXP2_FREE_A0_A7", "HFREE", A[i], ok, err, ec, lat);
        end
        check_assert("E2_qcount_reaches_8", (dut.quarantine_count == 4'd8));
        check_assert("E2_bitmap_keeps_quarantined_bits_set", (dut.memory_pool_bitmap == 32'h000003FF));

        /* =========================================================================
         * EXP 3: Queue NOT full (Free A0..A2, q_count=3) -> attempt HALLOC
         * Positive control: new alloc must NOT reuse A0/A1/A2; must get fresh block
         * ========================================================================= */
        $display("=== EXP3: Non-full quarantine (q_count=3) -> HALLOC must NOT reuse A0..A2 ===");
        hard_reset();
        for (i = 0; i < 5; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
            A[i] = res;
            log_op("EXP3_SETUP", "HALLOC", res, ok, err, ec, lat);
        end
        for (i = 0; i < 3; i = i + 1) begin
            do_op(`OP_HFREE, A[i], 16'd0, 4'h0, lat, ok, err, ec, res);
            log_op("EXP3_FREE3", "HFREE", A[i], ok, err, ec, lat);
        end
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h2, lat, ok, err, ec, res);
        reuse_addr = res;
        log_op("EXP3_REALLOC", "HALLOC", res, ok, err, ec, lat);
        reused_in_q = (reuse_addr == A[0] || reuse_addr == A[1] || reuse_addr == A[2]) ? 1 : 0;
        $display("  EXP3_INFO: q_count_after=%0d alloc_addr=0x%08x reused_quarantined=%0d",
                 dut.quarantine_count, reuse_addr, reused_in_q);
        check_assert("E3_no_premature_reuse_when_not_full", (ok == 1'b1 && reused_in_q == 0));
        check_assert("E3_qcount_remains_3_after_alloc", (dut.quarantine_count == 4'd3));

        /* =========================================================================
         * EXP 4 + EXP 5: Fresh reset -> Alloc A0..A9 -> Free A0..A7 (full=8)
         * -> Free A8 (FIFO evicts A0) -> Realloc & Generation Check
         * ========================================================================= */
        $display("=== EXP4_EXP5: Fill Q=8 (A0..A7), Free A8 (evict A0), then Reuse & Gen Check ===");
        hard_reset();
        for (i = 0; i < 10; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
            A[i] = res;
            log_op("EXP4_SETUP", "HALLOC", res, ok, err, ec, lat);
        end
        slot_tmp = find_hat_slot(A[0]);
        gen_before = dut.ptr_alloc_count[slot_tmp];

        for (i = 0; i < 8; i = i + 1) begin
            do_op(`OP_HFREE, A[i], 16'd0, 4'h0, lat, ok, err, ec, res);
            log_op("EXP4_FILL8", "HFREE", A[i], ok, err, ec, lat);
        end
        /* 9th free: A8 should evict A0 from FIFO head, leaving A1..A8 in queue (len=8) */
        do_op(`OP_HFREE, A[8], 16'd0, 4'h0, lat, ok, err, ec, res);
        log_op("EXP4_EVICT_A8", "HFREE", A[8], ok, err, ec, lat);

        $display("  EXP4_INFO: q_count=%0d q_head=%0d q_tail=%0d head_addr=0x%08x A0_state=%0d A0_bitmap_bit=%b",
                 dut.quarantine_count, dut.quarantine_head, dut.quarantine_tail,
                 dut.quarantine_queue[dut.quarantine_head],
                 dut.hat_table[0][9:8], dut.memory_pool_bitmap[0]);
        check_assert("E4_qcount_stays_8_after_A8", (dut.quarantine_count == 4'd8));
        check_assert("E4_head_now_A1_after_A8_evicts_A0", (dut.quarantine_queue[dut.quarantine_head] == A[1]));
        check_assert("E4_A0_evicted_from_quarantine_state", (dut.hat_table[0][9:8] != `MEM_QUARANTINE));
        check_assert("E4_A1_to_A8_remain_quarantined_bitmap", ((dut.memory_pool_bitmap & 32'h000001FE) == 32'h000001FE));

        /* EXP 5: Now allocate -> first reusable block should be A0 (0x20000000, lowest free bitmap bit) */
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h3, lat, ok, err, ec, res);
        first_reuse_addr = res;
        log_op("EXP5_REUSE", "HALLOC", res, ok, err, ec, lat);
        slot_tmp = find_hat_slot(first_reuse_addr);
        gen_after = (slot_tmp >= 0) ? dut.ptr_alloc_count[slot_tmp] : 16'h0;

        $display("  EXP5_INFO: first_reuse_addr=0x%08x (A0=0x%08x) gen_before=%0d gen_after=%0d slot=%0d",
                 first_reuse_addr, A[0], gen_before, gen_after, slot_tmp);
        check_assert("E5_first_reused_is_evicted_A0", (ok == 1'b1 && first_reuse_addr == A[0]));
        check_assert("E5_generation_incremented_on_reuse", (gen_after == gen_before + 16'd1));

        /* Validate newly reused object A0 via OP_VALIDATE_PTR */
        do_op(`OP_VALIDATE_PTR, first_reuse_addr, 16'd0, 4'h0, lat, ok, err, ec, res);
        log_op("EXP5_VAL_NEW", "VALIDATE", first_reuse_addr, ok, err, ec, lat);
        check_assert("E5_new_reused_obj_validates_ok", (ok == 1'b1 && err == 1'b0));

        /* Combinational ptr_query on reused A0: must report ptr_freed_o=0, ptr_gen_o=gen_after */
        @(negedge clk); ptr_query_en_i = 1'b1; ptr_query_addr_i = first_reuse_addr; #2;
        $display("  EXP5_QUERY_A0: ptr_freed_o=%b ptr_gen_o=%0d (old_gen=%0d)", ptr_freed_o, ptr_gen_o, gen_before);
        check_assert("E5_ptr_query_new_not_freed_and_gen_differs_from_old",
                     (ptr_freed_o == 1'b0 && ptr_gen_o == gen_after && ptr_gen_o != gen_before));
        /* Combinational ptr_query on still-quarantined A1: must report ptr_freed_o=1 */
        ptr_query_addr_i = A[1]; #2;
        $display("  EXP5_QUERY_A1: ptr_freed_o=%b ptr_gen_o=%0d", ptr_freed_o, ptr_gen_o);
        check_assert("E5_ptr_query_quarantined_A1_is_freed", (ptr_freed_o == 1'b1));
        ptr_query_en_i = 1'b0;

        /* =========================================================================
         * EXP 6: Independent Object Lifecycle Controls (clean reset per sub-case!)
         * ========================================================================= */
        $display("=== EXP6: Independent Lifecycle Positive & Negative Controls ===");

        /* 6a: Normal alloc + normal free (Positive control) */
        hard_reset();
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
        A[0] = res;
        log_op("EXP6A_NORM", "HALLOC", res, ok, err, ec, lat);
        do_op(`OP_HFREE, A[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        log_op("EXP6A_NORM", "HFREE", A[0], ok, err, ec, lat);
        check_assert("E6a_normal_alloc_and_free_pass", (ok == 1'b1 && err == 1'b0));

        /* 6b: True Double Free (Negative control) */
        hard_reset();
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
        A[0] = res;
        do_op(`OP_HFREE, A[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        do_op(`OP_HFREE, A[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        log_op("EXP6B_DF", "HFREE_DF", A[0], ok, err, ec, lat);
        check_assert("E6b_true_double_free_detected", (ok == 1'b0 && err == 1'b1 && ec == `ERR_DOUBLE_FREE));

        /* 6c: Full eviction -> Realloc A0 -> Legal Free of newly reallocated A0 (Positive control)
         * Also test immediate single-slot scenario (what original RTL hits on 1st free->alloc->free)
         */
        hard_reset();
        for (i = 0; i < 9; i = i + 1) begin
            do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res);
            A[i] = res;
        end
        for (i = 0; i < 9; i = i + 1) begin
            do_op(`OP_HFREE, A[i], 16'd0, 4'h0, lat, ok, err, ec, res);
        end
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h2, lat, ok, err, ec, res);
        reuse_addr = res;
        log_op("EXP6C_REALLOC", "HALLOC", reuse_addr, ok, err, ec, lat);
        do_op(`OP_HFREE, reuse_addr, 16'd0, 4'h0, lat, ok, err, ec, res);
        log_op("EXP6C_REFREE", "HFREE", reuse_addr, ok, err, ec, lat);
        check_assert("E6c_legal_free_after_evict_realloc_no_FP", (ok == 1'b1 && err == 1'b0));

        /* 6c-imm: Immediate 1-alloc -> 1-free -> 1-alloc -> 1-free (reproducing historical bug!) */
        hard_reset();
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res); A[0] = res;
        do_op(`OP_HFREE,  A[0],  16'd0,  4'h0, lat, ok, err, ec, res);
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h2, lat, ok, err, ec, res); reuse_addr = res;
        log_op("EXP6C_IMM_ALLOC", "HALLOC", reuse_addr, ok, err, ec, lat);
        do_op(`OP_HFREE,  reuse_addr, 16'd0, 4'h0, lat, ok, err, ec, res);
        log_op("EXP6C_IMM_FREE", "HFREE", reuse_addr, ok, err, ec, lat);
        check_assert("E6c_imm_alloc_then_legal_free_no_FP", (ok == 1'b1 && err == 1'b0));

        /* 6d: UAF check on quarantined pointer via OP_VALIDATE_PTR (Negative control) */
        hard_reset();
        do_op(`OP_HALLOC, 32'h0, 16'd64, 4'h1, lat, ok, err, ec, res); A[0] = res;
        do_op(`OP_HFREE,  A[0],  16'd0,  4'h0, lat, ok, err, ec, res);
        do_op(`OP_VALIDATE_PTR, A[0], 16'd0, 4'h0, lat, ok, err, ec, res);
        log_op("EXP6D_UAF_VAL", "VALIDATE", A[0], ok, err, ec, lat);
        check_assert("E6d_uaf_validate_detects_quarantined", (ok == 1'b0 && err == 1'b1 && ec == `ERR_USE_AFTER_FREE));

        /* 6e: Stale generation check via OP_VALIDATE_PTR after reuse (Negative control)
         * Note: OP_VALIDATE_PTR takes ONLY addr_i (no caller gen_i port in mcu_memory_security.v!),
         * so it CANNOT reject a stale pointer by addr alone; gen comparison must happen via ptr_gen_o vs caller snapshot!
         */
        $display("  EXP6E_NOTE: mcu_memory_security OP_VALIDATE_PTR has no gen_i input; stale gen detection relies on ptr_gen_o != old_gen_snapshot (and bnbcache.v:340).");

        $display("=== SUITE_SUMMARY: total=%0d pass=%0d fail=%0d ===", total_checks, pass_checks, fail_checks);
        $finish;
    end
endmodule
