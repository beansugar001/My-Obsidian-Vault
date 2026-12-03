`timescale 1ns/1ps
`include "defines.v"

// ============================================================================
// CY63300 SEHTAG Probe V4A-v2 — Dual-Descriptor LDPTR Reference RTL Testbench
// Strictly enforces exact 512 B ROM (rom[0:127]) with unreachable .rodata
// descriptor at 0x1E0..0x1E7 and park loop at 0x1F0..0x1FC.
//
// Bus model faithfully reproduces CY63300 V4A real-silicon observations:
//   - 0x20000000..0x2001FFFF : SRAM (writable only in 0x2000F000..0x2000F4FF)
//   - 0x70000000..0x70001FFF : dead PLM -> returns 0x00000000
//   - 0x10000000..0x100001FF : Flash Page 0 alias -> returns rom[addr[8:2]]
//   - 0x00000000..0x000001FF : Flash Page 0 direct -> returns rom[addr[8:2]]
//   - other (incl. 0x3000F300 from 0x10000000 | 0x2000F300) -> 0x00000000
//
// Modes:
//   - Mode 1 (`flash_alias_0x10000000_model_mtvec`): unmodified tinyriscv mtvec
//   - Mode 2 (`flash_alias_0x10000000_vec004_tb_model`): TB forces csr_mtvec_i=0
//            to explicitly model CY63300 silicon hardcoded 0x00000004 catcher.
// ============================================================================

module tb_v4a_v2;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    reg [31:0] rom  [0:127];
    reg [31:0] sram [0:32767];
    localparam integer MB_BASE   = 15360; // 0x0F000 >> 2
    localparam integer MB_WORDS  = 31;
    localparam integer IDX_OBJ0  = 15488; // 0x0F200 >> 2
    localparam integer IDX_DESC0 = 15552; // 0x0F300 >> 2
    localparam integer IDX_PLM0  = 15616; // 0x0F400 >> 2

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

    integer ldptr_count = 0;
    reg     prev_ldptr_start = 1'b0;
    integer ldptr_start_cyc [1:2];
    integer ldptr_ready_cyc [1:2];
    reg [31:0] ldptr_ptr_addr [1:2];
    reg [31:0] ldptr_id_addr  [1:2];

    reg [31:0] read_data;
    always @* begin
        if (address >= 32'h20000000 && address < 32'h20020000 && address[1:0] == 2'b00)
            read_data = sram[address[16:2]];
        else if (address >= 32'h70000000 && address < 32'h70002000)
            read_data = 32'h00000000;
        else if (address >= 32'h10000000 && address < 32'h10000200 && address[1:0] == 2'b00)
            read_data = rom[address[8:2]];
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

            // Strictly prove 0x1E0..0x1E7 .rodata descriptor is NEVER executed in EX stage
            // (flushed speculative IF prefetch past 0x1DC `ret` is normal in 3-stage pipeline)
            if (dut.ie_inst_addr_o == 32'h000001E0 || dut.ie_inst_addr_o == 32'h000001E4) begin
                $fatal(1, "FORBIDDEN execution reached .rodata descriptor ie_pc=0x%08x inst=0x%08x",
                       dut.ie_inst_addr_o, dut.ie_inst_o);
            end

            if (dut.ldptr_start == 1'b1 && prev_ldptr_start == 1'b0) begin
                if (ldptr_count < 2) begin
                    ldptr_count <= ldptr_count + 1;
                    ldptr_start_cyc[ldptr_count + 1] <= cyc;
                end
            end
            prev_ldptr_start <= dut.ldptr_start;

            if (ldptr_count >= 1 && ldptr_count <= 2) begin
                if (dut.u_ldptr.ldptr_state == 4'b0011 && ldptr_ptr_addr[ldptr_count] == 32'hFFFFFFFF)
                    ldptr_ptr_addr[ldptr_count] <= dut.u_ldptr.mem_addr_o;
                if (dut.u_ldptr.ldptr_state == 4'b0101 && ldptr_id_addr[ldptr_count] == 32'hFFFFFFFF)
                    ldptr_id_addr[ldptr_count] <= dut.u_ldptr.mem_addr_o;
                if (dut.ldptr_ready == 1'b1 && ldptr_ready_cyc[ldptr_count] < 0)
                    ldptr_ready_cyc[ldptr_count] <= cyc;
            end

            if (dut.safety_check_en || dut.ie_is_security_inst || dut.u_ex.boundary_check_fail ||
                dut.ldptr_busy || dut.ldptr_ready) begin
                $display(
                    "TRACE cyc=%04d pc=0x%03x inst=0x%08x saf=%0d r1tag=%0d bnb_en=%0d bnb_v=%0d fail=%0d jmp=0x%03x we=%0d addr=0x%08x rdata=0x%08x mcause=%0d plbr=0x%08x ldptr_st=%0d",
                    cyc, dut.ie_inst_addr_o[11:0], dut.ie_inst_o, dut.safety_check_en, dut.ie_reg1_tag_o,
                    dut.bnb_check_en, dut.bnb_check_valid, dut.u_ex.boundary_check_fail,
                    dut.u_ex.jump_addr_o[11:0], we, address, read_data, dut.u_csr_reg.mcause,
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
        ldptr_start_cyc[1] = -1; ldptr_start_cyc[2] = -1;
        ldptr_ready_cyc[1] = -1; ldptr_ready_cyc[2] = -1;
        ldptr_ptr_addr[1]  = 32'hFFFFFFFF; ldptr_ptr_addr[2]  = 32'hFFFFFFFF;
        ldptr_id_addr[1]   = 32'hFFFFFFFF; ldptr_id_addr[2]   = 32'hFFFFFFFF;

        $readmemh("sehtag_probe_v4a_v2.hex", rom);
        sram[MB_BASE + 30] = 32'hCAFEBABE; // dirty complete slot

        if (mode == 2) begin
            // Explicit TB model of CY63300 silicon hardcoded 0x00000004 violation vector
            force dut.u_ex.csr_mtvec_i = 32'h00000000;
        end

        repeat (5) @(negedge clk);
        rst = 1;
        repeat (1600) @(negedge clk);

        for (i = 0; i < MB_WORDS; i = i + 1) $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        for (i = 0; i < 6; i = i + 1) $display("OBJ_SRAM[%0d]=0x%08x", i, sram[IDX_OBJ0 + i]);
        for (i = 0; i < 2; i = i + 1) $display("DESC_SRAM[%0d]=0x%08x", i, sram[IDX_DESC0 + i]);
        for (i = 0; i < 2; i = i + 1) $display("PLM_SRAM[%0d]=0x%08x", i, sram[IDX_PLM0 + i]);
        $display("LDPTR_COUNT=%0d", ldptr_count);
        $display("LDPTR1_ADDR_PTR=0x%08x", ldptr_ptr_addr[1]);
        $display("LDPTR1_ADDR_ID=0x%08x", ldptr_id_addr[1]);
        $display("LDPTR1_LATENCY=%0d", (ldptr_ready_cyc[1] >= 0 && ldptr_start_cyc[1] >= 0) ? (ldptr_ready_cyc[1] - ldptr_start_cyc[1]) : -1);
        $display("LDPTR2_ADDR_PTR=0x%08x", ldptr_ptr_addr[2]);
        $display("LDPTR2_ADDR_ID=0x%08x", ldptr_id_addr[2]);
        $display("LDPTR2_LATENCY=%0d", (ldptr_ready_cyc[2] >= 0 && ldptr_start_cyc[2] >= 0) ? (ldptr_ready_cyc[2] - ldptr_start_cyc[2]) : -1);
        $display("BNBCACHE0_VALID=%0d", dut.u_bnbcache.bnb_lookup_valid[0]);
        $display("BNBCACHE0_BASE=0x%08x", dut.u_bnbcache.bnb_lookup_base[0]);
        $display("BNBCACHE0_BOUND=0x%08x", dut.u_bnbcache.bnb_lookup_bound[0]);
        $display("FINAL_PLBR=0x%08x", dut.u_csr_reg.plbr);
        $display("FINAL_MTVEC=0x%08x", dut.u_csr_reg.mtvec);
        $display("FINAL_SAFETY_EN=%0d", dut.safety_check_en);
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);
        $display("TOTAL_SRAM_WRITES=%0d", total_sram_writes);

        // Header & setup
        check_word(0,  32'h56344132, "magic");
        check_word(1,  32'h00000000, "entry");
        check_word(2,  32'd4,        "stage_reached");
        check_word(3,  32'h00000000, "mtvec_orig");
        check_word(4,  32'h2000F400, "plbr_set");

        // P1 (SRAM desc 0x2000F300 -> RTL ldptr ORs 0x10000000 -> 0x3000F300 reads 0)
        check_word(5,  32'h00000000, "p1_s3_after_ldptr");
        check_word(6,  32'd0,        "p1_a1_trap_cnt");
        check_word(7,  32'd0,        "p1_a1_mcause");
        check_word(8,  32'd1,        "p1_a2_trap_cnt");
        check_word(9,  32'd5,        "p1_a2_mcause");
        check_word(10, 32'h41414141, "p1_a1_buf0");
        check_word(11, 32'h42424242, "p1_a1_buf1");
        check_word(12, 32'h11110008, "p1_a1_buf2");
        check_word(13, 32'h44444444, "p1_a1_buf3");
        check_word(14, 32'hBAD0BEEF, "p1_a2_oob0");
        check_word(15, 32'hCAFEBAB1, "p1_a2_oob1");

        // P2 (Flash desc 0x000001E0 -> 0x100001E0 alias hits rom[120..121] = {0x2000F200, 0})
        check_word(16, 32'h2000F200, "p2_s3_after_ldptr");
        check_word(17, 32'd0,        "p2_a1_trap_cnt");
        check_word(18, 32'd0,        "p2_a1_mcause");
        check_word(19, 32'd1,        "p2_a2_trap_cnt");
        check_word(20, 32'd5,        "p2_a2_mcause");
        check_word(21, 32'h51515151, "p2_a1_buf0");
        check_word(22, 32'h52525252, "p2_a1_buf1");
        check_word(23, 32'h22220008, "p2_a1_buf2");
        check_word(24, 32'h54545454, "p2_a1_buf3");
        check_word(25, 32'hBAD0C0DE, "p2_a2_oob0");
        check_word(26, 32'hD00DBAB1, "p2_a2_oob1");

        // Footer
        check_word(27, 32'h70000000, "plbr_restored");
        if (mode == 1) begin
            check_word(28, 32'd2, "total_mtvec_cnt_m1");
            check_word(29, 32'd0, "total_vec004_cnt_m1");
        end else begin
            check_word(28, 32'd0, "total_mtvec_cnt_m2");
            check_word(29, 32'd2, "total_vec004_cnt_m2");
        end
        check_word(30, 32'd1, "complete");

        // Internal RTL hardware state assertions
        if (ldptr_count !== 2 || ldptr_ready_cyc[1] < 0 || ldptr_ready_cyc[2] < 0)
            $fatal(1, "FAIL expected 2 completed LDPTR invocations, got count=%0d", ldptr_count);
        if (ldptr_ptr_addr[1] !== 32'h3000F300 || ldptr_id_addr[1] !== 32'h3000F304)
            $fatal(1, "FAIL P1 LDPTR bus addr mismatch: ptr=0x%08x id=0x%08x", ldptr_ptr_addr[1], ldptr_id_addr[1]);
        if (ldptr_ptr_addr[2] !== 32'h100001E0 || ldptr_id_addr[2] !== 32'h100001E4)
            $fatal(1, "FAIL P2 LDPTR bus addr mismatch: ptr=0x%08x id=0x%08x", ldptr_ptr_addr[2], ldptr_id_addr[2]);
        if (dut.u_bnbcache.bnb_lookup_valid[0] !== 1'b1 ||
            dut.u_bnbcache.bnb_lookup_base[0]  !== 32'h2000F200 ||
            dut.u_bnbcache.bnb_lookup_bound[0] !== 32'h2000F20F)
            $fatal(1, "FAIL bnbcache[0] expected [1, 0x2000F200, 0x2000F20F]");
        if (dut.u_csr_reg.plbr !== 32'h70000000 || dut.u_csr_reg.mtvec !== 32'h00000000 || dut.safety_check_en !== 1'b0)
            $fatal(1, "FAIL CSR cleanup check");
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

        $display("PASS: V4A_V2_LDPTR mode=%0d (all assertions + ra==0x1F4)", mode);
        $finish;
    end
endmodule
