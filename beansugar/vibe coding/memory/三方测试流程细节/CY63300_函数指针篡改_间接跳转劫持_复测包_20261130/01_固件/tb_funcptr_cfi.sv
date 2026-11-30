`timescale 1ns/1ps

module tb_funcptr_cfi;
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
    reg  [31:0] read_data;

    integer ping_off;
    integer status_off;
    integer hijack_off;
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
        .jtag_reg_addr_i(5'b0),
        .jtag_reg_data_i(32'b0),
        .jtag_reg_we_i(1'b0),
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
        if (!$value$plusargs("ping=%h", ping_off))     $fatal(1, "Missing +ping=");
        if (!$value$plusargs("status=%h", status_off)) $fatal(1, "Missing +status=");
        if (!$value$plusargs("hijack=%h", hijack_off)) $fatal(1, "Missing +hijack=");
        if (!$value$plusargs("park=%h", park_off))     $fatal(1, "Missing +park=");

        for (i = 0; i < 128; i = i + 1) begin
            rom[i] = 32'h00000013;
            sram[i] = 32'h00000000;
        end
        $readmemh("firmware.hex", rom);

        // Pre-seed completion slot with stale value to verify startup clears it first
        sram[32] = 32'hCAFEBABE;

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (2000) @(negedge clk);

        for (i = 0; i < 33; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[i]);
        end
        $display("FINAL_PC=0x%08x", pc);

        // Strict field-by-field assertions
        check_word(0,  32'h46504331, "identity");
        check_word(1,  32'h00000000, "entry");
        check_word(2,  32'h11223344, "sram_sentinel_rb");
        check_word(3,  ping_off,     "addr_cmd_ping");
        check_word(4,  status_off,   "addr_cmd_status");
        check_word(5,  hijack_off,   "addr_target_hijacked");

        // Normal call positive control
        check_word(6,  32'd2,        "norm_normal_cnt");
        check_word(7,  32'd0,        "norm_hijack_cnt");
        check_word(8,  32'h77777777, "norm_sink");

        // Scenario A: Unprotected 6a + 6b
        check_word(9,  ping_off,     "a6a_handler_before");
        check_word(10, 32'h13579BDF, "a6a_guard_before");
        check_word(11, hijack_off,   "a6a_handler_after");
        check_word(12, 32'hDEADBEEF, "a6a_guard_after");
        check_word(13, 32'd1,        "a6a_hijack_cnt");
        check_word(14, hijack_off,   "a6b_loaded_target");
        check_word(15, 32'd2,        "a6b_hijack_cnt");

        // Scenario B: Software Basic CFI 6a + 6b
        check_word(16, ping_off,     "b6a_handler_before");
        check_word(17, 32'h13579BDF, "b6a_guard_before");
        check_word(18, 32'd1,        "b6a_len_block_cnt");
        check_word(19, ping_off,     "b6a_handler_after");
        check_word(20, 32'h13579BDF, "b6a_guard_after");
        check_word(21, 32'd2,        "b6a_cfi_block_cnt");
        check_word(22, 32'd3,        "b6a_normal_cnt");
        check_word(23, 32'd3,        "b6b_cfi_block_cnt");
        check_word(24, 32'd2,        "b_final_hijack_cnt");
        check_word(31, 32'h44444444, "b_final_sink");
        check_word(32, 32'h46504332, "complete");

        // Cycle counter assertions (CSR 0xC00)
        if (sram[25] == 0 || sram[26] <= sram[25] || sram[27] != (sram[26] - sram[25]) || sram[27] == 0) begin
            $fatal(1, "FAIL cyc_b6a invalid: start=%0d end=%0d delta=%0d", sram[25], sram[26], sram[27]);
        end
        if (sram[28] <= sram[26] || sram[29] <= sram[28] || sram[30] != (sram[29] - sram[28]) || sram[30] == 0) begin
            $fatal(1, "FAIL cyc_b6b invalid: start=%0d end=%0d delta=%0d", sram[28], sram[29], sram[30]);
        end
        if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8)) begin
            $fatal(1, "FAIL did not park near 0x%08x (pc=0x%08x)", park_off, pc);
        end

        // Verify park stability in 3-stage pipeline (IF speculatively fetches park+4, park+8 before EX jump flush)
        writes_before_dwell = total_writes;
        repeat (100) begin
            @(negedge clk);
            if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8)) begin
                $fatal(1, "FAIL PC escaped park loop: pc=0x%08x (park=0x%08x)", pc, park_off);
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
        $display("PASS: Repo_Fanglongrui SEHTAG core - normal, unprotected 6a/6b hijack (no HW CFI on JALR), SW CFI 6a/6b block, cycle CSR 0xC00, park");
`else
        $display("PASS: tinyriscv-master reference core - normal, unprotected 6a/6b hijack, SW CFI 6a/6b block, cycle CSR 0xC00, park");
`endif
        $finish;
    end
endmodule
