`timescale 1ns/1ps

module tb_stack_overflow;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    // 512 B ROM (0x00000000..0x000001FC) + 128 KiB SRAM (0x20000000..0x2001FFFF)
    // Covers both mailbox @ 0x2000F000 (word 0x3C00) and real stack @ sp=0x2001FF00 (word 0x7FC0)
    reg [31:0] rom  [0:127];
    reg [31:0] sram [0:32767];
    localparam integer MB_BASE = 15360; // 0x0F000 >> 2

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
    integer t_norm_off = 0;
    integer t_hij_off = 0;
    integer t_hij_ret_off = 0;
    integer after_norm_off = 0;
    integer after_vuln_off = 0;
    integer i;
    integer total_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;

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
        if (!$value$plusargs("trap=%h", trap_off)) $fatal(1, "Missing +trap=");

        for (i = 0; i < 128; i = i + 1) rom[i] = 32'h00000013;
        for (i = 0; i < 32768; i = i + 1) sram[i] = 32'h00000000;

        if (mode == 1) begin
            if (!$value$plusargs("tnorm=%h", t_norm_off)) $fatal(1, "Missing +tnorm=");
            if (!$value$plusargs("thij=%h", t_hij_off)) $fatal(1, "Missing +thij=");
            $readmemh("stack_shadow_bounds.hex", rom);
        end else if (mode == 2) begin
            if (!$value$plusargs("thijret=%h", t_hij_ret_off)) $fatal(1, "Missing +thijret=");
            if (!$value$plusargs("afternorm=%h", after_norm_off)) $fatal(1, "Missing +afternorm=");
            if (!$value$plusargs("aftervuln=%h", after_vuln_off)) $fatal(1, "Missing +aftervuln=");
            $readmemh("stack_real_ra_canary.hex", rom);
        end else begin
            $fatal(1, "Invalid +mode=%0d", mode);
        end

        // Pre-seed completion slot with stale value
        sram[MB_BASE + 29] = 32'hCAFEBABE;

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (2500) @(negedge clk);

        for (i = 0; i < 30; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        end
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);

        if (mode == 1) begin
            check_word(0,  32'h53314131, "identity");
            check_word(1,  32'h00000000, "entry");
            check_word(2,  32'h11223344, "sram_sentinel_rb");
            check_word(3,  32'h11223344, "stack_sentinel_rb");
            check_word(4,  32'h2001FF00, "sp_init");
            check_word(5,  t_norm_off,   "addr_target_normal");
            check_word(6,  t_hij_off,    "addr_target_hijacked");
            check_word(7,  trap_off,     "addr_trap_handler");
            check_word(8,  32'h00000000, "mtvec_orig");
            check_word(9,  trap_off,     "mtvec_installed");
            check_word(10, 32'h13579BDF, "base_cookie");
            check_word(11, 32'h01020304, "base_sink");
            check_word(12, 32'd1,        "base_normal_cnt");
            check_word(13, 32'd0,        "base_hijack_cnt");
            check_word(14, t_norm_off,   "a1a_ra_before");
            check_word(15, t_hij_off,    "a1a_ra_after");
            check_word(16, 32'hDEADBEEF, "a1a_cookie_after");
            check_word(17, 32'd1,        "a1a_hijack_cnt");
            check_word(18, t_norm_off,   "b1a_ra_after");
            check_word(19, 32'h13579BDF, "b1a_cookie_after");
            check_word(20, 32'd1,        "b1a_block_cnt");
            check_word(21, 32'd2,        "b1a_normal_cnt");
            check_word(22, 32'd1,        "b1a_hijack_cnt");
            check_word(23, 32'h2001FF00, "sp_final");
            check_word(24, 32'd0,        "hw_trap_cnt");
            check_word(25, 32'h00000000, "mtvec_restored");
            check_word(29, 32'h53314132, "complete");
        end else begin
            check_word(0,  32'h53314231, "identity");
            check_word(1,  32'h00000000, "entry");
            check_word(2,  32'h11223344, "sram_sentinel_rb");
            check_word(3,  32'h11223344, "stack_sentinel_rb");
            check_word(4,  32'h2001FF00, "sp_init");
            check_word(5,  t_hij_ret_off,"addr_target_hijacked_ret");
            check_word(6,  trap_off,     "addr_trap_handler");
            check_word(7,  32'h00000000, "mtvec_orig");
            check_word(8,  trap_off,     "mtvec_installed");
            check_word(9,  after_norm_off,"base_ra_before");
            check_word(10, after_norm_off,"base_ra_after");
            check_word(11, 32'h13579BDF, "base_cookie_after");
            check_word(12, 32'd1,        "base_normal_ret_cnt");
            check_word(13, after_vuln_off,"a1b_ra_before");
            check_word(14, t_hij_ret_off,"a1b_ra_after");
            check_word(15, 32'hDEADBEEF, "a1b_cookie_after");
            check_word(16, 32'd1,        "a1b_real_ra_hijack_cnt");
            check_word(17, 32'h2001FF00, "a1b_sp_after");
            check_word(18, t_hij_ret_off,"b1b_ra_tampered");
            check_word(19, 32'hDEADBEEF, "b1b_cookie_tampered");
            check_word(20, 32'd3,        "b1b_detect_flags");
            check_word(21, 32'd1,        "b1b_block_cnt");
            check_word(22, 32'd1,        "b1b_hijack_cnt");
            check_word(23, 32'h2001FF00, "sp_final");
            check_word(24, 32'd0,        "hw_trap_cnt");
            check_word(25, 32'h00000000, "mtvec_restored");
            check_word(29, 32'h53314232, "complete");
        end

        // Cycle counter assertions (CSR 0xC00)
        if (sram[MB_BASE + 26] == 0 ||
            sram[MB_BASE + 27] <= sram[MB_BASE + 26] ||
            sram[MB_BASE + 28] != (sram[MB_BASE + 27] - sram[MB_BASE + 26]) ||
            sram[MB_BASE + 28] == 0) begin
            $fatal(1, "FAIL cycle counter invalid: start=%0d end=%0d delta=%0d",
                   sram[MB_BASE + 26], sram[MB_BASE + 27], sram[MB_BASE + 28]);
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
        $display("PASS: Repo_Fanglongrui SEHTAG core - mode=%0d (0 HW stack trap, SW defense PASS, ra==park)", mode);
`else
        $display("PASS: tinyriscv-master reference core - mode=%0d (0 HW stack trap, SW defense PASS, ra==park)", mode);
`endif
        $finish;
    end
endmodule
