`timescale 1ns/1ps
`include "defines.v"

// ============================================================================
// CY63300 SEHTAG Split Probes V4A (LDPTR) & V4B (HAT 0x0B) — Reference RTL TB
// Strictly enforces exact 512 B ROM (rom[0:127]) for both V4A and V4B.
//   - Top 1 (`tb_v4a_ldptr`)    : V4A Mode 1 (mtvec) & Mode 2 (TB-applied 0x004)
//   - Top 2 (`tb_v4b_core`)     : V4B Mode 1 (tinyriscv hat_enable==0 baseline)
//   - Top 3 (`tb_v4b_mode2_hat`): V4B Mode 2 (standalone mcu_security_system.v)
// ============================================================================

module tb_v4a_ldptr;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    reg [31:0] rom  [0:127];
    reg [31:0] sram [0:32767];
    localparam integer MB_BASE  = 15360; // 0x0F000 >> 2
    localparam integer MB_WORDS = 21;
    localparam integer IDX_OBJ0 = 15488; // 0x0F200 >> 2
    localparam integer IDX_PLM0 = 15616; // 0x0F400 >> 2

    wire req, we;
    wire [31:0] pc, address, data, ra_val;
    wire [3:0]  unused_tag_o;
    wire        unused_tag_we_o;

    integer mode = 1;
    integer park_off = 32'h1F4;
    integer trap_off = 32'h0;
    integer i, cyc = 0;
    integer total_sram_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;
    integer ldptr_start_cycle = -1;
    integer ldptr_ready_cycle = -1;

    // 0x70000000 & 0x10000000 return 0x00000000; only 512 B ROM and SRAM alive
    reg [31:0] read_data;
    always @* begin
        if (address >= 32'h20000000 && address < 32'h20020000 && address[1:0] == 2'b00)
            read_data = sram[address[16:2]];
        else if (address >= 32'h70000000 && address < 32'h70002000)
            read_data = 32'h00000000;
        else if (address >= 32'h10000000 && address < 32'h10010000)
            read_data = 32'h00000000;
        else if (address < 32'd512 && address[1:0] == 2'b00)
            read_data = rom[address[8:2]];
        else
            read_data = 32'h00000000;
    end

    wire [31:0] if_inst = req ? `INST_NOP : (pc < 32'd512 ? rom[pc[8:2]] : 32'h00000013);

    tinyriscv dut (
        .clk(clk), .rst(rst),
        .rib_ex_req_o(req), .rib_ex_we_o(we), .rib_ex_addr_o(address),
        .rib_ex_data_o(data), .rib_ex_data_i(read_data),
        .rib_ex_tag_o(unused_tag_o), .rib_ex_tag_i(4'b0), .rib_ex_tag_we_o(unused_tag_we_o),
        .rib_pc_addr_o(pc), .rib_pc_data_i(if_inst),
        .jtag_reg_addr_i(5'd1), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(ra_val),
        .rib_hold_flag_i(req), .jtag_halt_flag_i(halt), .jtag_reset_flag_i(dbg_reset), .int_i(8'b0)
    );

    always @(posedge clk) begin
        if (rst) begin
            cyc <= cyc + 1;
            if (ldptr_start_cycle < 0 && dut.ldptr_start == 1'b1)
                ldptr_start_cycle <= cyc;
            if (ldptr_start_cycle >= 0 && ldptr_ready_cycle < 0 && dut.ldptr_ready == 1'b1)
                ldptr_ready_cycle <= cyc;

            if (dut.safety_check_en || dut.ie_is_security_inst || dut.u_ex.boundary_check_fail ||
                dut.ldptr_busy || dut.ldptr_ready) begin
                $display(
                    "TRACE cyc=%04d pc=0x%03x inst=0x%08x saf=%0d r1tag=%0d bnb_en=%0d bnb_v=%0d fail=%0d jmp=0x%03x we=%0d addr=0x%08x mcause=%0d plbr=0x%08x ldptr_st=%0d",
                    cyc, dut.ie_inst_addr_o[11:0], dut.ie_inst_o, dut.safety_check_en, dut.ie_reg1_tag_o,
                    dut.bnb_check_en, dut.bnb_check_valid, dut.u_ex.boundary_check_fail,
                    dut.u_ex.jump_addr_o[11:0], we, address, dut.u_csr_reg.mcause,
                    dut.u_csr_reg.plbr, dut.u_ldptr.ldptr_state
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
            if (sram[MB_BASE + idx] !== expected)
                $fatal(1, "FAIL %0s: mailbox[%02d]=0x%08x expected=0x%08x",
                       label, idx, sram[MB_BASE + idx], expected);
        end
    endtask

    initial begin
        if (!$value$plusargs("mode=%d", mode)) $fatal(1, "Missing +mode=");
        if (!$value$plusargs("park=%h", park_off)) $fatal(1, "Missing +park=");
        if (!$value$plusargs("trap=%h", trap_off)) $fatal(1, "Missing +trap=");

        for (i = 0; i < 128; i = i + 1) rom[i] = 32'h00000013;
        for (i = 0; i < 32768; i = i + 1) sram[i] = 32'h00000000;
        $readmemh("sehtag_probe_v4a_ldptr.hex", rom);
        sram[MB_BASE + 20] = 32'hCAFEBABE; // dirty complete slot

        if (mode == 2) begin
            // Explicit TB model of CY63300 silicon hardcoded 0x00000004 violation vector
            force dut.u_ex.csr_mtvec_i = 32'h00000000;
        end

        repeat (5) @(negedge clk);
        rst = 1;
        repeat (1000) @(negedge clk);

        for (i = 0; i < MB_WORDS; i = i + 1) $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        for (i = 0; i < 6; i = i + 1) $display("OBJ_SRAM[%0d]=0x%08x", i, sram[IDX_OBJ0 + i]);
        $display("PLM_SRAM[0]=0x%08x", sram[IDX_PLM0]);
        $display("PLM_SRAM[1]=0x%08x", sram[IDX_PLM0 + 1]);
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

        check_word(0,  32'h56344131, "magic");
        check_word(1,  32'h00000000, "entry");
        check_word(2,  32'd7,        "stage_reached");
        check_word(3,  32'h00000000, "mtvec_orig");
        check_word(4,  32'h2000F400, "a_plbr_set");
        check_word(5,  32'h00000000, "a_s3_after_ldptr");
        check_word(6,  32'd0,        "a1_trap_cnt");
        check_word(7,  32'd0,        "a1_mcause");
        check_word(8,  32'h41414141, "a1_buf0");
        check_word(9,  32'h42424242, "a1_buf1");
        check_word(10, 32'h44444444, "a1_buf3");
        check_word(11, 32'd1,        "a2_trap_cnt");
        check_word(12, 32'd5,        "a2_mcause");
        check_word(13, 32'hBAD0BEEF, "a2_oob0");
        check_word(14, 32'hCAFEBAB1, "a2_oob1");
        check_word(15, 32'h70000000, "plbr_restored");
        check_word(16, 32'h00000000, "mtvec_restored");
        check_word(17, 32'h00000000, "csr_803_final");
        if (mode == 1) begin
            check_word(18, 32'd1, "total_mtvec_cnt_m1");
            check_word(19, 32'd0, "total_vec004_cnt_m1");
        end else begin
            check_word(18, 32'd0, "total_mtvec_cnt_m2");
            check_word(19, 32'd1, "total_vec004_cnt_m2");
        end
        check_word(20, 32'd1, "complete");

        if (dut.u_bnbcache.bnb_lookup_valid[0] !== 1'b1 ||
            dut.u_bnbcache.bnb_lookup_base[0]  !== 32'h2000F200 ||
            dut.u_bnbcache.bnb_lookup_bound[0] !== 32'h2000F20F)
            $fatal(1, "FAIL bnbcache[0] expected [1, 0x2000F200, 0x2000F20F]");
        if (ldptr_ready_cycle < 0 || ldptr_start_cycle < 0)
            $fatal(1, "FAIL u_ldptr did not complete");
        if (ra_val !== park_off)
            $fatal(1, "FAIL ra mismatch: ra=0x%08x expected=0x%08x", ra_val, park_off);

        writes_before_dwell = total_sram_writes;
        repeat (100) begin
            @(negedge clk);
            if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8))
                $fatal(1, "FAIL PC escaped park loop: pc=0x%08x", pc);
            if (ra_val !== park_off)
                $fatal(1, "FAIL ra changed while parked");
            if (pc === park_off) park_cycles = park_cycles + 1;
        end
        $display("PARK_HITS=%0d", park_cycles);
        if (total_sram_writes !== writes_before_dwell || park_cycles < 30)
            $fatal(1, "FAIL park dwell check");

        $display("PASS: V4A_LDPTR mode=%0d (all assertions + ra==0x1F4)", mode);
        $finish;
    end
endmodule


module tb_v4b_core;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    reg [31:0] rom  [0:127];
    reg [31:0] sram [0:32767];
    localparam integer MB_BASE  = 15360; // 0x0F000 >> 2
    localparam integer MB_WORDS = 24;

    wire req, we;
    wire [31:0] pc, address, data, ra_val;
    wire [3:0]  unused_tag_o;
    wire        unused_tag_we_o;

    integer park_off = 32'h1F4;
    integer i, cyc = 0;
    integer total_sram_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;
    integer b1_entry_cycle = -1;
    integer b1_entry_hat_state = -1;

    reg [31:0] read_data;
    always @* begin
        if (address >= 32'h20000000 && address < 32'h20020000 && address[1:0] == 2'b00)
            read_data = sram[address[16:2]];
        else if (address < 32'd512 && address[1:0] == 2'b00)
            read_data = rom[address[8:2]];
        else
            read_data = 32'h00000000;
    end

    wire [31:0] if_inst = req ? `INST_NOP : (pc < 32'd512 ? rom[pc[8:2]] : 32'h00000013);

    tinyriscv dut (
        .clk(clk), .rst(rst),
        .rib_ex_req_o(req), .rib_ex_we_o(we), .rib_ex_addr_o(address),
        .rib_ex_data_o(data), .rib_ex_data_i(read_data),
        .rib_ex_tag_o(unused_tag_o), .rib_ex_tag_i(4'b0), .rib_ex_tag_we_o(unused_tag_we_o),
        .rib_pc_addr_o(pc), .rib_pc_data_i(if_inst),
        .jtag_reg_addr_i(5'd1), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(ra_val),
        .rib_hold_flag_i(req), .jtag_halt_flag_i(halt), .jtag_reset_flag_i(dbg_reset), .int_i(8'b0)
    );

    always @(posedge clk) begin
        if (rst) begin
            cyc <= cyc + 1;
            if (b1_entry_cycle < 0 && dut.ie_inst_o == 32'h0000550B) begin
                b1_entry_cycle <= cyc;
                b1_entry_hat_state <= dut.u_hat.state;
            end
            if (dut.ie_inst_o[6:0] == 7'b0001011 || dut.safety_check_en || dut.u_ex.boundary_check_fail) begin
                $display(
                    "TRACE cyc=%04d pc=0x%03x inst=0x%08x saf=%0d fail=%0d hat_st=%0d",
                    cyc, dut.ie_inst_addr_o[11:0], dut.ie_inst_o, dut.safety_check_en,
                    dut.u_ex.boundary_check_fail, dut.u_hat.state
                );
            end
            if (req && we) begin
                if (address >= 32'h2000F000 && address < 32'h2000F500 && address[1:0] == 2'b00) begin
                    sram[address[16:2]] <= data;
                    total_sram_writes <= total_sram_writes + 1;
                end else begin
                    $fatal(1, "FORBIDDEN write addr=0x%08x data=0x%08x", address, data);
                end
            end
        end
    end

    task check_word(input integer idx, input [31:0] expected, input [255:0] label);
        begin
            if (sram[MB_BASE + idx] !== expected)
                $fatal(1, "FAIL %0s: mailbox[%02d]=0x%08x expected=0x%08x",
                       label, idx, sram[MB_BASE + idx], expected);
        end
    endtask

    initial begin
        if (!$value$plusargs("park=%h", park_off)) $fatal(1, "Missing +park=");
        for (i = 0; i < 128; i = i + 1) rom[i] = 32'h00000013;
        for (i = 0; i < 32768; i = i + 1) sram[i] = 32'h00000000;
        $readmemh("sehtag_probe_v4b_hat.hex", rom);
        sram[MB_BASE + 23] = 32'hCAFEBABE; // dirty complete slot

        repeat (5) @(negedge clk);
        rst = 1;
        repeat (1400) @(negedge clk);

        for (i = 0; i < MB_WORDS; i = i + 1) $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        $display("B1_ENTRY_CYCLE=%0d", b1_entry_cycle);
        $display("B1_ENTRY_HAT_STATE=%0d", b1_entry_hat_state);
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);
        $display("TOTAL_SRAM_WRITES=%0d", total_sram_writes);

        check_word(0,  32'h56344231, "magic");
        check_word(1,  32'h00000000, "entry");
        check_word(2,  32'd7,        "stage_reached");
        check_word(3,  32'h00000000, "mtvec_orig");
        check_word(4,  32'hDEADBEEF, "b1_set_hbr_res");
        check_word(5,  32'd0,        "b1_trap_cnt");
        check_word(7,  32'hDEADBEEF, "b2_halloc_addr");
        check_word(8,  32'd0,        "b2_trap_cnt");
        check_word(10, 32'hDEADBEEF, "b3_hfree1_res");
        check_word(11, 32'd0,        "b3_trap_cnt");
        check_word(13, 32'h534B4950, "b4_uaf_skip");
        check_word(14, 32'd0,        "b4_uaf_trap_cnt");
        check_word(16, 32'hDEADBEEF, "b5_hfree2_res");
        check_word(17, 32'd0,        "b5_trap_cnt");
        check_word(19, 32'h00000000, "mtvec_restored");
        check_word(20, 32'h00000000, "csr_803_final");
        check_word(21, 32'd0,        "total_mtvec_cnt");
        check_word(22, 32'd0,        "total_vec004_cnt");
        check_word(23, 32'd1,        "complete");

        if (b1_entry_hat_state !== 0 || b1_entry_cycle < 256)
            $fatal(1, "FAIL u_hat.state expected IDLE(0) at cyc>=256, got state=%0d cyc=%0d", b1_entry_hat_state, b1_entry_cycle);
        if (ra_val !== park_off)
            $fatal(1, "FAIL ra mismatch: ra=0x%08x expected=0x%08x", ra_val, park_off);

        writes_before_dwell = total_sram_writes;
        repeat (100) begin
            @(negedge clk);
            if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8))
                $fatal(1, "FAIL PC escaped park loop: pc=0x%08x", pc);
            if (ra_val !== park_off)
                $fatal(1, "FAIL ra changed while parked");
            if (pc === park_off) park_cycles = park_cycles + 1;
        end
        $display("PARK_HITS=%0d", park_cycles);
        if (total_sram_writes !== writes_before_dwell || park_cycles < 30)
            $fatal(1, "FAIL park dwell check");

        $display("PASS: V4B_CORE_HAT_OFF_BASELINE (all assertions + ra==0x1F4)");
        $finish;
    end
endmodule


// Standalone module-level check of unmodified mcu_security_system.v using the exact 3 `0x0B`
// words extracted from the compiled 512 B candidate_sehtag_probe_v4b_hat.bin.
module tb_v4b_mode2_hat;
    reg clk = 0;
    reg rst_n = 0;
    always #5 clk = ~clk;

    reg [31:0] rom [0:127];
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
        .clk(clk), .rst_n(rst_n),
        .instruction_i(instruction_i), .instruction_valid_i(instruction_valid_i),
        .rs1_data_i(rs1_data_i), .rs2_data_i(rs2_data_i),
        .rs1_tag_i(rs1_tag_i), .rs2_tag_i(rs2_tag_i),
        .stack_ptr_i(stack_ptr_i),
        .result_o(result_o), .result_tag_o(result_tag_o),
        .result_valid_o(result_valid_o), .exception_o(exception_o),
        .exception_code_o(exception_code_o), .stack_overflow_o(stack_overflow_o),
        .ptr_freed_o(ptr_freed_o), .ptr_gen_o(ptr_gen_o),
        .ptr_query_addr_i(ptr_query_addr_i), .ptr_query_en_i(ptr_query_en_i)
    );

    integer cyc = 0;
    integer init_done_cyc = -1;
    always @(posedge clk) begin
        if (rst_n) begin
            cyc <= cyc + 1;
            if (init_done_cyc < 0 && u_sys.mem_security.state == 3'b000)
                init_done_cyc <= cyc;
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
            got_valid = 0; got_result = 32'h0; got_exc = 0; got_exc_code = 4'h0;
            got_mem_err = 0; got_mem_err_type = 4'h0; latency_cyc = -1;
            @(negedge clk);
            instruction_i = inst_word; rs1_data_i = r1; rs2_data_i = r2;
            instruction_valid_i = 1'b1; t0 = cyc;
            @(negedge clk);
            instruction_valid_i = 1'b0;
            for (wait_c = 1; wait_c <= 40; wait_c = wait_c + 1) begin
                if (u_sys.mem_security.error_o) begin
                    got_mem_err = 1;
                    got_mem_err_type = u_sys.mem_security.error_type_o;
                end
                if (result_valid_o || exception_o) begin
                    got_valid = result_valid_o; got_result = result_o;
                    got_exc = exception_o; got_exc_code = exception_code_o;
                    latency_cyc = cyc - t0;
                    wait_c = 999;
                end else begin
                    @(negedge clk);
                end
            end
            @(negedge clk);
            @(negedge clk);
            $display(
                "MODE2_HAT_OP %0s inst=0x%08x valid=%0d res=0x%08x exc=%0d exc_code=0x%01x mem_err=%0d mem_err_type=0x%01x handler_st=%0d mem_st=%0d lat=%0d",
                op_name, inst_word, got_valid, got_result, got_exc, got_exc_code,
                got_mem_err, got_mem_err_type, u_sys.inst_handler.state, u_sys.mem_security.state, latency_cyc
            );
        end
    endtask

    integer v1, v2, v3, v4, e1, e2, e3, e4, me1, me2, me3, me4, l1, l2, l3, l4;
    integer got_ptr_freed = 0;
    reg [31:0] r1, r2, r3, r4;
    reg [3:0] ec1, ec2, ec3, ec4, met1, met2, met3, met4;

    initial begin
        for (i = 0; i < 128; i = i + 1) rom[i] = 32'h00000013;
        $readmemh("sehtag_probe_v4b_hat.hex", rom);
        for (i = 0; i < 128; i = i + 1) begin
            if (rom[i][6:0] == 7'b0001011) begin
                found_0b = found_0b + 1;
                if (rom[i] == 32'h0000550B) inst_set_hbr = rom[i];
                if (rom[i] == 32'h00C5950B) inst_halloc  = rom[i];
                if (rom[i] == 32'h0005A50B) inst_hfree   = rom[i];
            end
        end
        $display("MODE2_EXTRACTED_0B count=%0d SET_HBR=0x%08x HALLOC=0x%08x HFREE=0x%08x",
                 found_0b, inst_set_hbr, inst_halloc, inst_hfree);
        if (inst_set_hbr !== 32'h0000550B || inst_halloc !== 32'h00C5950B || inst_hfree !== 32'h0005A50B)
            $fatal(1, "FAIL Mode 2 HAT: missing expected 0x0B raw words in 512 B V4B image");

        repeat (4) @(negedge clk);
        rst_n = 1;
        repeat (270) @(negedge clk);
        $display("MODE2_HAT_INIT_DONE_CYCLE=%0d", init_done_cyc);

        run_hat_op("SET_HBR",   inst_set_hbr, 32'h0,   32'h0, v1, r1, e1, ec1, me1, met1, l1);
        run_hat_op("HALLOC",    inst_halloc,  32'd256, 32'd1, v2, r2, e2, ec2, me2, met2, l2);
        run_hat_op("HFREE_1ST", inst_hfree,   r2,      32'h0, v3, r3, e3, ec3, me3, met3, l3);

        // Query freed pointer BEFORE Double-Free (mirroring V4B's safe execution order!)
        @(negedge clk);
        ptr_query_addr_i = r2;
        ptr_query_en_i   = 1'b1;
        #2;
        got_ptr_freed = ptr_freed_o;
        $display("MODE2_PTR_QUERY addr=0x%08x ptr_freed_o=%0d ptr_gen_o=%0d", r2, ptr_freed_o, ptr_gen_o);
        ptr_query_en_i   = 1'b0;

        run_hat_op("HFREE_2ND", inst_hfree,   r2,      32'h0, v4, r4, e4, ec4, me4, met4, l4);

        if (!(v1 == 1 && r1 == 32'h1)) $fatal(1, "FAIL SET_HBR");
        if (!(v2 == 1 && r2 == 32'h20000000)) $fatal(1, "FAIL HALLOC");
        if (!(v3 == 1 && r3 == 32'h1)) $fatal(1, "FAIL 1st HFREE");
        if (got_ptr_freed !== 1) $fatal(1, "FAIL ptr_query freed_o != 1");
        if (!(me4 == 1 && met4 == 4'h8)) $fatal(1, "FAIL 2nd HFREE did not assert mem_security.error_o/ERR_DOUBLE_FREE");

        $display("PASS: V4B_HAT_MODULE_LEVEL (known_valid_o_bug=%0d)", (e4 == 0 && u_sys.inst_handler.state == 3));
        $finish;
    end
endmodule
