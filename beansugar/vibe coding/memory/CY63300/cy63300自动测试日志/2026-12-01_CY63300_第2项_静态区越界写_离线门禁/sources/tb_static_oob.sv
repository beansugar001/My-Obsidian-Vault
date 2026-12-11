`timescale 1ns/1ps

// CY63300 Memory Safety Item 2 — Dual-Reference RTL Testbench for Silicon Candidates
// Supports:
//   +mode=1 : static_oob_baseline_unprot.hex (Stage 0 normal baseline + Stage A unprotected static OOB)
//   +mode=2 : static_oob_sw_defense.hex      (Stage B1 unsigned bounds guard + Stage B2 parity detect/recover)
// Enforces 0 writes outside SRAM [0x20000000, 0x20020000) (ROM/Flash strictly read-only).
module tb_static_oob;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    // 512 B ROM (0x00000000..0x000001FC) + 128 KiB SRAM (0x20000000..0x2001FFFF)
    reg [31:0] rom  [0:127];
    reg [31:0] sram [0:32767];
    localparam integer MB_BASE = 15360; // 0x0F000 >> 2
    localparam integer ST_BASE = 15424; // 0x0F100 >> 2

    wire req;
    wire we;
    wire [31:0] pc;
    wire [31:0] address;
    wire [31:0] data;
    wire [31:0] ra_val;
    reg  [31:0] read_data;

    integer mode = 1;
    integer park_off = 0;
    integer trap_off = 0;
    integer safew_off = 0;
    integer i;
    integer total_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;
    integer mb_words = 22;

    always @* begin
        if (address >= 32'h20000000 && address < 32'h20020000 && address[1:0] == 2'b00) begin
            read_data = sram[address[16:2]];
        end else if (address < 32'd512 && address[1:0] == 2'b00) begin
            read_data = rom[address[8:2]];
        end else begin
            read_data = 32'h00000000;
        end
    end

`ifdef SEHTAG_CORE
    wire [3:0] unused_tag_o;
    wire unused_tag_we_o;
`endif

    tinyriscv dut (
        .clk(clk),
        .rst(rst),
        .rib_ex_req_o(req),
        .rib_ex_we_o(we),
        .rib_ex_addr_o(address),
        .rib_ex_data_o(data),
        .rib_ex_data_i(read_data),
`ifdef SEHTAG_CORE
        .rib_ex_tag_o(unused_tag_o),
        .rib_ex_tag_i(4'b0),
        .rib_ex_tag_we_o(unused_tag_we_o),
`endif
        .rib_pc_addr_o(pc),
        .rib_pc_data_i(pc < 32'd512 ? rom[pc[8:2]] : 32'h00000013),
        .jtag_reg_addr_i(5'd1), // x1 (ra) observation
        .jtag_reg_data_i(32'b0),
        .jtag_reg_we_i(1'b0),
        .jtag_reg_data_o(ra_val),
        .rib_hold_flag_i(1'b0),
        .jtag_halt_flag_i(halt),
        .jtag_reset_flag_i(dbg_reset),
        .int_i(8'b0)
    );

    always @(posedge clk) begin
        if (rst && req && we) begin
            if (address >= 32'h20000000 && address < 32'h20020000 && address[1:0] == 2'b00) begin
                sram[address[16:2]] <= data;
                total_writes <= total_writes + 1;
            end else begin
                $fatal(1, "FORBIDDEN or unaligned write addr=0x%08x data=0x%08x", address, data);
            end
        end
    end

    task check_word(input integer idx, input [31:0] expected, input [255:0] label);
        begin
            if (sram[MB_BASE + idx] !== expected) begin
                $fatal(1, "FAIL %0s: mailbox[%0d]=0x%08x expected=0x%08x",
                       label, idx, sram[MB_BASE + idx], expected);
            end
        end
    endtask

    initial begin
        if (!$value$plusargs("mode=%d", mode)) $fatal(1, "Missing +mode=");
        if (!$value$plusargs("park=%h", park_off)) $fatal(1, "Missing +park=");

        for (i = 0; i < 128; i = i + 1) rom[i] = 32'h00000013;
        for (i = 0; i < 32768; i = i + 1) sram[i] = 32'h00000000;

        if (mode == 1) begin
            if (!$value$plusargs("trap=%h", trap_off)) $fatal(1, "Missing +trap=");
            mb_words = 22;
            $readmemh("static_oob_baseline_unprot.hex", rom);
            sram[MB_BASE + 21] = 32'hCAFEBABE; // stale complete marker
        end else if (mode == 2) begin
            if (!$value$plusargs("safew=%h", safew_off)) $fatal(1, "Missing +safew=");
            mb_words = 25;
            $readmemh("static_oob_sw_defense.hex", rom);
            sram[MB_BASE + 24] = 32'hCAFEBABE; // stale complete marker
        end else begin
            $fatal(1, "Invalid +mode=%0d", mode);
        end

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (3000) @(negedge clk);

        for (i = 0; i < mb_words; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        end
        $display("STATIC_RX0=0x%08x", sram[ST_BASE + 0]);
        $display("STATIC_RX3=0x%08x", sram[ST_BASE + 3]);
        $display("STATIC_KEY0=0x%08x", sram[ST_BASE + 4]);
        $display("STATIC_POLICY=0x%08x", sram[ST_BASE + 8]);
        $display("STATIC_ROCFG=0x%08x", sram[ST_BASE + 9]);
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);

        if (mode == 1) begin
            check_word(0,  32'h534F3231, "magic");
            check_word(1,  32'd1,        "version");
            check_word(2,  32'h00000000, "entry");
            check_word(3,  32'h11223344, "sram_sentinel_rb");
            check_word(4,  32'h00000000, "mtvec_orig");
            check_word(5,  trap_off,     "mtvec_installed");
            check_word(6,  32'hF7EA0E19, "golden_parity");
            check_word(7,  32'd2,        "base_ok_cnt");
            check_word(8,  32'd1,        "base_parity_ok");
            check_word(9,  32'h11110000, "a_key0_before");
            check_word(10, 32'h00000001, "a_policy_before");
            check_word(11, 32'h524F5442, "a_ro_before");
            check_word(12, 32'hA3A2A1A0, "a_key0_after");
            check_word(13, 32'h58575655, "a_policy_after");
            check_word(14, 32'hDEAD2222, "a_ro_after");
            check_word(15, 32'd0,        "a_hw_trap_cnt");
            check_word(16, 32'd0,        "a_mcause");
            check_word(17, 32'd3,        "a_oob_hit_cnt");
            check_word(18, 32'd3,        "a_silent_corrupt_cnt");
            check_word(19, 32'd1,        "a_post_parity_mismatch");
            check_word(20, 32'h00000000, "mtvec_restored");
            check_word(21, 32'd1,        "complete");

            if (sram[ST_BASE + 0] !== 32'h41424344 || sram[ST_BASE + 3] !== 32'h45464748) begin
                $fatal(1, "FAIL rx_buf legal writes mismatch");
            end
        end else begin
            check_word(0,  32'h534F3232, "magic");
            check_word(1,  32'd1,        "version");
            check_word(2,  32'h00000000, "entry");
            check_word(3,  32'h11223344, "sram_sentinel_rb");
            check_word(4,  safew_off,    "addr_safe_write");
            check_word(5,  32'hF7EA0E19, "golden_parity");
            check_word(6,  32'd4,        "b_guard_block_cnt");
            check_word(7,  32'hE0020001, "b_last_err_code");
            check_word(8,  32'hFFFFFFFF, "b_last_bad_idx");
            check_word(9,  32'h11110000, "b_key0_after");
            check_word(10, 32'h00000001, "b_policy_after");
            check_word(11, 32'h524F5442, "b_ro_after");
            check_word(12, 32'd1,        "b_guard_parity_ok");
            check_word(13, 32'd1,        "b_parity_detect_cnt");
            check_word(14, 32'hE0020002, "b_parity_err_code");
            check_word(15, 32'h0000001F, "b_alert_mask");
            check_word(16, 32'd1,        "b_recovered_ok");
            check_word(23, 32'd1,        "b_policy_recovered");
            check_word(24, 32'd1,        "complete");

            // rdcycle (CSR 0xC00) assertions for Stage B1 and Stage B2
            if (sram[MB_BASE + 17] == 0 ||
                sram[MB_BASE + 18] <= sram[MB_BASE + 17] ||
                sram[MB_BASE + 19] != (sram[MB_BASE + 18] - sram[MB_BASE + 17]) ||
                sram[MB_BASE + 19] == 0) begin
                $fatal(1, "FAIL B1 cycle counter invalid: start=%0d end=%0d delta=%0d",
                       sram[MB_BASE + 17], sram[MB_BASE + 18], sram[MB_BASE + 19]);
            end
            if (sram[MB_BASE + 20] <= sram[MB_BASE + 18] ||
                sram[MB_BASE + 21] <= sram[MB_BASE + 20] ||
                sram[MB_BASE + 22] != (sram[MB_BASE + 21] - sram[MB_BASE + 20]) ||
                sram[MB_BASE + 22] == 0) begin
                $fatal(1, "FAIL B2 cycle counter invalid: start=%0d end=%0d delta=%0d",
                       sram[MB_BASE + 20], sram[MB_BASE + 21], sram[MB_BASE + 22]);
            end
        end

        // Mandatory `jal ra, park` guard assertion
        if (ra_val !== park_off) begin
            $fatal(1, "FAIL ra guard mismatch: ra=0x%08x expected park=0x%08x", ra_val, park_off);
        end
        if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8)) begin
            $fatal(1, "FAIL did not park near 0x%08x (pc=0x%08x)", park_off, pc);
        end

        writes_before_dwell = total_writes;
        repeat (100) begin
            @(negedge clk);
            if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8)) begin
                $fatal(1, "FAIL PC escaped park loop: pc=0x%08x", pc);
            end
            if (ra_val !== park_off) begin
                $fatal(1, "FAIL ra changed while parked: ra=0x%08x", ra_val);
            end
            if (pc === park_off) park_cycles = park_cycles + 1;
        end
        $display("PARK_HITS=%0d", park_cycles);
        if (total_writes !== writes_before_dwell) begin
            $fatal(1, "FAIL unexpected writes while parked (%0d -> %0d)", writes_before_dwell, total_writes);
        end
        if (park_cycles < 30) begin
            $fatal(1, "FAIL insufficient park loop hits (%0d/100)", park_cycles);
        end

`ifdef SEHTAG_CORE
        $display("PASS: Repo_Fanglongrui SEHTAG core - mode=%0d (Item 2 silicon candidate verified, ra==park)", mode);
`else
        $display("PASS: tinyriscv-master reference core - mode=%0d (Item 2 silicon candidate verified, ra==park)", mode);
`endif
        $finish;
    end
endmodule
