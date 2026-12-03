`timescale 1ns/1ps
`include "defines.v"

// ============================================================================
// CY63300 SEHTAG Dual-Breakthrough Probe V4 — 3-Mode Reference RTL Testbench
//   - Top 1 (`tb_sehtag_probe_v4`): Full tinyriscv core Modes 1 & 2
//       +mode=1 (zero_read_plm_ldptr_mtvec)
//       +mode=2 (zero_read_plm_ldptr_vec004_tb_model: TB forces csr_mtvec_i=0 -> 0x004)
//   - Top 2 (`tb_sehtag_probe_v4_mode3_hat`): Standalone mcu_security_system.v Mode 3
//       Extracts the exact 3 `0x0B` words from sehtag_probe_v4.hex (compiled from .bin)
//       and reports exact module-level results, latencies, and any RTL handshake gaps.
// ============================================================================

module tb_sehtag_probe_v4;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    reg [31:0] rom  [0:255];
    reg [31:0] sram [0:32767];
    localparam integer MB_BASE  = 15360; // 0x0F000 >> 2
    localparam integer MB_WORDS = 36;
    localparam integer IDX_OBJ0 = 15488; // 0x0F200 >> 2
    localparam integer IDX_PLM0 = 15616; // 0x0F400 >> 2

    wire req;
    wire we;
    wire [31:0] pc;
    wire [31:0] address;
    wire [31:0] data;
    wire [31:0] ra_val;
    wire [3:0]  unused_tag_o;
    wire        unused_tag_we_o;

    integer mode = 1;
    integer park_off = 32'h2FC;
    integer trap_off = 32'h2DC;
    integer i;
    integer cyc = 0;
    integer total_sram_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;

    // Measured hardware timing & state telemetry
    integer b1_entry_cycle = -1;
    integer b1_entry_hat_state = -1;
    integer ldptr_start_cycle = -1;
    integer ldptr_ready_cycle = -1;

    // Zero-read model for 0x70000000 (PLM) and 0x10000000 (LDPTR RAM_BASE_ADDR);
    // only 0x00000000..0x000003FF ROM (read-only) and 0x20000000..0x2001FFFF SRAM are live.
    reg [31:0] read_data;
    always @* begin
        if (address >= 32'h20000000 && address < 32'h20020000 && address[1:0] == 2'b00) begin
            read_data = sram[address[16:2]];
        end else if (address >= 32'h70000000 && address < 32'h70002000) begin
            read_data = 32'h00000000;
        end else if (address >= 32'h10000000 && address < 32'h10010000) begin
            read_data = 32'h00000000;
        end else if (address < 32'd1024 && address[1:0] == 2'b00) begin
            read_data = rom[address[9:2]];
        end else begin
            read_data = 32'h00000000;
        end
    end

    wire [31:0] if_inst = req ? `INST_NOP : (pc < 32'd1024 ? rom[pc[9:2]] : 32'h00000013);

    tinyriscv dut (
        .clk(clk),
        .rst(rst),
        .rib_ex_req_o(req),
        .rib_ex_we_o(we),
        .rib_ex_addr_o(address),
        .rib_ex_data_o(data),
        .rib_ex_data_i(read_data),
        .rib_ex_tag_o(unused_tag_o),
        .rib_ex_tag_i(4'b0),
        .rib_ex_tag_we_o(unused_tag_we_o),
        .rib_pc_addr_o(pc),
        .rib_pc_data_i(if_inst),
        .jtag_reg_addr_i(5'd1),
        .jtag_reg_data_i(32'b0),
        .jtag_reg_we_i(1'b0),
        .jtag_reg_data_o(ra_val),
        .rib_hold_flag_i(req),
        .jtag_halt_flag_i(halt),
        .jtag_reset_flag_i(dbg_reset),
        .int_i(8'b0)
    );

    always @(posedge clk) begin
        if (rst) begin
            cyc <= cyc + 1;

            if (b1_entry_cycle < 0 && dut.ie_inst_o == 32'h0000550B) begin
                b1_entry_cycle <= cyc;
                b1_entry_hat_state <= dut.u_hat.state;
            end
            if (ldptr_start_cycle < 0 && dut.ldptr_start == 1'b1) begin
                ldptr_start_cycle <= cyc;
            end
            if (ldptr_start_cycle >= 0 && ldptr_ready_cycle < 0 && dut.ldptr_ready == 1'b1) begin
                ldptr_ready_cycle <= cyc;
            end

            if (dut.safety_check_en ||
                dut.ie_is_security_inst ||
                dut.u_ex.boundary_check_fail ||
                dut.ldptr_busy ||
                dut.ldptr_ready ||
                dut.ie_inst_o[6:0] == 7'b0001011) begin
                $display(
                    "TRACE cyc=%04d pc=0x%03x inst=0x%08x saf=%0d r1tag=%0d bnb_en=%0d bnb_v=%0d fail=%0d jmp=0x%03x we=%0d addr=0x%08x mcause=%0d plbr=0x%08x ldptr_st=%0d hat_st=%0d",
                    cyc,
                    dut.ie_inst_addr_o[11:0],
                    dut.ie_inst_o,
                    dut.safety_check_en,
                    dut.ie_reg1_tag_o,
                    dut.bnb_check_en,
                    dut.bnb_check_valid,
                    dut.u_ex.boundary_check_fail,
                    dut.u_ex.jump_addr_o[11:0],
                    we,
                    address,
                    dut.u_csr_reg.mcause,
                    dut.u_csr_reg.plbr,
                    dut.u_ldptr.ldptr_state,
                    dut.u_hat.state
                );
            end

            if (req && we) begin
                if (address >= 32'h2000F000 && address < 32'h2000F500 && address[1:0] == 2'b00) begin
                    sram[address[16:2]] <= data;
                    total_sram_writes <= total_sram_writes + 1;
                end else begin
                    $fatal(1, "FORBIDDEN or unaligned write addr=0x%08x data=0x%08x inst=0x%08x",
                           address, data, dut.ie_inst_o);
                end
            end
        end
    end

    task check_word(input integer idx, input [31:0] expected, input [255:0] label);
        begin
            if (sram[MB_BASE + idx] !== expected) begin
                $fatal(1, "FAIL %0s: mailbox[%02d]=0x%08x expected=0x%08x",
                       label, idx, sram[MB_BASE + idx], expected);
            end
        end
    endtask

    initial begin
        if (!$value$plusargs("mode=%d", mode)) $fatal(1, "Missing +mode=");
        if (!$value$plusargs("park=%h", park_off)) $fatal(1, "Missing +park=");
        if (!$value$plusargs("trap=%h", trap_off)) $fatal(1, "Missing +trap=");

        for (i = 0; i < 256; i = i + 1) rom[i] = 32'h00000013;
        for (i = 0; i < 32768; i = i + 1) sram[i] = 32'h00000000;

        $readmemh("sehtag_probe_v4.hex", rom);
        sram[MB_BASE + 35] = 32'hCAFEBABE; // dirty complete slot to verify clear at _start

        if (mode == 2) begin
            // Explicit TB model of CY63300 silicon hardcoded 0x00000004 violation jump
            force dut.u_ex.csr_mtvec_i = 32'h00000000;
        end

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (2200) @(negedge clk);

        for (i = 0; i < MB_WORDS; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        end
        for (i = 0; i < 6; i = i + 1) begin
            $display("OBJ_SRAM[%0d]=0x%08x", i, sram[IDX_OBJ0 + i]);
        end
        $display("PLM_SRAM[0]=0x%08x", sram[IDX_PLM0]);
        $display("PLM_SRAM[1]=0x%08x", sram[IDX_PLM0 + 1]);
        $display("B1_ENTRY_CYCLE=%0d", b1_entry_cycle);
        $display("B1_ENTRY_HAT_STATE=%0d", b1_entry_hat_state);
        $display("LDPTR_START_CYCLE=%0d", ldptr_start_cycle);
        $display("LDPTR_READY_CYCLE=%0d", ldptr_ready_cycle);
        $display("LDPTR_LATENCY_CYCLES=%0d", (ldptr_ready_cycle >= 0 && ldptr_start_cycle >= 0) ? (ldptr_ready_cycle - ldptr_start_cycle) : -1);
        $display("BNBCACHE0_VALID=%0d", dut.u_bnbcache.bnb_lookup_valid[0]);
        $display("BNBCACHE0_BASE=0x%08x", dut.u_bnbcache.bnb_lookup_base[0]);
        $display("BNBCACHE0_BOUND=0x%08x", dut.u_bnbcache.bnb_lookup_bound[0]);
        $display("BNBCACHE_S3_IDX=%0d", dut.u_bnbcache.bnb_index[19]);
        $display("FINAL_TAG_S3=0x%01x", dut.u_regs.ext_tags[19]);
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);
        $display("TOTAL_SRAM_WRITES=%0d", total_sram_writes);

        // Full assertions for Modes 1 & 2
        check_word(0,  32'h53455634, "magic");
        check_word(1,  32'h00000000, "entry");
        check_word(2,  32'd9,        "stage_reached");
        check_word(3,  32'h00000000, "mtvec_orig");

        // Sub-probe B under unmodified tinyriscv (hat_enable==0): sentinel 0xDEADBEEF preserved, B5 SKIP
        check_word(4,  32'hDEADBEEF, "b1_set_hbr_res");
        check_word(5,  32'd0,        "b1_trap_cnt");
        check_word(7,  32'hDEADBEEF, "b2_halloc_addr");
        check_word(8,  32'd0,        "b2_trap_cnt");
        check_word(10, 32'hDEADBEEF, "b3_hfree1_res");
        check_word(13, 32'hDEADBEEF, "b4_hfree2_res");
        check_word(16, 32'h534B4950, "b5_uaf_mem_after_skip");
        check_word(17, 32'd0,        "b5_uaf_trap_cnt");

        // Sub-probe A: WRSPREG(PLBR=0x2000F400) + LDPTR(0x4F) -> A1 3/3 legal writes (0 traps), A2 1-cyc delay
        check_word(19, 32'h2000F400, "a_plbr_set");
        check_word(20, 32'h00000000, "a_s3_after_ldptr");
        check_word(21, 32'd0,        "a1_trap_cnt");
        check_word(22, 32'd0,        "a1_mcause");
        check_word(23, 32'h41414141, "a1_buf0");
        check_word(24, 32'h42424242, "a1_buf1");
        check_word(25, 32'h44444444, "a1_buf3");
        check_word(26, 32'd1,        "a2_trap_cnt");
        check_word(27, 32'd5,        "a2_mcause");
        check_word(28, 32'hBAD0BEEF, "a2_oob0_1cyc_written");
        check_word(29, 32'hCAFEBAB1, "a2_oob1_zero_commit");

        // Cleanup & vector totals
        check_word(30, 32'h70000000, "plbr_restored");
        check_word(31, 32'h00000000, "mtvec_restored");
        check_word(32, 32'h00000000, "csr_803_final");
        if (mode == 1) begin
            check_word(33, 32'd1, "total_mtvec_cnt_m1");
            check_word(34, 32'd0, "total_vec004_cnt_m1");
        end else begin
            check_word(33, 32'd0, "total_mtvec_cnt_m2");
            check_word(34, 32'd1, "total_vec004_cnt_m2");
        end
        check_word(35, 32'd1, "complete");

        if (dut.u_bnbcache.bnb_lookup_valid[0] !== 1'b1 ||
            dut.u_bnbcache.bnb_lookup_base[0]  !== 32'h2000F200 ||
            dut.u_bnbcache.bnb_lookup_bound[0] !== 32'h2000F20F)
            $fatal(1, "FAIL bnbcache[0] expected [1, 0x2000F200, 0x2000F20F]");
        if (b1_entry_hat_state !== 0)
            $fatal(1, "FAIL u_hat.state at B1 entry expected IDLE(0), got %0d (cyc=%0d)", b1_entry_hat_state, b1_entry_cycle);
        if (ldptr_ready_cycle < 0 || ldptr_start_cycle < 0)
            $fatal(1, "FAIL u_ldptr did not complete start->ready");

        if (ra_val !== park_off)
            $fatal(1, "FAIL ra guard mismatch: ra=0x%08x expected park=0x%08x", ra_val, park_off);
        if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8))
            $fatal(1, "FAIL did not park near 0x%08x (pc=0x%08x)", park_off, pc);

        writes_before_dwell = total_sram_writes;
        repeat (100) begin
            @(negedge clk);
            if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8))
                $fatal(1, "FAIL PC escaped park loop: pc=0x%08x", pc);
            if (ra_val !== park_off)
                $fatal(1, "FAIL ra changed while parked: ra=0x%08x", ra_val);
            if (pc === park_off) park_cycles = park_cycles + 1;
        end
        $display("PARK_HITS=%0d", park_cycles);
        if (total_sram_writes !== writes_before_dwell)
            $fatal(1, "FAIL unexpected writes while parked");
        if (park_cycles < 30)
            $fatal(1, "FAIL insufficient park hits (%0d/100)", park_cycles);

        $display("PASS: Repo_Fanglongrui SEHTAG probe V4 mode=%0d (all assertions + ra==park)", mode);
        $finish;
    end
endmodule


// ============================================================================
// Mode 3: Standalone Module-Level Verification of mcu_security_system.v
// Strictly scoped to reference RTL module-level verification (NOT whole-core
// integration or silicon UAF proof!). Extracts the exact 3 opcode=0x0B words
// directly from sehtag_probe_v4.hex (compiled from candidate_sehtag_probe_v4.bin).
// ============================================================================
module tb_sehtag_probe_v4_mode3_hat;
    reg clk = 0;
    reg rst_n = 0;
    always #5 clk = ~clk;

    reg [31:0] rom [0:255];
    reg [31:0] inst_set_hbr = 32'h0;
    reg [31:0] inst_halloc  = 32'h0;
    reg [31:0] inst_hfree   = 32'h0;
    integer found_0b = 0;
    integer i;

    reg [31:0] instruction_i = 32'h0;
    reg        instruction_valid_i = 1'b0;
    reg [31:0] rs1_data_i = 32'h0;
    reg [31:0] rs2_data_i = 32'h0;
    reg [3:0]  rs1_tag_i = 4'h0;
    reg [3:0]  rs2_tag_i = 4'h0;
    reg [31:0] stack_ptr_i = 32'h2000F000;
    reg [31:0] ptr_query_addr_i = 32'h0;
    reg        ptr_query_en_i = 1'b0;

    wire [31:0] result_o;
    wire [3:0]  result_tag_o;
    wire        result_valid_o;
    wire        exception_o;
    wire [3:0]  exception_code_o;
    wire        stack_overflow_o;
    wire        ptr_freed_o;
    wire [15:0] ptr_gen_o;

    mcu_security_system u_sys (
        .clk(clk),
        .rst_n(rst_n),
        .instruction_i(instruction_i),
        .instruction_valid_i(instruction_valid_i),
        .rs1_data_i(rs1_data_i),
        .rs2_data_i(rs2_data_i),
        .rs1_tag_i(rs1_tag_i),
        .rs2_tag_i(rs2_tag_i),
        .stack_ptr_i(stack_ptr_i),
        .result_o(result_o),
        .result_tag_o(result_tag_o),
        .result_valid_o(result_valid_o),
        .exception_o(exception_o),
        .exception_code_o(exception_code_o),
        .stack_overflow_o(stack_overflow_o),
        .ptr_freed_o(ptr_freed_o),
        .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(ptr_query_addr_i),
        .ptr_query_en_i(ptr_query_en_i)
    );

    integer cyc = 0;
    integer init_done_cyc = -1;
    always @(posedge clk) begin
        if (rst_n) begin
            cyc <= cyc + 1;
            if (init_done_cyc < 0 && u_sys.mem_security.state == 3'b000) begin
                init_done_cyc <= cyc;
            end
        end
    end

    task automatic run_hat_op(
        input [255:0] op_name,
        input [31:0]  inst_word,
        input [31:0]  r1,
        input [31:0]  r2,
        output integer got_valid,
        output [31:0]  got_result,
        output integer got_exc,
        output [3:0]   got_exc_code,
        output integer got_mem_err,
        output [3:0]   got_mem_err_type,
        output integer latency_cyc
    );
        integer t0, wait_c;
        begin
            got_valid = 0;
            got_result = 32'h0;
            got_exc = 0;
            got_exc_code = 4'h0;
            got_mem_err = 0;
            got_mem_err_type = 4'h0;
            latency_cyc = -1;

            @(negedge clk);
            instruction_i = inst_word;
            rs1_data_i = r1;
            rs2_data_i = r2;
            instruction_valid_i = 1'b1;
            t0 = cyc;
            @(negedge clk);
            instruction_valid_i = 1'b0;

            for (wait_c = 1; wait_c <= 40; wait_c = wait_c + 1) begin
                if (u_sys.mem_security.error_o) begin
                    got_mem_err = 1;
                    got_mem_err_type = u_sys.mem_security.error_type_o;
                end
                if (result_valid_o || exception_o) begin
                    got_valid = result_valid_o;
                    got_result = result_o;
                    got_exc = exception_o;
                    got_exc_code = exception_code_o;
                    latency_cyc = cyc - t0;
                    wait_c = 999; // break
                end else begin
                    @(negedge clk);
                end
            end
            // Allow COMPLETE -> IDLE transition if completed
            @(negedge clk);
            @(negedge clk);
            $display(
                "MODE3_OP %0s inst=0x%08x valid=%0d res=0x%08x exc=%0d exc_code=0x%01x mem_err=%0d mem_err_type=0x%01x handler_st=%0d mem_st=%0d lat=%0d",
                op_name, inst_word, got_valid, got_result, got_exc, got_exc_code,
                got_mem_err, got_mem_err_type, u_sys.inst_handler.state, u_sys.mem_security.state, latency_cyc
            );
        end
    endtask

    integer v1, v2, v3, v4;
    reg [31:0] r1, r2, r3, r4;
    integer e1, e2, e3, e4;
    reg [3:0] ec1, ec2, ec3, ec4;
    integer me1, me2, me3, me4;
    reg [3:0] met1, met2, met3, met4;
    integer l1, l2, l3, l4;

    initial begin
        for (i = 0; i < 256; i = i + 1) rom[i] = 32'h00000013;
        $readmemh("sehtag_probe_v4.hex", rom);

        for (i = 0; i < 256; i = i + 1) begin
            if (rom[i][6:0] == 7'b0001011) begin
                found_0b = found_0b + 1;
                if (rom[i] == 32'h0000550B) inst_set_hbr = rom[i];
                if (rom[i] == 32'h00C5950B) inst_halloc  = rom[i];
                if (rom[i] == 32'h0005A50B) inst_hfree   = rom[i];
            end
        end
        $display("MODE3_EXTRACTED_0B count=%0d SET_HBR=0x%08x HALLOC=0x%08x HFREE=0x%08x",
                 found_0b, inst_set_hbr, inst_halloc, inst_hfree);
        if (inst_set_hbr !== 32'h0000550B || inst_halloc !== 32'h00C5950B || inst_hfree !== 32'h0005A50B)
            $fatal(1, "FAIL Mode 3: missing expected 0x0B raw words in compiled image");

        repeat (4) @(negedge clk);
        rst_n = 1;

        // Wait for INIT (256 cycles) -> IDLE
        repeat (270) @(negedge clk);
        $display("MODE3_HAT_INIT_DONE_CYCLE=%0d", init_done_cyc);

        run_hat_op("SET_HBR",   inst_set_hbr, 32'h0,        32'h0, v1, r1, e1, ec1, me1, met1, l1);
        run_hat_op("HALLOC",    inst_halloc,  32'd256,      32'd1, v2, r2, e2, ec2, me2, met2, l2);
        run_hat_op("HFREE_1ST", inst_hfree,   r2,           32'h0, v3, r3, e3, ec3, me3, met3, l3);
        run_hat_op("HFREE_2ND", inst_hfree,   r2,           32'h0, v4, r4, e4, ec4, me4, met4, l4);

        // Combinational ptr_query check on freed address
        @(negedge clk);
        ptr_query_addr_i = r2;
        ptr_query_en_i   = 1'b1;
        #2;
        $display("MODE3_PTR_QUERY addr=0x%08x ptr_freed_o=%0d ptr_gen_o=%0d", r2, ptr_freed_o, ptr_gen_o);

        $display("MODE3_SUMMARY set_hbr_ok=%0d halloc_ok=%0d hfree1_ok=%0d hfree2_exc_o=%0d hfree2_mem_err=%0d hfree2_err_type=0x%01x ptr_freed_ok=%0d",
                 (v1 == 1 && r1 == 32'h1),
                 (v2 == 1 && r2 == 32'h20000000),
                 (v3 == 1 && r3 == 32'h1),
                 e4, me4, met4, ptr_freed_o);
        $finish;
    end
endmodule
