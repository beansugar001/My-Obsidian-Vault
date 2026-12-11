`timescale 1ns/1ps
`include "defines.v"

// CY63300 SEHTAG Behavior Black-Box Breakthrough Probe V2 — 3-Mode Repo_Fanglongrui/rtl Testbench
// Directly instantiates:
//   - Repo_Fanglongrui/rtl/core/tinyriscv (commit 189fff57)
//   - Read-only 512 B ROM at 0x00000000..0x000001FF
//   - 128 KiB SRAM at 0x20000000..0x2001FFFF (write firewall: ONLY 0x2000F000..0x2000F2FF)
//   - Real Repo_Fanglongrui/rtl/perips/plm.v at 0x70000000..0x7000000F (write firewall: ONLY WRPLM 0x7B)
//
// Modes:
//   +mode=1 (normal_plm)            : Normal PLM read/write; violations trap to mtvec (sehtag_trap)
//   +mode=2 (zero_lw_plm_model)     : Plain LW 0x70000000 returns 0 while WRPLM/LDBNB access real PLM
//   +mode=3 (hardcoded_vec004_model): Forces u_ex.csr_mtvec_i=0 so violations jump to 0x00000004
//                                     instead of mtvec, proving the 0x004 catcher captures & recovers!
module tb_sehtag_probe_v2;
    reg clk = 0;
    reg rst = 0;
    reg dbg_reset = 0;
    reg halt = 0;
    always #5 clk = ~clk;

    reg [31:0] rom  [0:127];
    reg [31:0] sram [0:32767];
    localparam integer MB_BASE  = 15360; // 0x0F000 >> 2
    localparam integer MB_WORDS = 24;
    localparam integer IDX_A    = 15456; // 0x0F180 >> 2
    localparam integer IDX_B1   = 15489; // 0x0F204 >> 2
    localparam integer IDX_B2_0 = 15492; // 0x0F210 >> 2
    localparam integer IDX_B2_1 = 15493; // 0x0F214 >> 2

    wire req;
    wire we;
    wire [31:0] pc;
    wire [31:0] address;
    wire [31:0] data;
    wire [31:0] ra_val;
    wire [3:0]  unused_tag_o;
    wire        unused_tag_we_o;

    wire is_plm_addr = (address >= 32'h70000000 && address < 32'h70000010 && address[1:0] == 2'b00);
    wire is_wrplm_ex = (dut.ie_inst_o[6:0] == `INST_WRPLM);
    wire is_ldbnb_ex = (dut.ie_inst_o[6:0] == `INST_LDBNB);
    wire plm_we      = rst && req && we && is_plm_addr && is_wrplm_ex;
    wire [31:0] plm_rdata;

    plm plm_0 (
        .clk(clk),
        .rst(rst),
        .we_i(plm_we),
        .addr_i(address),
        .data_i(data),
        .data_o(plm_rdata),
        .clear_i(1'b0),
        .ptr_id_i(32'h00000000)
    );

    integer mode = 1;
    integer park_off = 32'h1F4;
    integer trap_off = 32'h0;
    integer i;
    integer cyc = 0;
    integer total_sram_writes = 0;
    integer total_plm_writes = 0;
    integer writes_before_dwell = 0;
    integer park_cycles = 0;

    reg        peak_tag_s3 = 1'b0;
    reg [3:0]  peak_ext_tag_s3 = 4'h0;
    reg        peak_bnb_idx_valid_s3 = 1'b0;
    reg [2:0]  peak_bnb_idx_s3 = 3'h0;
    reg [31:0] peak_bnb_base0 = 32'h0;
    reg [31:0] peak_bnb_bound0 = 32'h0;
    reg [1:0]  peak_bnb_state0 = 2'b00;
    reg [31:0] peak_plm0 = 32'h0;
    reg [31:0] peak_plm1 = 32'h0;

    reg [31:0] read_data;
    always @* begin
        if (address >= 32'h20000000 && address < 32'h20020000 && address[1:0] == 2'b00) begin
            read_data = sram[address[16:2]];
        end else if (is_plm_addr) begin
            if (mode == 2 && !is_ldbnb_ex) begin
                read_data = 32'h00000000;
            end else begin
                read_data = plm_rdata;
            end
        end else if (address < 32'd512 && address[1:0] == 2'b00) begin
            read_data = rom[address[8:2]];
        end else begin
            read_data = 32'h00000000;
        end
    end

    wire [31:0] if_inst = req ? `INST_NOP : (pc < 32'd512 ? rom[pc[8:2]] : 32'h00000013);

    tinyriscv dut (
        .clk(clk),
        .rst(rst),
        .rib_ex_req_o(req),
        .rib_ex_we_o(we),
        .rib_ex_addr_o(address),
        .rib_ex_data_o(data),
        .rib_ex_data_i(read_data),
        .rib_ex_tag_o(unused_tag_o),
        .rib_ex_tag_i(4'b0),
        .rib_ex_tag_we_o(unused_tag_we_o),
        .rib_pc_addr_o(pc),
        .rib_pc_data_i(if_inst),
        .jtag_reg_addr_i(5'd1),
        .jtag_reg_data_i(32'b0),
        .jtag_reg_we_i(1'b0),
        .jtag_reg_data_o(ra_val),
        .rib_hold_flag_i(req),
        .jtag_halt_flag_i(halt),
        .jtag_reset_flag_i(dbg_reset),
        .int_i(8'b0)
    );

    always @(posedge clk) begin
        if (rst) begin
            cyc <= cyc + 1;

            if (dut.u_regs.ext_tags[19][3]) begin
                peak_tag_s3     <= 1'b1;
                peak_ext_tag_s3 <= dut.u_regs.ext_tags[19];
            end
            if (dut.u_bnbcache.bnb_index_valid[19]) begin
                peak_bnb_idx_valid_s3 <= 1'b1;
                peak_bnb_idx_s3       <= dut.u_bnbcache.bnb_index[19];
            end
            if (dut.u_bnbcache.bnb_lookup_base[0] != 32'h0)
                peak_bnb_base0 <= dut.u_bnbcache.bnb_lookup_base[0];
            if (dut.u_bnbcache.bnb_lookup_bound[0] != 32'h0)
                peak_bnb_bound0 <= dut.u_bnbcache.bnb_lookup_bound[0];
            if (dut.u_bnbcache.entry_state[0] == 2'b11)
                peak_bnb_state0 <= 2'b11;
            if (plm_0._plm[0] != 32'h0)
                peak_plm0 <= plm_0._plm[0];
            if (plm_0._plm[1] != 32'h0)
                peak_plm1 <= plm_0._plm[1];

            if (dut.safety_check_en ||
                dut.ie_is_security_inst ||
                dut.u_ex.boundary_check_fail ||
                plm_we ||
                is_plm_addr ||
                (dut.ie_inst_addr_o >= trap_off && dut.ie_inst_addr_o < park_off)) begin
                $display(
                    "TRACE cyc=%04d pc=0x%03x inst=0x%08x saf=%0d r1tag=%0d bnb_en=%0d bnb_v=%0d fail=%0d jmp=0x%03x we=%0d addr=0x%08x mcause=%0d s3tag=0x%01x bnb_v19=%0d plm=[0x%08x,0x%08x]",
                    cyc,
                    dut.ie_inst_addr_o[11:0],
                    dut.ie_inst_o,
                    dut.safety_check_en,
                    dut.ie_reg1_tag_o,
                    dut.bnb_check_en,
                    dut.bnb_check_valid,
                    dut.u_ex.boundary_check_fail,
                    dut.u_ex.jump_addr_o[11:0],
                    we,
                    address,
                    dut.u_csr_reg.mcause,
                    dut.u_regs.ext_tags[19],
                    dut.u_bnbcache.bnb_index_valid[19],
                    plm_0._plm[0],
                    plm_0._plm[1]
                );
            end

            if (req && we) begin
                if (address >= 32'h2000F000 && address < 32'h2000F300 && address[1:0] == 2'b00) begin
                    sram[address[16:2]] <= data;
                    total_sram_writes <= total_sram_writes + 1;
                end else if (is_plm_addr && is_wrplm_ex) begin
                    total_plm_writes <= total_plm_writes + 1;
                end else begin
                    $fatal(1, "FORBIDDEN or unaligned write addr=0x%08x data=0x%08x inst=0x%08x",
                           address, data, dut.ie_inst_o);
                end
            end
        end
    end

    task check_word(input integer idx, input [31:0] expected, input [255:0] label);
        begin
            if (sram[MB_BASE + idx] !== expected) begin
                $fatal(1, "FAIL %0s: mailbox[%02d]=0x%08x expected=0x%08x",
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

        $readmemh("sehtag_behavior_probe_v2.hex", rom);
        sram[MB_BASE + 23] = 32'hCAFEBABE; // dirty complete slot to verify clear

        if (mode == 3) begin
            // Model hardcoded 0x00000004 violation jump (ex.v:243 fallback when csr_mtvec_i==0)
            force dut.u_ex.csr_mtvec_i = 32'h00000000;
        end

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (1200) @(negedge clk);

        for (i = 0; i < MB_WORDS; i = i + 1) begin
            $display("MAILBOX[%02d]=0x%08x", i, sram[MB_BASE + i]);
        end
        $display("SRAM_PROBE_A=0x%08x", sram[IDX_A]);
        $display("SRAM_B1=0x%08x", sram[IDX_B1]);
        $display("SRAM_B2_0=0x%08x", sram[IDX_B2_0]);
        $display("SRAM_B2_1=0x%08x", sram[IDX_B2_1]);
        $display("PEAK_TAG_S3=%0d", peak_tag_s3);
        $display("PEAK_EXT_TAG_S3=0x%01x", peak_ext_tag_s3);
        $display("PEAK_BNB_IDX_VALID_S3=%0d", peak_bnb_idx_valid_s3);
        $display("PEAK_BNB_IDX_S3=%0d", peak_bnb_idx_s3);
        $display("PEAK_BNB_BASE0=0x%08x", peak_bnb_base0);
        $display("PEAK_BNB_BOUND0=0x%08x", peak_bnb_bound0);
        $display("PEAK_BNB_STATE0=%0b", peak_bnb_state0);
        $display("PEAK_PLM0=0x%08x", peak_plm0);
        $display("PEAK_PLM1=0x%08x", peak_plm1);
        $display("FINAL_TAG_S3=0x%01x", dut.u_regs.ext_tags[19]);
        $display("FINAL_PC=0x%08x", pc);
        $display("FINAL_RA=0x%08x", ra_val);
        $display("TOTAL_SRAM_WRITES=%0d", total_sram_writes);
        $display("TOTAL_PLM_WRITES=%0d", total_plm_writes);

        // Invariant checks across all 3 modes
        check_word(0,  32'h53454832, "magic");
        check_word(1,  32'd2,        "version");
        check_word(2,  32'h00000000, "entry");
        check_word(3,  trap_off,     "mtvec_installed");
        check_word(4,  32'd5,        "stage_reached");

        if (mode == 2) begin
            check_word(5, 32'h00000000, "plm_lw_base_mode2");
            check_word(6, 32'h00000000, "plm_lw_bound_mode2");
        end else begin
            check_word(5, 32'h2000F200, "plm_lw_base");
            check_word(6, 32'h2000F20F, "plm_lw_bound");
        end

        // Stage 3: Probe B1 legal in-bounds allowed (0 traps in all modes)
        check_word(7,  32'd0,        "b1_mtvec_cnt");
        check_word(8,  32'd0,        "b1_vec004_cnt");
        check_word(9,  32'd0,        "b1_mcause");
        check_word(10, 32'h55667788, "b1_word_after");

        // Stage 4: Probe B2 OOB rejected (via mtvec in modes 1/2, via 0x004 in mode 3)
        if (mode == 3) begin
            check_word(11, 32'd0, "b2_mtvec_cnt_mode3");
            check_word(12, 32'd1, "b2_vec004_cnt_mode3");
        end else begin
            check_word(11, 32'd1, "b2_mtvec_cnt");
            check_word(12, 32'd0, "b2_vec004_cnt");
        end
        check_word(13, 32'd5,        "b2_mcause");
        check_word(14, 32'hBAD0BEEF, "b2_word0_after");
        check_word(15, 32'hCAFEBABF, "b2_word1_after");

        // Stage 5: Probe A untagged rejected (via mtvec in modes 1/2, via 0x004 in mode 3)
        if (mode == 3) begin
            check_word(16, 32'd0, "a_mtvec_cnt_mode3");
            check_word(17, 32'd1, "a_vec004_cnt_mode3");
        end else begin
            check_word(16, 32'd1, "a_mtvec_cnt");
            check_word(17, 32'd0, "a_vec004_cnt");
        end
        check_word(18, 32'd5,        "a_mcause");
        check_word(19, 32'h11223344, "a_slot_after");

        // Cleanup
        check_word(20, 32'h00000000, "mtvec_orig");
        check_word(21, 32'h00000000, "mtvec_restored");
        check_word(22, 32'h00000000, "csr_803_final");
        check_word(23, 32'd1,        "complete");

        // Direct SRAM target slot checks (matching Upgrade 3 cold dump)
        if (sram[IDX_A] !== 32'h11223344 || sram[IDX_B1] !== 32'h55667788 ||
            sram[IDX_B2_0] !== 32'hBAD0BEEF || sram[IDX_B2_1] !== 32'hCAFEBABF)
            $fatal(1, "FAIL direct SRAM target slot mismatch");

        if (peak_tag_s3 !== 1'b1 || peak_bnb_idx_valid_s3 !== 1'b1 ||
            peak_bnb_base0 !== 32'h2000F200 || peak_bnb_bound0 !== 32'h2000F20F ||
            peak_bnb_state0 !== 2'b11 || peak_plm0 !== 32'h2000F200 || peak_plm1 !== 32'h2000F20F ||
            total_plm_writes !== 2 || dut.u_regs.ext_tags[19] !== 4'h0)
            $fatal(1, "FAIL internal SEHTAG hardware state assertion");

        if (ra_val !== park_off)
            $fatal(1, "FAIL ra guard mismatch: ra=0x%08x expected park=0x%08x", ra_val, park_off);
        if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8))
            $fatal(1, "FAIL did not park near 0x%08x (pc=0x%08x)", park_off, pc);

        writes_before_dwell = total_sram_writes + total_plm_writes;
        repeat (100) begin
            @(negedge clk);
            if (pc !== park_off && pc !== (park_off + 4) && pc !== (park_off + 8))
                $fatal(1, "FAIL PC escaped park loop: pc=0x%08x", pc);
            if (ra_val !== park_off)
                $fatal(1, "FAIL ra changed while parked: ra=0x%08x", ra_val);
            if (pc === park_off) park_cycles = park_cycles + 1;
        end
        $display("PARK_HITS=%0d", park_cycles);
        if ((total_sram_writes + total_plm_writes) !== writes_before_dwell)
            $fatal(1, "FAIL unexpected writes while parked");
        if (park_cycles < 30)
            $fatal(1, "FAIL insufficient park hits (%0d/100)", park_cycles);

        $display("PASS: Repo_Fanglongrui SEHTAG probe V2 mode=%0d (all assertions + ra==park)", mode);
        $finish;
    end
endmodule
