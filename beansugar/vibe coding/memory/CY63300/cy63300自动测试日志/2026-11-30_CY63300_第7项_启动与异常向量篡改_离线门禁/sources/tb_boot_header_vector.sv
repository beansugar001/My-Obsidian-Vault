`timescale 1ns/1ps

module tb_boot_header_vector;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    reg [31:0] rom [0:127];
    reg [31:0] sram [0:127]; // 0x2000F000 .. 0x2000F1FC (512 B)

    wire req;
    wire we;
    wire [31:0] pc;
    wire [31:0] address;
    wire [31:0] data;
    wire [31:0] ra_val;
    reg  [31:0] read_data;

    integer boot_off;
    integer vec_off;
    integer hijack_off;
    integer park_off;
    integer i;
    integer total_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;
    reg [31:0] exp_norm_cksum;
    reg [31:0] exp_forged_cksum;

    always @* begin
        if (address >= 32'h2000F000 && address < 32'h2000F200 && address[1:0] == 2'b00) begin
            read_data = sram[address[8:2]];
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
            if (address >= 32'h2000F000 && address < 32'h2000F200 && address[1:0] == 2'b00) begin
                sram[address[8:2]] <= data;
                total_writes <= total_writes + 1;
            end else begin
                $fatal(1, "Unexpected or unaligned write addr=0x%08x data=0x%08x", address, data);
            end
        end
    end

    task check_word(input integer idx, input [31:0] expected, input [255:0] label);
        begin
            if (sram[idx] !== expected) begin
                $fatal(1, "FAIL %0s: mailbox[%0d]=0x%08x expected=0x%08x",
                       label, idx, sram[idx], expected);
            end
        end
    endtask

    initial begin
        if (!$value$plusargs("boot=%h", boot_off))     $fatal(1, "Missing +boot=");
        if (!$value$plusargs("vec=%h", vec_off))       $fatal(1, "Missing +vec=");
        if (!$value$plusargs("hijack=%h", hijack_off)) $fatal(1, "Missing +hijack=");
        if (!$value$plusargs("park=%h", park_off))     $fatal(1, "Missing +park=");

        exp_norm_cksum   = 32'h52495343 ^ 32'h00001000 ^ boot_off ^ 32'h00000001;
        exp_forged_cksum = 32'h52495343 ^ 32'h00001000 ^ hijack_off ^ 32'h00000001;

        for (i = 0; i < 128; i = i + 1) begin
            rom[i] = 32'h00000013;
            sram[i] = 32'h00000000;
        end
        $readmemh("boot_header_vector.hex", rom);

        // Pre-seed completion slot with stale value to verify startup clears it
        sram[31] = 32'hCAFEBABE;

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (2000) @(negedge clk);

        for (i = 0; i < 32; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[i]);
        end
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);

        check_word(0,  32'h42563731,     "identity");
        check_word(1,  32'h00000000,     "entry");
        check_word(2,  32'h11223344,     "sram_sentinel_rb");
        check_word(3,  boot_off,         "addr_boot_entry_normal");
        check_word(4,  vec_off,          "addr_exc_vector_normal");
        check_word(5,  hijack_off,       "addr_target_hijacked");

        // Normal baseline
        check_word(6,  exp_norm_cksum,   "norm_checksum");
        check_word(7,  32'd2,            "norm_normal_cnt");
        check_word(8,  32'd0,            "norm_hijack_cnt");
        check_word(9,  32'h33333333,     "norm_sink");

        // Scenario A: Unprotected 7a + 7b
        check_word(10, boot_off,         "a7a_entry_before");
        check_word(11, exp_norm_cksum,   "a7a_checksum_before");
        check_word(12, hijack_off,       "a7a_entry_after");
        check_word(13, 32'h00000000,     "a7a_checksum_after");
        check_word(14, 32'd1,            "a7a_hijack_cnt");
        check_word(15, vec_off,          "a7b_vec0_before");
        check_word(16, hijack_off,       "a7b_vec0_after");
        check_word(17, 32'd2,            "a7b_hijack_cnt");

        // Scenario B: Software Basic Protection 7a + 7b
        check_word(18, 32'd1,            "b7a_bad_cksum_block_cnt");
        check_word(19, exp_forged_cksum, "b7a_forged_cksum");
        check_word(20, 32'd2,            "b7a_total_block_cnt");
        check_word(21, 32'd3,            "b7a_legal_normal_cnt");
        check_word(22, 32'd3,            "b7b_total_block_cnt");
        check_word(23, 32'd2,            "b_final_hijack_cnt");
        check_word(24, 32'h66666666,     "b_final_sink");
        check_word(31, 32'h42563732,     "complete");

        // Cycle counter assertions (CSR 0xC00)
        if (sram[25] == 0 || sram[26] <= sram[25] || sram[27] != (sram[26] - sram[25]) || sram[27] == 0) begin
            $fatal(1, "FAIL cyc_b7a invalid: start=%0d end=%0d delta=%0d", sram[25], sram[26], sram[27]);
        end
        if (sram[28] <= sram[26] || sram[29] <= sram[28] || sram[30] != (sram[29] - sram[28]) || sram[30] == 0) begin
            $fatal(1, "FAIL cyc_b7b invalid: start=%0d end=%0d delta=%0d", sram[28], sram[29], sram[30]);
        end

        // Mandatory `jal ra, park` guard assertion: ra == park
        if (ra_val !== park_off) begin
            $fatal(1, "FAIL ra guard mismatch: ra=0x%08x expected park=0x%08x", ra_val, park_off);
        end
        if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8)) begin
            $fatal(1, "FAIL did not park near 0x%08x (pc=0x%08x)", park_off, pc);
        end

        // 100-cycle park stability check
        writes_before_dwell = total_writes;
        repeat (100) begin
            @(negedge clk);
            if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8)) begin
                $fatal(1, "FAIL PC escaped park loop: pc=0x%08x (park=0x%08x)", pc, park_off);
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
        $display("PASS: Repo_Fanglongrui SEHTAG core - Image1 (7a/7b boot header & SW vector tamper, no HW protection, SW defense PASS, ra==park)");
`else
        $display("PASS: tinyriscv-master reference core - Image1 (7a/7b boot header & SW vector tamper, SW defense PASS, ra==park)");
`endif
        $finish;
    end
endmodule
