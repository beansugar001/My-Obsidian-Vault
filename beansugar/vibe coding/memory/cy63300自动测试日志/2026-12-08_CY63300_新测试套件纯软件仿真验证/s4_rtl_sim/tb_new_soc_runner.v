`timescale 1ns / 1ps
`include "defines.v"

/* S4-1: Cycle-accurate TinyRISC-V + CY63300-mapped (64KB Flash + 64KB SRAM + 8KB PLM) SoC Runner
 * Uses read-only Repo_Fanglongrui/rtl/core/tinyriscv.v with exact RIB hold_flag arbitration timing.
 * Loads 32-bit hex words via +HEX=<file> and monitors fixed mailbox at 0x20000000..0x2000001F.
 */
module tb_new_soc_runner;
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

    /* CY63300 memory map:
     * Flash: 0x00000000..0x0000FFFF (16384 x 32-bit = 64 KB)
     * SRAM : 0x20000000..0x2000FFFF (16384 x 32-bit = 64 KB, with 4-bit shadow tag)
     * PLM  : 0x70000000..0x70001FFF ( 2048 x 32-bit =  8 KB)
     */
    reg [31:0] flash_mem [0:16383];
    reg [31:0] sram_mem  [0:16383];
    reg [3:0]  sram_tag  [0:16383];
    reg [31:0] plm_mem   [0:2047];

    /* Exact single-bus RIB hold timing: EX memory access stalls IF for 1 cycle */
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

    /* Combinational read matching rom.v / ram.v */
    always @(*) begin
        if (rst == `RstEnable) begin
            rib_pc_data_i = `ZeroWord;
        end else if (rib_ex_req_o) begin
            rib_pc_data_i = `INST_NOP;
        end else if (rib_pc_addr_o[31:16] == 16'h0000) begin
            rib_pc_data_i = flash_mem[rib_pc_addr_o[15:2]];
        end else begin
            rib_pc_data_i = 32'h00000013; /* NOP */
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

    /* Synchronous writes to SRAM & PLM */
    always @(posedge clk) begin
        if (rst != `RstEnable && rib_ex_req_o) begin
            if (rib_ex_addr_o[31:16] == 16'h2000) begin
                if (rib_ex_we_o == `WriteEnable) begin
                    sram_mem[rib_ex_addr_o[15:2]] <= rib_ex_data_o;
                end
                if (rib_ex_tag_we_o == `WriteEnable) begin
                    sram_tag[rib_ex_addr_o[15:2]] <= rib_ex_tag_o;
                end
            end else if (rib_ex_addr_o[31:13] == 19'h38000) begin
                if (rib_ex_we_o == `WriteEnable) begin
                    plm_mem[rib_ex_addr_o[12:2]] <= rib_ex_data_o;
                end
            end
        end
    end

    initial clk = 1'b0;
    always #5 clk = ~clk; /* 100 MHz sim clock; cycle count is frequency-independent */

    reg [1023:0] hex_path;
    integer i;
    integer total_sim_cycles;
    integer max_cycles;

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
            max_cycles = 2000000;
        end

        $readmemh(hex_path, flash_mem);

        rst = `RstEnable;
        repeat (5) @(posedge clk);
        @(negedge clk);
        rst = `RstDisable;

        total_sim_cycles = 0;
        while (total_sim_cycles < max_cycles) begin
            @(posedge clk);
            total_sim_cycles = total_sim_cycles + 1;
            if (sram_mem[0] == 32'h5A5A0001 || sram_mem[0] == 32'h5A5A0002) begin
                /* Wait 4 cycles to ensure all mailbox stores settled */
                repeat (4) @(posedge clk);
                $display("RTL_DONE status=0x%08x bench_id=%0d pass=%0d checksum=0x%08x cycles=%0d units=%0d aux0=0x%08x sim_total_cyc=%0d",
                         sram_mem[0], sram_mem[1], sram_mem[2], sram_mem[3],
                         {sram_mem[5], sram_mem[4]}, sram_mem[6], sram_mem[7], total_sim_cycles);
                $finish;
            end
        end

        $display("RTL_TIMEOUT max_cycles=%0d pc=0x%08x mb0=0x%08x mb1=%0d mb2=%0d",
                 max_cycles, rib_pc_addr_o, sram_mem[0], sram_mem[1], sram_mem[2]);
        $finish;
    end
endmodule
