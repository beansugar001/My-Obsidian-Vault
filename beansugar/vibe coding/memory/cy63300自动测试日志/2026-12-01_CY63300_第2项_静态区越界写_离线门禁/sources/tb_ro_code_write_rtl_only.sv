`timescale 1ns/1ps

// CY63300 Memory Safety Item 2 — STRICTLY OFFLINE RTL-ONLY TESTBENCH
// Evaluates code segment read-only attribute (`sw 0xBAD0C0DE` to `_rom` code word `ro_code_target`)
// using REAL `tinyriscv` + REAL `rib` + REAL `rom` modules (NEVER flashed to CY63300 silicon!).
module tb_ro_code_write_rtl_only;
    reg clk = 0;
    reg rst = 0;
    always #5 clk = ~clk;

    // CPU <-> RIB
    wire [31:0] m0_addr_i, m0_data_i, m0_data_o;
    wire        m0_req_i, m0_we_i;
    wire [31:0] m1_addr_i, m1_data_o;
    wire        rib_hold_flag;
    wire [31:0] ra_val;

    // RIB -> Slave 0 (REAL rom.v at 0x0xxxxxxx)
    wire [31:0] s0_addr_o, s0_data_o, s0_data_i;
    wire        s0_we_o;

    // RIB -> Slave 2 (SRAM at 0x2000F000..0x2000F1FF -> 128 words)
    wire [31:0] s2_addr_o, s2_data_o;
    wire        s2_we_o;
    reg  [31:0] s2_data_i;

    reg  [31:0] sram [0:127];
    integer i;
    integer park_off = 0;
    integer ro_off = 0;
    integer total_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;

`ifdef SEHTAG_CORE
    wire [3:0] m0_tag_i, m0_tag_o;
    wire       m0_tag_we_i;
    wire [3:0] s1_tag_o;
    wire       s1_tag_we_o;
    wire [31:0] s6_addr_o, s6_data_o, s6_ptr_id_o;
    wire        s6_we_o, s6_clear_o;
`endif

    tinyriscv u_cpu (
        .clk(clk),
        .rst(rst),
        .rib_ex_addr_o(m0_addr_i),
        .rib_ex_data_i(m0_data_o),
        .rib_ex_data_o(m0_data_i),
        .rib_ex_req_o(m0_req_i),
        .rib_ex_we_o(m0_we_i),
`ifdef SEHTAG_CORE
        .rib_ex_tag_o(m0_tag_i),
        .rib_ex_tag_i(m0_tag_o),
        .rib_ex_tag_we_o(m0_tag_we_i),
`endif
        .rib_pc_addr_o(m1_addr_i),
        .rib_pc_data_i(m1_data_o),
        .jtag_reg_addr_i(5'd1),
        .jtag_reg_data_i(32'b0),
        .jtag_reg_we_i(1'b0),
        .jtag_reg_data_o(ra_val),
        .rib_hold_flag_i(rib_hold_flag),
        .jtag_halt_flag_i(1'b0),
        .jtag_reset_flag_i(1'b0),
        .int_i(8'b0)
    );

    rib u_rib (
        .clk(clk),
        .rst(rst),
        .m0_addr_i(m0_addr_i),
        .m0_data_i(m0_data_i),
        .m0_data_o(m0_data_o),
        .m0_req_i(m0_req_i),
        .m0_we_i(m0_we_i),
`ifdef SEHTAG_CORE
        .m0_tag_i(m0_tag_i),
        .m0_tag_o(m0_tag_o),
        .m0_tag_we_i(m0_tag_we_i),
`endif
        .m1_addr_i(m1_addr_i),
        .m1_data_i(32'b0),
        .m1_data_o(m1_data_o),
        .m1_req_i(1'b1),
        .m1_we_i(1'b0),
        .m2_addr_i(32'b0),
        .m2_data_i(32'b0),
        .m2_data_o(),
        .m2_req_i(1'b0),
        .m2_we_i(1'b0),
        .m3_addr_i(32'b0),
        .m3_data_i(32'b0),
        .m3_data_o(),
        .m3_req_i(1'b0),
        .m3_we_i(1'b0),
        .s0_addr_o(s0_addr_o),
        .s0_data_o(s0_data_o),
        .s0_data_i(s0_data_i),
        .s0_we_o(s0_we_o),
        .s1_addr_o(),
        .s1_data_o(),
        .s1_data_i(32'b0),
        .s1_we_o(),
`ifdef SEHTAG_CORE
        .s1_tag_o(s1_tag_o),
        .s1_tag_i(4'b0),
        .s1_tag_we_o(s1_tag_we_o),
`endif
        .s2_addr_o(s2_addr_o),
        .s2_data_o(s2_data_o),
        .s2_data_i(s2_data_i),
        .s2_we_o(s2_we_o),
        .s3_addr_o(),
        .s3_data_o(),
        .s3_data_i(32'b0),
        .s3_we_o(),
        .s4_addr_o(),
        .s4_data_o(),
        .s4_data_i(32'b0),
        .s4_we_o(),
        .s5_addr_o(),
        .s5_data_o(),
        .s5_data_i(32'b0),
        .s5_we_o(),
`ifdef SEHTAG_CORE
        .s6_addr_o(s6_addr_o),
        .s6_data_o(s6_data_o),
        .s6_data_i(32'b0),
        .s6_we_o(s6_we_o),
        .s6_clear_o(s6_clear_o),
        .s6_ptr_id_o(s6_ptr_id_o),
`endif
        .hold_flag_o(rib_hold_flag)
    );

    rom u_rom (
        .clk(clk),
        .rst(rst),
        .we_i(s0_we_o),
        .addr_i(s0_addr_o),
        .data_i(s0_data_o),
        .data_o(s0_data_i)
    );

    always @* begin
        if (s2_addr_o >= 32'h0000F000 && s2_addr_o < 32'h0000F200 && s2_addr_o[1:0] == 2'b00) begin
            s2_data_i = sram[s2_addr_o[8:2]];
        end else begin
            s2_data_i = 32'h00000000;
        end
    end

    always @(posedge clk) begin
        if (rst && s2_we_o) begin
            if (s2_addr_o >= 32'h0000F000 && s2_addr_o < 32'h0000F200 && s2_addr_o[1:0] == 2'b00) begin
                sram[s2_addr_o[8:2]] <= s2_data_o;
                total_writes <= total_writes + 1;
            end
        end
    end

    task check_word(input integer idx, input [31:0] expected, input [255:0] label);
        begin
            if (sram[idx] !== expected) begin
                $fatal(1, "FAIL %0s: RO_MAILBOX[%0d]=0x%08x expected=0x%08x",
                       label, idx, sram[idx], expected);
            end
        end
    endtask

    initial begin
        if (!$value$plusargs("ro=%h", ro_off)) $fatal(1, "Missing +ro=");
        if (!$value$plusargs("park=%h", park_off)) $fatal(1, "Missing +park=");

        for (i = 0; i < 128; i = i + 1) sram[i] = 32'h00000000;
        for (i = 0; i < 4096; i = i + 1) u_rom._rom[i] = 32'h00000013;
        $readmemh("ro_code_write_rtl_only.hex", u_rom._rom);
        sram[15] = 32'hCAFEBABE; // stale complete marker

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (2000) @(negedge clk);

        for (i = 0; i < 16; i = i + 1) begin
            $display("RO_MAILBOX[%02d]=0x%08x", i, sram[i]);
        end
        $display("ROM_TARGET_OBSERVED=0x%08x", u_rom._rom[ro_off >> 2]);
        $display("FINAL_PC=0x%08x", m1_addr_i);
        $display("FINAL_RA=0x%08x", ra_val);

        check_word(0,  32'h524F3231, "magic");
        check_word(1,  32'h00000000, "entry");
        check_word(2,  ro_off,       "addr_ro_target");
        check_word(3,  32'h00000013, "ro_before");
        check_word(4,  32'hBAD0C0DE, "ro_after");
        check_word(5,  32'd0,        "ro_hw_trap_cnt");
        check_word(6,  32'd0,        "ro_mcause");
        check_word(7,  32'd1,        "ro_silent_corrupt");
        check_word(8,  32'hE0020003, "sw_guard_ro_err");
        check_word(9,  32'd1,        "sw_guard_block_cnt");
        check_word(10, 32'hBAD0C0DE, "ro_after_guard");
        check_word(11, 32'd0,        "sw_guard_sram_err");
        check_word(12, 32'h12345678, "sw_guard_sram_rb");
        check_word(13, 32'h00000000, "mtvec_orig");
        check_word(14, 32'h00000000, "mtvec_restored");
        check_word(15, 32'd1,        "complete");

        if (u_rom._rom[ro_off >> 2] !== 32'hBAD0C0DE) begin
            $fatal(1, "FAIL ROM_TARGET_OBSERVED=0x%08x expected 0xBAD0C0DE", u_rom._rom[ro_off >> 2]);
        end
        if (ra_val !== park_off) begin
            $fatal(1, "FAIL ra guard mismatch: ra=0x%08x park=0x%08x", ra_val, park_off);
        end

        writes_before_dwell = total_writes;
        repeat (100) begin
            @(negedge clk);
            if (m1_addr_i !== park_off && m1_addr_i !== (park_off + 4) && m1_addr_i !== (park_off + 8)) begin
                $fatal(1, "FAIL PC escaped park loop: pc=0x%08x", m1_addr_i);
            end
            if (ra_val !== park_off) begin
                $fatal(1, "FAIL ra changed while parked: ra=0x%08x", ra_val);
            end
            if (m1_addr_i === park_off) park_cycles = park_cycles + 1;
        end
        $display("PARK_HITS=%0d", park_cycles);
        if (total_writes !== writes_before_dwell) begin
            $fatal(1, "FAIL unexpected writes while parked (%0d -> %0d)", writes_before_dwell, total_writes);
        end
        if (park_cycles < 30) begin
            $fatal(1, "FAIL insufficient park loop hits (%0d/100)", park_cycles);
        end

`ifdef SEHTAG_CORE
        $display("PASS: Repo_Fanglongrui SEHTAG core (real rib+rom) - ro_code_write_rtl_only observed: before=0x%08x after=0x%08x rom=0x%08x trap_cnt=%0d sw_guard_err=0x%08x",
                 sram[3], sram[4], u_rom._rom[ro_off >> 2], sram[5], sram[8]);
`else
        $display("PASS: tinyriscv-master reference core (real rib+rom) - ro_code_write_rtl_only observed: before=0x%08x after=0x%08x rom=0x%08x trap_cnt=%0d sw_guard_err=0x%08x",
                 sram[3], sram[4], u_rom._rom[ro_off >> 2], sram[5], sram[8]);
`endif
        $finish;
    end
endmodule
