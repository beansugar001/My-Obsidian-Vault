`timescale 1ns/1ps
`include "defines.v"

// ============================================================================
// CY63300 SEHTAG Probe V5 — Pure-Hardware {P, T, SL} + TCU Pillars Reference TB
// Strictly enforces exact 512 B ROM (rom[0:127]) and zero-read 0x70000000 PLM
// with 0x10000000 Flash Page 0 alias (faithfully matching CY63300 real silicon):
//   - Mode 1 (`zero_read_plm_mtvec`)          : unmodified tinyriscv mtvec path
//   - Mode 2 (`zero_read_plm_vec004_tb_model`): TB forces csr_mtvec_i=0 to model
//                                               CY63300 hardcoded 0x00000004 catcher
// Asserts all 8 positive/negative pure-hardware controls (T1, T2a/b/c, T3a/b, T4a/b)
// + FINAL_RA == 0x000001F4 == park + 100-cycle zero-write park dwell.
// ============================================================================

module tb_v5_tcu_flow;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    reg [31:0] rom  [0:127];
    reg [31:0] sram [0:32767];
    localparam integer MB_BASE  = 15360; // 0x0F000 >> 2
    localparam integer MB_WORDS = 31;
    localparam integer IDX_OBJ0 = 15488; // 0x0F200 >> 2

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
            if (dut.safety_check_en || dut.ie_is_security_inst || dut.u_ex.boundary_check_fail ||
                dut.tcu_illegal_op || dut.ldptr_busy || dut.ldptr_ready) begin
                $display(
                    "TRACE cyc=%04d pc=0x%03x inst=0x%08x saf=%0d r1t=%0d r2t=%0d tcu_ill=%0d fail=%0d jmp=0x%03x we=%0d addr=0x%08x mcause=%0d tag_s3=0x%01x tag_a5=0x%01x tag_a6=0x%01x",
                    cyc, dut.ie_inst_addr_o[11:0], dut.ie_inst_o, dut.safety_check_en,
                    dut.ie_reg1_tag_o, dut.ie_reg2_tag_o, dut.tcu_illegal_op,
                    dut.u_ex.boundary_check_fail, dut.u_ex.jump_addr_o[11:0], we, address,
                    dut.u_csr_reg.mcause, dut.u_regs.ext_tags[19], dut.u_regs.ext_tags[15],
                    dut.u_regs.ext_tags[16]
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
        $readmemh("sehtag_probe_v5_tcu_flow.hex", rom);
        sram[MB_BASE + 30] = 32'hCAFEBABE; // dirty complete slot

        if (mode == 2) begin
            force dut.u_ex.csr_mtvec_i = 32'h00000000;
        end

        repeat (5) @(negedge clk);
        rst = 1;
        repeat (1600) @(negedge clk);

        for (i = 0; i < MB_WORDS; i = i + 1) $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        for (i = 0; i < 6; i = i + 1) $display("OBJ_SRAM[%0d]=0x%08x", i, sram[IDX_OBJ0 + i]);
        $display("FINAL_TAG_S3=0x%01x", dut.u_regs.ext_tags[19]);
        $display("FINAL_TAG_A6=0x%01x", dut.u_regs.ext_tags[16]);
        $display("FINAL_TAG_A7=0x%01x", dut.u_regs.ext_tags[17]);
        $display("FINAL_MTVEC=0x%08x", dut.u_csr_reg.mtvec);
        $display("FINAL_SAFETY_EN=%0d", dut.safety_check_en);
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);
        $display("TOTAL_SRAM_WRITES=%0d", total_sram_writes);

        // Header
        check_word(0,  32'h56355443, "magic");
        check_word(1,  32'h00000000, "entry");
        check_word(2,  32'd9,        "stage_reached");
        check_word(3,  32'h00000000, "mtvec_orig");

        // T1: Untagged LW read-deny
        check_word(4,  32'd1,        "t1_trap_cnt");
        check_word(5,  32'd5,        "t1_mcause");
        check_word(6,  32'hCAFE1111, "t1_rd_after");

        // T2a: ptr + ptr illegal
        check_word(7,  32'd1,        "t2a_trap_cnt");
        check_word(8,  32'd5,        "t2a_mcause");
        check_word(9,  32'hCAFE2222, "t2a_rd_after");

        // T2b: ptr - ptr LEGAL positive control
        check_word(10, 32'd0,        "t2b_trap_cnt");
        check_word(11, 32'd0,        "t2b_mcause");
        check_word(12, 32'h00000004, "t2b_rd_after");

        // T2c: ptr * int illegal
        check_word(13, 32'd1,        "t2c_trap_cnt");
        check_word(14, 32'd5,        "t2c_mcause");
        check_word(15, 32'hCAFE3333, "t2c_rd_after");

        // T3a: SETRUST untrusted T=0 -> trusted T=1 deny (zero-commit)
        check_word(16, 32'd1,        "t3a_trap_cnt");
        check_word(17, 32'd5,        "t3a_mcause");
        check_word(18, 32'h11112222, "t3a_mem_after");

        // T3b: SETRUST trusted T=1 -> trusted T=1 allow positive control
        check_word(19, 32'd0,        "t3b_trap_cnt");
        check_word(20, 32'd0,        "t3b_mcause");
        check_word(21, 32'h55667788, "t3b_mem_after");

        // T4a: SETSL high SL=2 -> low SL=0 deny (zero-commit)
        check_word(22, 32'd1,        "t4a_trap_cnt");
        check_word(23, 32'd5,        "t4a_mcause");
        check_word(24, 32'h33334444, "t4a_mem_after");

        // T4b: SETSL low SL=0 -> low SL=0 allow positive control
        check_word(25, 32'd0,        "t4b_trap_cnt");
        check_word(26, 32'd0,        "t4b_mcause");
        check_word(27, 32'h778899AA, "t4b_mem_after");

        // Footer
        if (mode == 1) begin
            check_word(28, 32'd5, "total_mtvec_cnt_m1");
            check_word(29, 32'd0, "total_vec004_cnt_m1");
        end else begin
            check_word(28, 32'd0, "total_mtvec_cnt_m2");
            check_word(29, 32'd5, "total_vec004_cnt_m2");
        end
        check_word(30, 32'd1, "complete");

        // Direct SRAM & CSR & park checks
        if (sram[IDX_OBJ0 + 0] !== 32'hA5A55A5A ||
            sram[IDX_OBJ0 + 1] !== 32'h11112222 ||
            sram[IDX_OBJ0 + 2] !== 32'h55667788 ||
            sram[IDX_OBJ0 + 3] !== 32'h33334444 ||
            sram[IDX_OBJ0 + 4] !== 32'h778899AA)
            $fatal(1, "FAIL OBJ_SRAM mismatch");
        if (dut.u_csr_reg.mtvec !== 32'h00000000 || dut.safety_check_en !== 1'b0)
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

        $display("PASS: V5_TCU_FLOW mode=%0d (all 8 controls + ra==0x1F4)", mode);
        $finish;
    end
endmodule
