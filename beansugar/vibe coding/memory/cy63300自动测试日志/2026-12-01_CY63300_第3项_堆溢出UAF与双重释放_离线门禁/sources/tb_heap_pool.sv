`timescale 1ns/1ps

// CY63300 Memory Safety Item 3 — Dual-Reference RTL Testbench (128 KiB SRAM, read-only 512 B ROM)
// Supports:
//   +mode=1 : heap_pool_unprot.hex            (Stage 0 + 3a OOB + 3b UAF + 3c DF + physical mtvec)
//   +mode=2 : heap_pool_sw_def_oob.hex        (Stage B1: 3a heap chunk overflow bounds guard + rdcycle)
//   +mode=3 : heap_pool_sw_def_lifecycle.hex  (Stage B2: 3b UAF gen guard + Stage B3: 3c DF state guard + rdcycle)
// Enforces 0 writes outside SRAM [0x20000000, 0x20020000) (ROM/Flash strictly read-only).
module tb_heap_pool;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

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
    integer tnorm_off = 0;
    integer thij_off = 0;
    integer sfree_off = 0;
    integer i;
    integer mb_words = 20;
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
        .jtag_reg_addr_i(5'd1),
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
            if (!$value$plusargs("tnorm=%h", tnorm_off)) $fatal(1, "Missing +tnorm=");
            if (!$value$plusargs("thij=%h", thij_off)) $fatal(1, "Missing +thij=");
            mb_words = 20;
            $readmemh("heap_pool_unprot.hex", rom);
            sram[MB_BASE + 19] = 32'hCAFEBABE;
        end else if (mode == 2) begin
            if (!$value$plusargs("tnorm=%h", tnorm_off)) $fatal(1, "Missing +tnorm=");
            if (!$value$plusargs("thij=%h", thij_off)) $fatal(1, "Missing +thij=");
            mb_words = 20;
            $readmemh("heap_pool_sw_def_oob.hex", rom);
            sram[MB_BASE + 19] = 32'hCAFEBABE;
        end else if (mode == 3) begin
            if (!$value$plusargs("sfree=%h", sfree_off)) $fatal(1, "Missing +sfree=");
            mb_words = 23;
            $readmemh("heap_pool_sw_def_lifecycle.hex", rom);
            sram[MB_BASE + 22] = 32'hCAFEBABE;
        end else begin
            $fatal(1, "Invalid +mode=%0d", mode);
        end

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (3000) @(negedge clk);

        for (i = 0; i < mb_words; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        end
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);

        if (mode == 1) begin
            check_word(0,  32'h48503331, "magic");
            check_word(1,  32'd1,        "version");
            check_word(2,  32'h00000000, "entry");
            check_word(3,  32'h11223344, "sram_sentinel_rb");
            check_word(4,  32'h00000000, "mtvec_orig");
            check_word(5,  trap_off,     "mtvec_installed");
            check_word(6,  32'd1,        "base_normal_cnt");
            check_word(7,  tnorm_off,    "a3a_cb_before");
            check_word(8,  32'hC0FFEE02, "a3a_tag_before");
            check_word(9,  thij_off,     "a3a_cb_after");
            check_word(10, 32'h35343332, "a3a_tag_after");
            check_word(11, 32'd1,        "a3a_hijack_cnt");
            check_word(12, 32'd1,        "a3b_uaf_same_chunk");
            check_word(13, 32'h99999999, "a3b_realloc_word0");
            check_word(14, 32'd1,        "a3c_df_alias");
            check_word(15, 32'd16,       "a3c_free_bytes_after_df");
            check_word(16, 32'd0,        "a_hw_trap_cnt");
            check_word(17, 32'd0,        "a_mcause");
            check_word(18, 32'h00000000, "mtvec_restored");
            check_word(19, 32'd1,        "complete");
        end else if (mode == 2) begin
            check_word(0,  32'h48503332, "magic");
            check_word(1,  32'd1,        "version");
            check_word(2,  32'h00000000, "entry");
            check_word(3,  32'h11223344, "sram_sentinel_rb");
            check_word(4,  tnorm_off,    "addr_target_normal");
            check_word(5,  thij_off,     "addr_target_hijacked");
            check_word(6,  32'd1,        "b_legal_ok_cnt");
            check_word(7,  32'h33323130, "b_legal_word0");
            check_word(8,  32'd2,        "b3a_block_cnt");
            check_word(9,  32'hE0030001, "b3a_err_code");
            check_word(10, 32'h00000001, "b_oob_alert_mask");
            check_word(11, tnorm_off,    "b3a_cb_after");
            check_word(12, 32'hC0FFEE02, "b3a_tag_after");
            check_word(13, 32'd1,        "b_normal_call_cnt");
            check_word(14, 32'd0,        "b_hijack_cnt");
            check_word(15, 32'd1,        "b3a_recover_ok");
            check_word(19, 32'd1,        "complete");

            if (sram[MB_BASE + 16] == 0 ||
                sram[MB_BASE + 17] <= sram[MB_BASE + 16] ||
                sram[MB_BASE + 18] != (sram[MB_BASE + 17] - sram[MB_BASE + 16]) ||
                sram[MB_BASE + 18] == 0) begin
                $fatal(1, "FAIL B1 cycle counter invalid: start=%0d end=%0d delta=%0d",
                       sram[MB_BASE + 16], sram[MB_BASE + 17], sram[MB_BASE + 18]);
            end
        end else begin
            check_word(0,  32'h48503333, "magic");
            check_word(1,  32'd1,        "version");
            check_word(2,  32'h00000000, "entry");
            check_word(3,  32'h11223344, "sram_sentinel_rb");
            check_word(4,  sfree_off,    "addr_safe_free");
            check_word(5,  32'h00000012, "b3b_old_handle");
            check_word(6,  32'h00000022, "b3b_new_handle");
            check_word(7,  32'd1,        "b3b_uaf_block_cnt");
            check_word(8,  32'hE0030002, "b3b_err_code");
            check_word(9,  32'h77777777, "b3b_owner_word0");
            check_word(10, 32'd0,        "b3c_first_free_err");
            check_word(11, 32'd1,        "b3c_df_block_cnt");
            check_word(12, 32'hE0030003, "b3c_err_code");
            check_word(13, 32'h00000006, "b_lifecycle_alert_mask");
            check_word(20, 32'h00000032, "b3c_recover_h1");
            check_word(21, 32'h00000011, "b3c_recover_h2");
            check_word(22, 32'd1,        "complete");

            if (sram[MB_BASE + 14] == 0 ||
                sram[MB_BASE + 15] <= sram[MB_BASE + 14] ||
                sram[MB_BASE + 16] != (sram[MB_BASE + 15] - sram[MB_BASE + 14]) ||
                sram[MB_BASE + 16] == 0) begin
                $fatal(1, "FAIL B2 cycle counter invalid");
            end
            if (sram[MB_BASE + 17] <= sram[MB_BASE + 15] ||
                sram[MB_BASE + 18] <= sram[MB_BASE + 17] ||
                sram[MB_BASE + 19] != (sram[MB_BASE + 18] - sram[MB_BASE + 17]) ||
                sram[MB_BASE + 19] == 0) begin
                $fatal(1, "FAIL B3 cycle counter invalid");
            end
        end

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
        $display("PASS: Repo_Fanglongrui SEHTAG core - mode=%0d (Item 3 verified, ra==park)", mode);
`else
        $display("PASS: tinyriscv-master reference core - mode=%0d (Item 3 verified, ra==park)", mode);
`endif
        $finish;
    end
endmodule
