`timescale 1ns / 1ps
`include "defines.v"

`ifndef CAP
`define CAP 256
`endif
`ifndef SCATTER
`define SCATTER 0
`endif

/* Phase 5: Unified 64-object Lookup Testbench across CAP in {64, 128, 256, 512}.
 * Instantiates simultaneously:
 *   1) V3 mcu_memory_security (original serial OP_VALIDATE_PTR + 0-cycle ptr_query_en_i)
 *   2) V4 mcu_memory_security_v4 (Paper Eq. 4 direct-indexed OP_LOOKUP_ID)
 *   3) Untouched Repo_Fanglongrui bnbcache.v (8-entry MetaCache) coupled with V4 direct HAT
 * Reads identical trace from +TRACE=<hex_file> (1024 object IDs in 0..63).
 */
module tb_lookup_all;
    localparam integer CAP_N = `CAP;
    localparam integer SCATTER_MODE = `SCATTER;
    localparam integer N_QUERIES = 1024;
    localparam [2:0] OP_LOOKUP_ID = 3'b110;

    reg clk = 1'b0;
    reg rst_n = 1'b0;
    wire rst_hi = ~rst_n;

    /* V3 signals */
    reg v3_en = 1'b0;
    reg [2:0] v3_op = 3'b000;
    reg [31:0] v3_addr = 32'h0;
    reg [15:0] v3_size = 16'h0;
    reg [3:0]  v3_tag  = 4'h0;
    reg [31:0] v3_qaddr = 32'h0;
    reg v3_qen = 1'b0;
    wire [31:0] v3_alloc_addr;
    wire v3_valid, v3_error, v3_so, v3_pfreed;
    wire [3:0] v3_err_type;
    wire [15:0] v3_pgen;

    mcu_memory_security #(.HAT_ENTRIES(CAP_N), .POOL_BLOCKS(CAP_N)) dut_v3 (
        .clk(clk), .rst_n(rst_n),
        .enable_i(v3_en), .operation_i(v3_op),
        .addr_i(v3_addr), .size_i(v3_size), .tag_i(v3_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(v3_alloc_addr), .valid_o(v3_valid),
        .error_o(v3_error), .error_type_o(v3_err_type),
        .stack_overflow_o(v3_so),
        .ptr_freed_o(v3_pfreed), .ptr_gen_o(v3_pgen),
        .ptr_query_addr_i(v3_qaddr), .ptr_query_en_i(v3_qen)
    );

    /* V4 signals */
    reg v4_en = 1'b0;
    reg [2:0] v4_op = 3'b000;
    reg [31:0] v4_addr = 32'h0;
    reg [15:0] v4_size = 16'h0;
    reg [3:0]  v4_tag  = 4'h0;
    wire [31:0] v4_alloc_addr, v4_lbase;
    wire [15:0] v4_lsize, v4_lgen, v4_pgen;
    wire v4_valid, v4_error, v4_so, v4_pfreed;
    wire [3:0] v4_err_type;

    mcu_memory_security_v4 #(.HAT_ENTRIES(CAP_N), .POOL_BLOCKS(CAP_N)) dut_v4 (
        .clk(clk), .rst_n(rst_n),
        .enable_i(v4_en), .operation_i(v4_op),
        .addr_i(v4_addr), .size_i(v4_size), .tag_i(v4_tag),
        .stack_ptr_i(32'h20007FF0),
        .alloc_addr_o(v4_alloc_addr), .valid_o(v4_valid),
        .error_o(v4_error), .error_type_o(v4_err_type),
        .stack_overflow_o(v4_so),
        .ptr_freed_o(v4_pfreed), .ptr_gen_o(v4_pgen),
        .ptr_query_addr_i(32'h0), .ptr_query_en_i(1'b0),
        .lookup_base_o(v4_lbase), .lookup_size_o(v4_lsize), .lookup_gen_o(v4_lgen)
    );

    /* Real untouched bnbcache.v (8-entry MetaCache) */
    reg [2:0]  mc_laddr = 3'h0;
    wire [31:0] mc_lbase, mc_lbound, mc_lpid;
    wire mc_lvalid;
    reg mc_lwe = 1'b0;
    reg [2:0] mc_laddr_we = 3'h0;
    reg [31:0] mc_lbase_i = 32'h0, mc_lbound_i = 32'h0, mc_lpid_i = 32'h0;
    reg mc_lwt = 1'b0;
    reg mc_alloc_req = 1'b0;
    reg [31:0] mc_alloc_pid = 32'h0;
    wire [2:0] mc_alloc_addr;
    wire mc_alloc_valid;
    wire [2:0] mc_ival, mc_eival;
    wire mc_iv, mc_eiv, mc_chk_v, mc_pv, mc_pf;
    wire [31:0] mc_spid;
    wire [15:0] mc_pg;
    wire [7:0] mc_lfreed;

    bnbcache dut_mc (
        .clk(clk), .rst(rst_n),
        .index_addr_i(5'h0), .index_value_o(mc_ival), .index_valid_o(mc_iv),
        .index_we_i(1'b0), .index_value_i(3'h0), .index_addr_we_i(5'h0),
        .lookup_addr_i(mc_laddr), .lookup_base_o(mc_lbase), .lookup_bound_o(mc_lbound),
        .lookup_ptr_id_o(mc_lpid), .lookup_valid_o(mc_lvalid),
        .lookup_we_i(mc_lwe), .lookup_addr_we_i(mc_laddr_we),
        .lookup_base_i(mc_lbase_i), .lookup_bound_i(mc_lbound_i),
        .lookup_ptr_id_i(mc_lpid_i), .bnb_lookup_wt(mc_lwt),
        .stack_push_i(1'b0), .stack_pop_i(1'b0), .stack_ptr_id_i(32'h0), .stack_ptr_id_o(mc_spid),
        .check_addr_i(32'h0), .check_en_i(1'b0), .check_valid_o(mc_chk_v),
        .exec_index_addr_i(5'h0), .exec_index_value_o(mc_eival), .exec_index_valid_o(mc_eiv),
        .alloc_req_i(mc_alloc_req), .alloc_ptr_id_i(mc_alloc_pid),
        .alloc_addr_o(mc_alloc_addr), .alloc_valid_o(mc_alloc_valid),
        .ptr_freed_i(1'b0), .ptr_gen_i(16'h0), .ptr_query_en_i(1'b0),
        .ptr_valid_o(mc_pv), .ptr_freed_o(mc_pf), .ptr_gen_o(mc_pg),
        .lookup_freed_o(mc_lfreed)
    );

    always #5 clk = ~clk;

    reg [31:0] trace_ids [0:N_QUERIES-1];
    reg [31:0] obj_addrs [0:63];
    integer    obj_slots [0:63];
    reg [1023:0] trace_path, vcd_path, mode_name;

    integer i, k, s, stride, qid, slot_id;
    integer ticks=0; always @(posedge clk) ticks<=ticks+1;
    integer pre,ss3,ss4,ssq;
    integer lat_v3, lat_v4, lat_mc;
    integer mc_hit, mc_hit_cnt, mc_miss_cnt;
    integer ok_v3, ok_v4, ok_qcomb, ok_mc;
    integer sum_v3, sum_v4, sum_mc, min_v3, max_v3, min_mc, max_mc;
    reg [2:0] fill_slot;
    reg [31:0] qaddr;

    task automatic v3_halloc(output [31:0] out_a);
        integer c;
    begin
        @(negedge clk);
        v3_op = `OP_HALLOC; v3_size = 16'd64; v3_tag = 4'h1; v3_en = 1'b1;
        @(posedge clk); #1; v3_en = 1'b0;
        c = 1;
        while (!v3_valid && !v3_error && c < (CAP_N + 32)) begin @(posedge clk); #1; c = c + 1; end
        out_a = v3_alloc_addr;
        @(posedge clk); #1;
    end
    endtask

    task automatic v4_halloc(output [31:0] out_a);
        integer c;
    begin
        @(negedge clk);
        v4_op = `OP_HALLOC; v4_size = 16'd64; v4_tag = 4'h1; v4_en = 1'b1;
        @(posedge clk); #1; v4_en = 1'b0;
        c = 1;
        while (!v4_valid && !v4_error && c < (CAP_N + 32)) begin @(posedge clk); #1; c = c + 1; end
        out_a = v4_alloc_addr;
        @(posedge clk); #1;
    end
    endtask

    initial begin
        if (!$value$plusargs("TRACE=%s", trace_path)) begin
            $display("ERR: missing +TRACE"); $finish;
        end
        if (!$value$plusargs("MODE=%s", mode_name)) mode_name = "unnamed";
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(0, tb_lookup_all);
        end
        $readmemh(trace_path, trace_ids);

        rst_n = 1'b0; repeat (4) @(posedge clk); rst_n = 1'b1;
        repeat (CAP_N + 12) @(posedge clk);

        /* Allocate working set of 64 live objects */
        stride = (SCATTER_MODE == 1) ? (CAP_N / 64) : 1;
        if (SCATTER_MODE == 0) begin
            for (i = 0; i < 64; i = i + 1) begin
                v3_halloc(obj_addrs[i]);
                v4_halloc(qaddr);
                obj_slots[i] = i;
            end
        end else begin
            /* Allocate CAP_N objects so slots k*stride hold the 64 target objects */
            for (i = 0; i < CAP_N; i = i + 1) begin
                v3_halloc(qaddr);
                v4_halloc(qaddr);
                if ((i % stride) == 0 && (i / stride) < 64) begin
                    obj_addrs[i / stride] = qaddr;
                    obj_slots[i / stride] = i;
                end
            end
        end

        ok_v3 = 0; ok_v4 = 0; ok_qcomb = 0; ok_mc = 0;
        mc_hit_cnt = 0; mc_miss_cnt = 0;
        sum_v3 = 0; sum_v4 = 0; sum_mc = 0;
        min_v3 = 999999; max_v3 = 0; min_mc = 999999; max_mc = 0;

        $display("LOOKUP_HEADER,cap,mode,q_idx,obj_id,hat_slot,addr,v3_serial_cyc,v3_ok,v3_qcomb_ok,v4_direct_cyc,v4_ok,mc_hit,mc_cyc,mc_ok");

        for (i = 0; i < N_QUERIES; i = i + 1) begin
            qid     = trace_ids[i];
            qaddr   = obj_addrs[qid];
            slot_id = obj_slots[qid];

            /* Path L2: V3 combinational ptr_query_en_i (0-cycle combinational check) */
            v3_qaddr = qaddr; v3_qen = 1'b1; #1;
            ssq = (!v3_pfreed && v3_pgen == 1); if (!v3_pfreed && v3_pgen == 16'd1) ok_qcomb = ok_qcomb + 1;
            v3_qen = 1'b0;

            /* Path L1: V3 OP_VALIDATE_PTR serial scan */
            @(negedge clk);
            v3_op = `OP_VALIDATE_PTR; v3_addr = qaddr; v3_en = 1'b1;
            @(posedge clk); #1; v3_en = 1'b0;
            lat_v3 = 1;
            while (!v3_valid && !v3_error && lat_v3 < (CAP_N + 32)) begin
                @(posedge clk); #1; lat_v3 = lat_v3 + 1;
            end
            ss3 = v3_valid && !v3_error; if (v3_valid && !v3_error) ok_v3 = ok_v3 + 1;
            sum_v3 = sum_v3 + lat_v3;
            if (lat_v3 < min_v3) min_v3 = lat_v3;
            if (lat_v3 > max_v3) max_v3 = lat_v3;
            @(posedge clk); #1;

            /* Path L3: V4 OP_LOOKUP_ID direct-indexed lookup */
            @(negedge clk);
            v4_op = OP_LOOKUP_ID; v4_addr = slot_id; v4_en = 1'b1;
            @(posedge clk); #1; v4_en = 1'b0;
            lat_v4 = 1;
            while (!v4_valid && !v4_error && lat_v4 < 32) begin
                @(posedge clk); #1; lat_v4 = lat_v4 + 1;
            end
            ss4 = v4_valid && !v4_error && v4_lbase==qaddr && v4_lgen==1; if (v4_valid && !v4_error && v4_lbase == qaddr && v4_lgen == 16'd1) ok_v4 = ok_v4 + 1;
            sum_v4 = sum_v4 + lat_v4;
            @(posedge clk); #1;

            /* Path L4: Real 8-entry bnbcache.v + V4 direct HAT refill */
            pre = ticks; mc_hit = 0;
            for (s = 0; s < 8; s = s + 1) begin
                if (dut_mc.bnb_lookup_valid[s] && dut_mc.bnb_lookup_ptr_id[s] == (slot_id + 1) && dut_mc.entry_state[s] == 2'b11) begin
                    mc_hit = 1;
                    mc_laddr = s[2:0];
                end
            end
            if (mc_hit) begin
                /* MetaCache hit: 1 cycle tag match + 1 cycle bounds check = 2 cycles */
                @(posedge clk); #1;
                @(posedge clk); #1;
                lat_mc = 2;
                mc_hit_cnt = mc_hit_cnt + 1;
                if (mc_lvalid && mc_lbase == qaddr) ok_mc = ok_mc + 1;
            end else begin
                /* MetaCache miss: 1 cycle tag miss + 2 cycle V4 direct HAT + 2 cycle bnbcache base/bound fill = 5 cycles */
                mc_miss_cnt = mc_miss_cnt + 1;
                @(posedge clk); #1; /* cycle 1: miss detect */
                /* cycles 2-3: V4 direct HAT lookup */
                @(negedge clk);
                v4_op = OP_LOOKUP_ID; v4_addr = slot_id; v4_en = 1'b1;
                @(posedge clk); #1; v4_en = 1'b0;
                while (!v4_valid && !v4_error) begin @(posedge clk); #1; end
                /* allocate slot in real bnbcache & write base (cycle 4) + bound (cycle 5) */
                mc_alloc_req = 1'b1; mc_alloc_pid = (slot_id + 1); #1;
                fill_slot = mc_alloc_addr;
                mc_alloc_req = 1'b0;
                @(negedge clk);
                mc_lwe = 1'b1; mc_lwt = 1'b0; mc_laddr_we = fill_slot;
                mc_lbase_i = v4_lbase; mc_lpid_i = (slot_id + 1);
                @(posedge clk); #1; /* cycle 4: base written */
                @(negedge clk);
                mc_lwe = 1'b1; mc_lwt = 1'b1; mc_laddr_we = fill_slot;
                mc_lbound_i = v4_lbase + {16'h0, v4_lsize} - 32'h1; mc_lpid_i = (slot_id + 1);
                @(posedge clk); #1; /* cycle 5: bound written -> state=2'b11 */
                mc_lwe = 1'b0;
                mc_laddr = fill_slot; #1;
                lat_mc = 5;
                if (mc_lvalid && mc_lbase == qaddr) ok_mc = ok_mc + 1;
            end
            sum_mc = sum_mc + lat_mc;
            if (lat_mc < min_mc) min_mc = lat_mc;
            if (lat_mc > max_mc) max_mc = lat_mc;

            $display("CHECK,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",i,qid,ss3,ss4,ssq,mc_lvalid && mc_lbase==qaddr,ticks-pre,lat_mc,lat_v3,lat_v4,mc_hit);
            if (i < 64 || (i % 16) == 0) begin
                $display("LOOKUP_ROW,%0d,%0s,%0d,%0d,%0d,0x%08x,%0d,%b,%b,%0d,%b,%0d,%0d,%b",
                    CAP_N, mode_name, i, qid, slot_id, qaddr,
                    lat_v3, v3_valid, (!v3_pfreed && v3_pgen == 16'd1),
                    lat_v4, (v4_valid && v4_lbase == qaddr),
                    mc_hit, lat_mc, (mc_lvalid && mc_lbase == qaddr));
            end
        end

        $display("LOOKUP_SUMMARY,cap=%0d,mode=%0s,n=%0d,ok_v3=%0d,ok_qcomb=%0d,ok_v4=%0d,ok_mc=%0d,v3_mean=%.4f,v3_min=%0d,v3_max=%0d,v4_mean=%.4f,mc_hits=%0d,mc_misses=%0d,mc_hit_pct=%.2f,mc_mean=%.4f,mc_min=%0d,mc_max=%0d",
            CAP_N, mode_name, N_QUERIES, ok_v3, ok_qcomb, ok_v4, ok_mc,
            (sum_v3 * 1.0) / N_QUERIES, min_v3, max_v3,
            (sum_v4 * 1.0) / N_QUERIES,
            mc_hit_cnt, mc_miss_cnt, (mc_hit_cnt * 100.0) / N_QUERIES,
            (sum_mc * 1.0) / N_QUERIES, min_mc, max_mc);
        $finish;
    end
endmodule
