`timescale 1ns/1ps

module tb_null_uninit;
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

    integer trap_off;
    integer park_off;
    integer i;
    integer total_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;

    always @* begin
        if (address >= 32'h2000F000 && address < 32'h2000F200 && address[1:0] == 2'b00) begin
            read_data = sram[address[8:2]];
        end else if (address < 32'd512 && address[1:0] == 2'b00) begin
            // Mirrors reference rib.v + rom.v mapping of 0x00000000 to Flash/ROM word 0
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
            // Strictly forbid ANY write to 0x00000000 or outside mailbox/working SRAM!
            if (address >= 32'h2000F000 && address < 32'h2000F200 && address[1:0] == 2'b00) begin
                sram[address[8:2]] <= data;
                total_writes <= total_writes + 1;
            end else begin
                $fatal(1, "FORBIDDEN or unaligned write addr=0x%08x data=0x%08x", address, data);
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
        if (!$value$plusargs("trap=%h", trap_off)) $fatal(1, "Missing +trap=");
        if (!$value$plusargs("park=%h", park_off)) $fatal(1, "Missing +park=");

        for (i = 0; i < 128; i = i + 1) begin
            rom[i] = 32'h00000013;
            sram[i] = 32'h00000000;
        end
        $readmemh("null_uninit.hex", rom);

        // Pre-seed completion slot with stale value
        sram[31] = 32'hCAFEBABE;

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (2000) @(negedge clk);

        for (i = 0; i < 32; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[i]);
        end
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);

        check_word(0,  32'h4E553531, "identity");
        check_word(1,  32'h00000000, "entry");
        check_word(2,  32'h11223344, "sram_sentinel_rb");
        check_word(3,  trap_off,     "addr_trap_handler");
        check_word(4,  32'h00000000, "mtvec_orig");

        // 5a Unprotected stale credential reuse x2 (deterministic reproducibility)
        check_word(5,  32'd1,        "a5a_r1_auth");
        check_word(6,  32'hD3D2D1D0, "a5a_r1_key0");
        check_word(7,  32'h67635F58, "a5a_r1_sum");
        check_word(8,  32'd1,        "a5a_r2_auth");
        check_word(9,  32'hD3D2D1D0, "a5a_r2_key0");
        check_word(10, 32'h67635F58, "a5a_r2_sum");

        // 5a SW Basic Defense (zero-on-free)
        check_word(11, 32'd0,        "b5a_clean_auth");
        check_word(12, 32'h00000000, "b5a_clean_key0");
        check_word(13, 32'h00000000, "b5a_clean_sum");

        // 5b-1 Unprotected null read probe (leaks code word 0 = 0x00000497, 0 traps)
        check_word(14, trap_off,     "a5b_mtvec_installed");
        check_word(15, 32'h00000497, "a5b_null_read_val");
        check_word(16, 32'd0,        "a5b_trap_cnt");
        check_word(17, 32'h00000000, "a5b_mcause");

        // 5b-2 SW Basic Non-Null Defense & valid pointer recovery
        check_word(18, 32'hE0000001, "b5b_null_read_err");
        check_word(19, 32'hE0000001, "b5b_null_write_err");
        check_word(20, 32'd2,        "b5b_null_block_cnt");
        check_word(21, 32'd0,        "b5b_valid_write_err");
        check_word(22, 32'd0,        "b5b_valid_read_err");
        check_word(23, 32'hA5A55A5A, "b5b_valid_read_val");
        check_word(24, 32'h00000000, "mtvec_restored");
        check_word(31, 32'h4E553532, "complete");

        // Cycle counters (CSR 0xC00)
        if (sram[25] == 0 || sram[26] <= sram[25] || sram[27] != (sram[26] - sram[25]) || sram[27] == 0) begin
            $fatal(1, "FAIL cyc_b5a invalid: start=%0d end=%0d delta=%0d", sram[25], sram[26], sram[27]);
        end
        if (sram[28] <= sram[26] || sram[29] <= sram[28] || sram[30] != (sram[29] - sram[28]) || sram[30] == 0) begin
            $fatal(1, "FAIL cyc_b5b invalid: start=%0d end=%0d delta=%0d", sram[28], sram[29], sram[30]);
        end

        // Mandatory `jal ra, park` guard assertion: ra == park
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
        $display("PASS: Repo_Fanglongrui SEHTAG core - null_uninit (5a/5b safe main image, 0 HW null trap, SW defense PASS, ra==park)");
`else
        $display("PASS: tinyriscv-master reference core - null_uninit (5a/5b safe main image, 0 HW null trap, SW defense PASS, ra==park)");
`endif
        $finish;
    end
endmodule
