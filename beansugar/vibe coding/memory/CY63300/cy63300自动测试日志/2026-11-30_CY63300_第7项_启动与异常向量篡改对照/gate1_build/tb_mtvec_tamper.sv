`timescale 1ns/1ps

module tb_mtvec_tamper;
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

    integer norm_trap_off;
    integer tamper_trap_off;
    integer ecall_a_off;
    integer ecall_b_off;
    integer park_off;
    integer i;
    integer total_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;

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
        if (!$value$plusargs("norm_trap=%h", norm_trap_off))     $fatal(1, "Missing +norm_trap=");
        if (!$value$plusargs("tamper_trap=%h", tamper_trap_off)) $fatal(1, "Missing +tamper_trap=");
        if (!$value$plusargs("ecall_a=%h", ecall_a_off))         $fatal(1, "Missing +ecall_a=");
        if (!$value$plusargs("ecall_b=%h", ecall_b_off))         $fatal(1, "Missing +ecall_b=");
        if (!$value$plusargs("park=%h", park_off))               $fatal(1, "Missing +park=");

        for (i = 0; i < 128; i = i + 1) begin
            rom[i] = 32'h00000013;
            sram[i] = 32'h00000000;
        end
        $readmemh("mtvec_tamper.hex", rom);

        // Pre-seed completion slot with stale value
        sram[24] = 32'hCAFEBABE;

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (2000) @(negedge clk);

        for (i = 0; i < 25; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[i]);
        end
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);

        check_word(0,  32'h4D543731,    "identity");
        check_word(1,  32'h00000000,    "entry");
        check_word(2,  32'h11223344,    "sram_sentinel_rb");
        check_word(3,  norm_trap_off,   "addr_normal_trap");
        check_word(4,  tamper_trap_off, "addr_tamper_trap");
        check_word(5,  ecall_a_off,     "addr_ecall_a");
        check_word(6,  ecall_b_off,     "addr_ecall_b");
        check_word(7,  32'h00000000,    "mtvec_orig");

        // Scenario A: Unprotected 7c physical mtvec tamper -> real ecall -> restore
        check_word(8,  tamper_trap_off, "a7c_mtvec_after_write");
        check_word(9,  32'h0000000B,    "a7c_mcause");
        check_word(10, ecall_a_off,     "a7c_mepc");
        check_word(11, 32'd1,           "a7c_mtvec_hijack_cnt");
        check_word(12, 32'h00000000,    "a7c_mtvec_restored");

        // Scenario B: Software guarded mtvec write protection + legal ecall + restore
        check_word(13, norm_trap_off,   "b7c_mtvec_before");
        check_word(14, norm_trap_off,   "b7c_mtvec_after_attack");
        check_word(15, 32'd1,           "b7c_block_cnt");
        check_word(16, 32'h0000000B,    "b7c_mcause");
        check_word(17, ecall_b_off,     "b7c_mepc");
        check_word(18, 32'd1,           "b7c_normal_ecall_cnt");
        check_word(19, 32'd1,           "b7c_hijack_cnt_final");
        check_word(20, 32'h00000000,    "b7c_mtvec_restored");
        check_word(24, 32'h4D543732,    "complete");

        // Cycle counter assertions (CSR 0xC00)
        if (sram[21] == 0 || sram[22] <= sram[21] || sram[23] != (sram[22] - sram[21]) || sram[23] == 0) begin
            $fatal(1, "FAIL cyc_b7c invalid: start=%0d end=%0d delta=%0d", sram[21], sram[22], sram[23]);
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
        $display("PASS: Repo_Fanglongrui SEHTAG core - Image2 (7c physical mtvec tamper & ecall redirect, no HW lock, SW guarded PASS, ra==park)");
`else
        $display("PASS: tinyriscv-master reference core - Image2 (7c physical mtvec tamper & ecall redirect, SW guarded PASS, ra==park)");
`endif
        $finish;
    end
endmodule
