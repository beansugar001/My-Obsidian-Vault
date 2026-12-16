`timescale 1ns/1ps
module tb;
    reg clk = 0, rst = 0;
    always #5 clk = ~clk;

    reg [31:0] rom[0:127];
    reg [31:0] ram[0:16383];
    wire [31:0] pc, addr, data, ra;
    wire req, we;
    wire [31:0] rd = ram[addr[15:2]];
    reg [31:0] base_addr, park_off, exp_magic;
    reg [1023:0] hex_path, vcd_path;
    integer is_revc, mode, i, t, wr, dwell, slip_ok, restart_done;
    reg [31:0] pc_off;

    wire in_rom = (pc >= base_addr) && (pc < base_addr + 32'h200);
    wire [31:0] inst_raw = in_rom ? rom[(pc - base_addr) >> 2] : 32'hFFFFFFFF;
    wire [31:0] inst = req ? 32'h00000001 : inst_raw;

    tinyriscv dut(
        .clk(clk), .rst(rst),
        .rib_ex_req_o(req), .rib_ex_we_o(we), .rib_ex_addr_o(addr),
        .rib_ex_data_i(rd), .rib_ex_data_o(data),
        .rib_pc_addr_o(pc), .rib_pc_data_i(inst),
`ifdef TAGGED
        .rib_ex_tag_i(4'b0),
`endif
        .jtag_reg_addr_i(5'd1), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(ra),
        .rib_hold_flag_i(req), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

    initial begin
        if (!$value$plusargs("HEX=%s", hex_path)) $fatal(1, "missing +HEX");
        if (!$value$plusargs("BASE=%h", base_addr)) base_addr = 32'h0;
        if (!$value$plusargs("PARK=%h", park_off)) $fatal(1, "missing +PARK");
        if (!$value$plusargs("MAGIC=%h", exp_magic)) exp_magic = 32'h43524331;
        if (!$value$plusargs("REVC=%d", is_revc)) is_revc = 0;
        if (!$value$plusargs("MODE=%d", mode)) mode = 0; /* 0=normal, 1=slip+4, 2=slip+8, 3=jump_ra, 4=warm_restart */
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            $dumpfile(vcd_path);
            $dumpvars(1, tb.clk, tb.rst, tb.pc, tb.inst, tb.req, tb.we, tb.addr, tb.data, tb.ra, tb.dwell, tb.mode);
            $dumpoff;
        end
        $readmemh(hex_path, rom);
        for (i = 0; i < 16384; i = i + 1) ram[i] = 32'hAAAAAAAA;
        t = 0; wr = 0; dwell = 0; slip_ok = 0; restart_done = 0;

        rst = 0;
        force dut.u_pc_reg.pc_o = base_addr;
        repeat(6) @(negedge clk);
        rst = 1;
        @(negedge clk);
        release dut.u_pc_reg.pc_o;
    end

    always @(posedge clk) if (rst) begin
        t = t + 1;
        if (t > 900000 || (^pc) === 1'bx || (^req) === 1'bx) begin
            $display("RTL_FATAL mode=%0d t=%0d pc=0x%08x", mode, t, pc);
            $finish;
        end
        if (!in_rom) begin
            $display("RTL_OUT_OF_RANGE mode=%0d t=%0d pc=0x%08x base=0x%08x", mode, t, pc, base_addr);
            $finish;
        end
        if (inst_raw === 32'hFFFFFFFF && !req) begin
            $display("RTL_HIT_FF mode=%0d t=%0d pc=0x%08x", mode, t, pc);
            $finish;
        end
        if (req) begin
            if ((^{addr, we}) === 1'bx || addr[31:16] != 16'h2000 || addr[1:0] != 0) begin
                $display("RTL_BAD_MEM mode=%0d t=%0d addr=0x%08x", mode, t, addr);
                $finish;
            end
            if (we) begin
                if (dwell > 4 && mode != 4) begin
                    $display("RTL_WRITE_IN_PARK mode=%0d t=%0d dwell=%0d addr=0x%08x data=0x%08x", mode, t, dwell, addr, data);
                    $finish;
                end
                ram[addr[15:2]] <= data;
                wr = wr + 1;
                if (addr == 32'h2000F000 && data == exp_magic && dwell == 0 && restart_done == 0) begin
                    dwell = 1;
                    $dumpon;
                end
            end
        end
        if (dwell > 0) begin
            dwell = dwell + 1;
            if (mode == 0) begin
                if (dwell > 14 && (ra !== (base_addr + park_off) || pc < (base_addr + park_off) || pc > (base_addr + park_off + 8))) begin
                    $display("RTL_BAD_PARK t=%0d pc=0x%08x ra=0x%08x exp=0x%08x", t, pc, ra, base_addr + park_off);
                    $finish;
                end
                if (dwell == 120) begin
                    for (i = 0; i < (is_revc ? 16 : 9); i = i + 1) $display("MB %0d %08x", i, ram[15360 + i]);
                    $display("RTL_PASS mode=0 base=0x%08x t=%0d wr=%0d ra=0x%08x pc=0x%08x", base_addr, t, wr, ra, pc);
                    $finish;
                end
            end else if (mode == 1 || mode == 2) begin
                if (dwell == 20) begin
                    force dut.u_pc_reg.pc_o = base_addr + park_off + (mode == 1 ? 32'd4 : 32'd8);
                    @(negedge clk);
                    release dut.u_pc_reg.pc_o;
                end
                if (dwell == 80) begin
                    $display("RTL_SLIP_PASS mode=%0d pc=0x%08x ra=0x%08x wr=%0d magic=0x%08x", mode, pc, ra, wr, ram[15360]);
                    $finish;
                end
            end else if (mode == 3) begin
                if (dwell == 20) begin
                    force dut.u_pc_reg.pc_o = ra;
                    @(negedge clk);
                    release dut.u_pc_reg.pc_o;
                end
                if (dwell == 80) begin
                    $display("RTL_JUMP_RA_PASS pc=0x%08x ra=0x%08x wr=%0d magic=0x%08x", pc, ra, wr, ram[15360]);
                    $finish;
                end
            end else if (mode == 4) begin
                if (dwell == 20 && restart_done == 0) begin
                    restart_done = 1;
                    rst = 0;
                    force dut.u_pc_reg.pc_o = base_addr;
                    repeat(4) @(negedge clk);
                    rst = 1;
                    @(negedge clk);
                    release dut.u_pc_reg.pc_o;
                end
                if (restart_done == 1 && dwell == 90) begin
                    $display("RTL_RESTART_OBS magic=0x%08x crc=0x%08x delta=%0d boot_seq=0x%08x res_seq=0x%08x stage=%0d",
                        ram[15360], ram[15365], ram[15368], ram[15369], ram[15370], ram[15371]);
                    $finish;
                end
            end
        end
    end
endmodule
