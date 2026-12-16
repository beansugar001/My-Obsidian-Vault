`timescale 1ns / 1ps
`include "defines.v"

/* Cycle-accurate TinyRISC-V + CY63300-mapped (64KB Flash + 64KB SRAM + 8KB PLM) SoC Runner
 * Strictly identical memory map, 0-wait RAM/Flash, and 1-port RIB hold_flag timing to
 * new_test_suite/s4_rtl_sim/tb_new_soc_runner.v, plus read-only internal performance counters,
 * X/Z integrity checks, optional SRAM dump (+DUMP_ADDR/+DUMP_WORDS/+DUMP_FILE), and optional VCD (+VCD).
 * Uses ONLY read-only Repo_Fanglongrui/rtl/core and rtl/utils Verilog sources.
 */
module tb_soc_perf;
    reg clk;
    reg rst;

    wire [`MemAddrBus] rib_ex_addr_o;
    reg  [`MemBus]     rib_ex_data_i;
    wire [`MemBus]     rib_ex_data_o;
    wire               rib_ex_req_o;
    wire               rib_ex_we_o;

    wire [`ExtTagBus]  rib_ex_tag_o;
    reg  [`ExtTagBus]  rib_ex_tag_i;
    wire               rib_ex_tag_we_o;

    wire [`MemAddrBus] rib_pc_addr_o;
    reg  [`MemBus]     rib_pc_data_i;

    wire [`RegBus]     jtag_reg_data_o;
    wire               rib_hold_flag_i;

    /* Strict CY63300 memory map (NEVER expanded):
     * Flash: 0x00000000..0x0000FFFF (16384 x 32-bit = 64 KB)
     * SRAM : 0x20000000..0x2000FFFF (16384 x 32-bit = 64 KB)
     * PLM  : 0x70000000..0x70001FFF ( 2048 x 32-bit =  8 KB)
     */
    reg [31:0] flash_mem [0:16383];
    reg [31:0] sram_mem  [0:16383];
    reg [3:0]  sram_tag  [0:16383];
    reg [31:0] plm_mem   [0:2047];

    assign rib_hold_flag_i = rib_ex_req_o;

    tinyriscv u_tinyriscv (
        .clk(clk),
        .rst(rst),
        .rib_ex_addr_o(rib_ex_addr_o),
        .rib_ex_data_i(rib_ex_data_i),
        .rib_ex_data_o(rib_ex_data_o),
        .rib_ex_req_o(rib_ex_req_o),
        .rib_ex_we_o(rib_ex_we_o),
        .rib_ex_tag_o(rib_ex_tag_o),
        .rib_ex_tag_i(rib_ex_tag_i),
        .rib_ex_tag_we_o(rib_ex_tag_we_o),
        .rib_pc_addr_o(rib_pc_addr_o),
        .rib_pc_data_i(rib_pc_data_i),
        .jtag_reg_addr_i(5'h0),
        .jtag_reg_data_i(32'h0),
        .jtag_reg_we_i(1'b0),
        .jtag_reg_data_o(jtag_reg_data_o),
        .rib_hold_flag_i(rib_hold_flag_i),
        .jtag_halt_flag_i(1'b0),
        .jtag_reset_flag_i(1'b0),
        .int_i(8'h0)
    );

    always @(*) begin
        if (rst == `RstEnable) begin
            rib_pc_data_i = `ZeroWord;
        end else if (rib_ex_req_o) begin
            rib_pc_data_i = `INST_NOP;
        end else if (rib_pc_addr_o[31:16] == 16'h0000) begin
            rib_pc_data_i = flash_mem[rib_pc_addr_o[15:2]];
        end else begin
            rib_pc_data_i = 32'h00000013;
        end

        rib_ex_data_i = 32'h0;
        rib_ex_tag_i  = 4'h0;
        if (rst != `RstEnable) begin
            if (rib_ex_addr_o[31:16] == 16'h0000) begin
                rib_ex_data_i = flash_mem[rib_ex_addr_o[15:2]];
            end else if (rib_ex_addr_o[31:16] == 16'h2000) begin
                rib_ex_data_i = sram_mem[rib_ex_addr_o[15:2]];
                rib_ex_tag_i  = sram_tag[rib_ex_addr_o[15:2]];
            end else if (rib_ex_addr_o[31:13] == 19'h38000) begin
                rib_ex_data_i = plm_mem[rib_ex_addr_o[12:2]];
            end
        end
    end

    /* Optional out-of-bounds / X-Z error counters */
    reg [63:0] oob_access_cnt;
    reg [63:0] xz_error_cnt;
    reg [63:0] trap_cnt;

    /* Windowed performance counters (controlled by sram_mem[8] == 0xC0DE0001 active,
     * 0xC0DE0002 stopped; if never triggered, full-run counters are still reported) */
    reg        win_active;
    reg        win_ever_used;
    reg [63:0] win_cycles;
    reg [63:0] win_instret;
    reg [63:0] win_mul;
    reg [63:0] win_div;
    reg [63:0] win_div_stall;
    reg [63:0] win_load;
    reg [63:0] win_store;
    reg [63:0] win_rib_stall;
    reg [63:0] win_branch_taken;

    reg [63:0] tot_instret;
    reg [63:0] tot_mul;
    reg [63:0] tot_div;
    reg [63:0] tot_div_stall;
    reg [63:0] tot_load;
    reg [63:0] tot_store;
    reg [63:0] tot_rib_stall;
    reg [63:0] tot_branch_taken;

    wire [31:0] ie_inst  = u_tinyriscv.ie_inst_o;
    wire [6:0]  ie_op    = ie_inst[6:0];
    wire [2:0]  ie_f3    = ie_inst[14:12];
    wire [6:0]  ie_f7    = ie_inst[31:25];
    wire        div_busy = u_tinyriscv.div_busy_o;
    wire        div_start = u_tinyriscv.ex_div_start_o;
    wire        ex_jump  = u_tinyriscv.ex_jump_flag_o;
    wire        is_valid_ex = (ie_inst !== `INST_NOP) && (ie_inst !== 32'h00000000) && !div_busy;
    wire        is_m_ext = is_valid_ex && (ie_op == 7'b0110011) && (ie_f7 == 7'b0000001);
    wire        is_mul   = is_m_ext && (ie_f3[2] == 1'b0);
    wire        is_div   = div_start;
    wire        is_load  = rib_ex_req_o && (rib_ex_we_o != `WriteEnable);
    wire        is_store = rib_ex_req_o && (rib_ex_we_o == `WriteEnable);

    always @(posedge clk) begin
        if (rst == `RstEnable) begin
            oob_access_cnt   <= 64'd0;
            xz_error_cnt     <= 64'd0;
            trap_cnt         <= 64'd0;
            win_active       <= 1'b0;
            win_ever_used    <= 1'b0;
            win_cycles       <= 64'd0;
            win_instret      <= 64'd0;
            win_mul          <= 64'd0;
            win_div          <= 64'd0;
            win_div_stall    <= 64'd0;
            win_load         <= 64'd0;
            win_store        <= 64'd0;
            win_rib_stall    <= 64'd0;
            win_branch_taken <= 64'd0;
            tot_instret      <= 64'd0;
            tot_mul          <= 64'd0;
            tot_div          <= 64'd0;
            tot_div_stall    <= 64'd0;
            tot_load         <= 64'd0;
            tot_store        <= 64'd0;
            tot_rib_stall    <= 64'd0;
            tot_branch_taken <= 64'd0;
        end else begin
            if (^rib_pc_addr_o === 1'bx) xz_error_cnt <= xz_error_cnt + 1'b1;
            if (u_tinyriscv.clint_int_assert_o === 1'b1) trap_cnt <= trap_cnt + 1'b1;

            /* Total counters */
            if (is_valid_ex) tot_instret <= tot_instret + 1'b1;
            if (is_mul)      tot_mul <= tot_mul + 1'b1;
            if (is_div)      tot_div <= tot_div + 1'b1;
            if (div_busy)    tot_div_stall <= tot_div_stall + 1'b1;
            if (is_load)     tot_load <= tot_load + 1'b1;
            if (is_store)    tot_store <= tot_store + 1'b1;
            if (rib_ex_req_o) tot_rib_stall <= tot_rib_stall + 1'b1;
            if (ex_jump)     tot_branch_taken <= tot_branch_taken + 1'b1;

            /* Windowed counters */
            if (win_active) begin
                win_cycles <= win_cycles + 1'b1;
                if (is_valid_ex) win_instret <= win_instret + 1'b1;
                if (is_mul)      win_mul <= win_mul + 1'b1;
                if (is_div)      win_div <= win_div + 1'b1;
                if (div_busy)    win_div_stall <= win_div_stall + 1'b1;
                if (is_load)     win_load <= win_load + 1'b1;
                if (is_store)    win_store <= win_store + 1'b1;
                if (rib_ex_req_o) win_rib_stall <= win_rib_stall + 1'b1;
                if (ex_jump)     win_branch_taken <= win_branch_taken + 1'b1;
            end

            /* Synchronous memory writes + OOB/XZ monitoring */
            if (rib_ex_req_o) begin
                if (^rib_ex_addr_o === 1'bx) xz_error_cnt <= xz_error_cnt + 1'b1;
                if (rib_ex_we_o == `WriteEnable && (^rib_ex_data_o === 1'bx))
                    xz_error_cnt <= xz_error_cnt + 1'b1;

                if (rib_ex_addr_o[31:16] == 16'h2000) begin
                    if (rib_ex_we_o == `WriteEnable) begin
                        sram_mem[rib_ex_addr_o[15:2]] <= rib_ex_data_o;
                        /* Window marker at 0x20000020 (word 8) */
                        if (rib_ex_addr_o == 32'h20000020) begin
                            if (rib_ex_data_o == 32'hC0DE0001) begin
                                win_active    <= 1'b1;
                                win_ever_used <= 1'b1;
                            end else if (rib_ex_data_o == 32'hC0DE0002) begin
                                win_active    <= 1'b0;
                            end
                        end
                    end
                    if (rib_ex_tag_we_o == `WriteEnable) begin
                        sram_tag[rib_ex_addr_o[15:2]] <= rib_ex_tag_o;
                    end
                end else if (rib_ex_addr_o[31:13] == 19'h38000) begin
                    if (rib_ex_we_o == `WriteEnable) begin
                        plm_mem[rib_ex_addr_o[12:2]] <= rib_ex_data_o;
                    end
                end else if (rib_ex_addr_o[31:16] != 16'h0000) begin
                    oob_access_cnt <= oob_access_cnt + 1'b1;
                end else if (rib_ex_we_o == `WriteEnable) begin
                    oob_access_cnt <= oob_access_cnt + 1'b1;
                end
            end
        end
    end

    initial clk = 1'b0;
    always #5 clk = ~clk;

    reg [1023:0] hex_path;
    reg [1023:0] vcd_path;
    reg [1023:0] dump_file;
    reg [31:0]   dump_addr;
    integer      dump_words;
    integer      dump_fd;
    reg [1023:0] dump2_file;
    reg [31:0]   dump2_addr;
    integer      dump2_words;
    integer      dump2_fd;
    integer      i;
    integer      base_w;
    reg [63:0]   total_sim_cycles;
    reg [63:0]   max_cycles;

    initial begin
        for (i = 0; i < 16384; i = i + 1) begin
            flash_mem[i] = 32'h00000013;
            sram_mem[i]  = 32'h00000000;
            sram_tag[i]  = 4'h0;
        end
        for (i = 0; i < 2048; i = i + 1) begin
            plm_mem[i] = 32'h00000000;
        end

        if (!$value$plusargs("HEX=%s", hex_path)) begin
            $display("ERROR: missing +HEX=<file>");
            $finish;
        end
        if (!$value$plusargs("MAXCYC=%d", max_cycles)) begin
            max_cycles = 64'd20000000;
        end
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(1, tb_soc_perf);
        end

        $readmemh(hex_path, flash_mem);

        rst = `RstEnable;
        repeat (5) @(posedge clk);
        @(negedge clk);
        rst = `RstDisable;

        total_sim_cycles = 64'd0;
        while (total_sim_cycles < max_cycles) begin
            @(posedge clk);
            total_sim_cycles = total_sim_cycles + 1'b1;
            if (sram_mem[0] == 32'h5A5A0001 || sram_mem[0] == 32'h5A5A0002) begin
                repeat (4) @(posedge clk);
                /* Check mailbox for X/Z */
                for (i = 0; i < 8; i = i + 1) begin
                    if (^sram_mem[i] === 1'bx) xz_error_cnt = xz_error_cnt + 1'b1;
                end
                $display("RTL_DONE status=0x%08x bench_id=%0d pass=%0d checksum=0x%08x cycles=%0d units=%0d aux0=0x%08x sim_total_cyc=%0d",
                         sram_mem[0], sram_mem[1], sram_mem[2], sram_mem[3],
                         {sram_mem[5], sram_mem[4]}, sram_mem[6], sram_mem[7], total_sim_cycles);
                $display("RTL_HEALTH oob=%0d xz=%0d traps=%0d mb9=0x%08x mb10=0x%08x mb11=0x%08x mb12=0x%08x",
                         oob_access_cnt, xz_error_cnt, trap_cnt,
                         sram_mem[9], sram_mem[10], sram_mem[11], sram_mem[12]);
                $display("RTL_PERF scope=total cycles=%0d instret=%0d mul=%0d div=%0d div_stall=%0d load=%0d store=%0d rib_stall=%0d br_taken=%0d",
                         total_sim_cycles, tot_instret, tot_mul, tot_div, tot_div_stall,
                         tot_load, tot_store, tot_rib_stall, tot_branch_taken);
                if (win_ever_used) begin
                    $display("RTL_PERF scope=window cycles=%0d instret=%0d mul=%0d div=%0d div_stall=%0d load=%0d store=%0d rib_stall=%0d br_taken=%0d",
                             win_cycles, win_instret, win_mul, win_div, win_div_stall,
                             win_load, win_store, win_rib_stall, win_branch_taken);
                end

                if ($value$plusargs("DUMP_FILE=%s", dump_file)) begin
                    if (!$value$plusargs("DUMP_ADDR=%h", dump_addr)) dump_addr = 32'h20000040;
                    if (!$value$plusargs("DUMP_WORDS=%d", dump_words)) dump_words = 16;
                    base_w = (dump_addr & 32'h0000FFFF) >> 2;
                    dump_fd = $fopen(dump_file, "w");
                    if (dump_fd != 0) begin
                        for (i = 0; i < dump_words; i = i + 1) begin
                            if (base_w + i < 16384) begin
                                $fwrite(dump_fd, "%08x\n", sram_mem[base_w + i]);
                            end
                        end
                        $fclose(dump_fd);
                        $display("RTL_DUMP_OK file=%s addr=0x%08x words=%0d", dump_file, dump_addr, dump_words);
                    end else begin
                        $display("RTL_DUMP_ERR file=%s", dump_file);
                    end
                end
                if ($value$plusargs("DUMP2_FILE=%s", dump2_file)) begin
                    if (!$value$plusargs("DUMP2_ADDR=%h", dump2_addr)) dump2_addr = 32'h20000040;
                    if (!$value$plusargs("DUMP2_WORDS=%d", dump2_words)) dump2_words = 16;
                    base_w = (dump2_addr & 32'h0000FFFF) >> 2;
                    dump2_fd = $fopen(dump2_file, "w");
                    if (dump2_fd != 0) begin
                        for (i = 0; i < dump2_words; i = i + 1) begin
                            if (base_w + i < 16384) begin
                                $fwrite(dump2_fd, "%08x\n", sram_mem[base_w + i]);
                            end
                        end
                        $fclose(dump2_fd);
                        $display("RTL_DUMP2_OK file=%s addr=0x%08x words=%0d", dump2_file, dump2_addr, dump2_words);
                    end else begin
                        $display("RTL_DUMP2_ERR file=%s", dump2_file);
                    end
                end
                $finish;
            end
        end

        $display("RTL_TIMEOUT max_cycles=%0d pc=0x%08x mb0=0x%08x mb1=%0d mb2=%0d oob=%0d xz=%0d traps=%0d",
                 max_cycles, rib_pc_addr_o, sram_mem[0], sram_mem[1], sram_mem[2],
                 oob_access_cnt, xz_error_cnt, trap_cnt);
        $finish;
    end
endmodule
