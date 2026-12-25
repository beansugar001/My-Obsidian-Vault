`timescale 1ns/1ps
`include "defines.v"

module tb_r15_verify;
    reg clk = 0;
    reg rst = 0;
    always #5 clk = ~clk;

    wire [31:0] m0_addr, m0_wdata, m0_rdata, m1_addr, m1_rdata;
    wire        m0_req, m0_we, m0_tag_we, rib_hold, fault_o;
    wire [3:0]  m0_tag_o, m0_tag_i, fault_code_o;
    wire [31:0] fault_pc_o;
    wire [31:0] s0_addr, s0_wdata, s0_rdata, s1_addr, s1_wdata, s2_addr, s2_wdata, s2_rdata;
    wire        s0_we, s1_we, s1_tag_we, s2_we;
    wire [3:0]  s1_tag_o;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s3_we, s4_we, s5_we, s6_we, s6_clr;

    reg [31:0] rom [0:16383];
    assign s0_rdata = rom[s0_addr[15:2]];

    wire [3:0] ram_tag_o;
    ram u_ram (
        .clk(clk), .rst(rst),
        .we_i(s2_we), .addr_i(s2_addr - 32'h20000000),
        .data_i(s2_wdata), .data_o(s2_rdata),
        .tag_we_i(1'b0), .tag_i(4'b0), .tag_o(ram_tag_o)
    );

    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata),
        .m0_req_i(m0_req), .m0_we_i(m0_we), .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'b0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'b0), .m2_data_i(32'b0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'b0), .m3_data_i(32'b0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(32'b0), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(4'b0), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(32'b0), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(32'b0), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(32'b0), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold),
        .s6_addr_o(s6_addr), .s6_data_o(s6_wdata), .s6_data_i(32'b0),
        .s6_we_o(s6_we), .s6_clear_o(s6_clr), .s6_ptr_id_o(s6_pid)
    );

    tinyriscv dut (
        .clk(clk), .rst(rst),
        .fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0),
        .int_i(8'b0)
    );

    integer i, cyc, max_cyc, fd_tx, fd_mb, fd_ram;
    integer vcd_en, rereset_en;
    integer win_en_cycles, win_en_drop_cycles, win_lock_drop_cycles;
    reg     in_locked_window;
    reg     done_seen;
    reg [31:0] mbox_magic, mbox_done, mbox_fail;
    reg [4095:0] romfile, txfile, mbfile, ramfile, vcdfile;

    // Convenience taps for cycle-accurate independent transaction logging
    wire [31:0] ex_pc    = dut.ie_inst_addr_o;
    wire [31:0] ex_inst  = dut.ie_inst_o;
    wire [6:0]  ex_op    = ex_inst[6:0];
    wire        ex_is_ld = (ex_op == 7'h03);
    wire        ex_is_st = (ex_op == 7'h23);
    wire        ex_is_ls = ex_is_ld || ex_is_st;
    wire [4:0]  ex_rs1   = ex_inst[19:15];
    wire [4:0]  ex_rd    = ex_inst[11:7];
    wire [2:0]  ex_f3    = ex_inst[14:12];
    wire [31:0] ex_addr  = dut.check_addr;
    wire        ex_saf   = dut.safety_check_en;
    wire        ex_lck   = dut.safety_lock;
    wire        ex_frz   = dut.freeze;
    wire        ex_rej   = dut.reject;
    wire        ex_mchit = dut.mc_hit;
    wire        ex_mcstl = dut.mc_stall;
    wire        ex_fwe   = dut.final_reg_we;
    wire [4:0]  ex_fwad  = dut.final_reg_waddr;
    wire [31:0] ex_fwda  = dut.final_reg_wdata;
    wire        ex_trap  = dut.trap_take;

`ifdef BASE_MODE
    wire        ex_hpid   = 1'b0;
    wire        ex_stat   = 1'b0;
    wire        ex_pw     = 1'b0;
    wire [31:0] ex_orig   = 32'h0;
    wire [16:0] ex_ext    = 17'h0;
    wire [15:0] ex_ver    = 16'h0;
    wire [3:0]  ex_reas   = 4'h0;
    wire        ex_fnow   = 1'b0;
    wire        ex_regill = 1'b0;
    wire        ex_alloc  = 1'b0;
    wire        ex_free   = 1'b0;
    wire        ex_finop  = 1'b0;
    wire        ex_hfail  = 1'b0;
    wire [3:0]  ex_herr   = 4'h0;
`else
    wire        ex_hpid   = dut.has_pid[ex_rs1];
    wire        ex_stat   = dut.is_static[ex_rs1];
    wire        ex_pw     = dut.perm_w[ex_rs1];
    wire [31:0] ex_orig   = dut.origin[ex_rs1];
    wire [16:0] ex_ext    = dut.extent[ex_rs1];
    wire [15:0] ex_ver    = dut.version[ex_rs1];
    wire [3:0]  ex_reas   = dut.reason;
    wire        ex_fnow   = dut.fault_now;
    wire        ex_regill = dut.regobj_illegal;
    wire        ex_alloc  = dut.alloc_ex;
    wire        ex_free   = dut.free_ex;
    wire        ex_finop  = dut.finish_op;
    wire        ex_hfail  = dut.hfailed;
    wire [3:0]  ex_herr   = dut.hat_error_type;
`endif

    initial begin
        if (!$value$plusargs("ROM=%s", romfile)) $fatal(1, "ROM plusarg missing");
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 20000;
        if (!$value$plusargs("TXLOG=%s", txfile)) txfile = "tx.csv";
        if (!$value$plusargs("MBLOG=%s", mbfile)) mbfile = "mailbox.txt";
        if (!$value$plusargs("RAMDUMP=%s", ramfile)) ramfile = "ram_dump.hex";
        if (!$value$plusargs("RERESET=%d", rereset_en)) rereset_en = 1;
        vcd_en = 0;
        if ($test$plusargs("DUMP_VCD")) begin
            vcd_en = 1;
            $dumpfile("wave.vcd");
            $dumpvars(0, tb_r15_verify.clk, tb_r15_verify.rst,
                      tb_r15_verify.ex_pc, tb_r15_verify.ex_inst,
                      tb_r15_verify.ex_saf, tb_r15_verify.ex_lck,
                      tb_r15_verify.ex_addr, tb_r15_verify.ex_rej,
                      tb_r15_verify.ex_fnow, tb_r15_verify.ex_reas,
                      tb_r15_verify.m0_req, tb_r15_verify.m0_we,
                      tb_r15_verify.m0_addr, tb_r15_verify.m0_wdata,
                      tb_r15_verify.ex_fwe, tb_r15_verify.ex_fwad,
                      tb_r15_verify.ex_mchit, tb_r15_verify.ex_mcstl,
                      tb_r15_verify.ex_trap, tb_r15_verify.fault_o,
                      tb_r15_verify.fault_code_o, tb_r15_verify.fault_pc_o);
        end

        for (i = 0; i < 16384; i = i + 1) begin
            rom[i] = 32'h00000013;
            u_ram._ram[i] = 32'h00000000;
        end
        $readmemh(romfile, rom);

        fd_tx = $fopen(txfile, "w");
        $fdisplay(fd_tx, "cyc,pc,inst,op,f3,rs1,rd,saf,lck,frz,mc_hit,mc_stl,is_ls,is_st,addr,hpid,stat,pw,orig,ext,ver,rej,fnow,reas,herr,regill,alloc,free,finop,hfail,trap,m0_req,m0_we,m0_addr,m0_wdata,fwe,fwad,fwda");

        win_en_cycles = 0;
        win_en_drop_cycles = 0;
        win_lock_drop_cycles = 0;
        in_locked_window = 0;
        done_seen = 0;

        repeat (5) @(negedge clk);
        rst = 1;

        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(negedge clk);
            if (ex_saf && ex_lck) in_locked_window = 1;
            if (in_locked_window && !done_seen) begin
                win_en_cycles = win_en_cycles + 1;
                if (ex_saf !== 1'b1) win_en_drop_cycles = win_en_drop_cycles + 1;
                if (ex_lck !== 1'b1) win_lock_drop_cycles = win_lock_drop_cycles + 1;
            end

            // Log all load/store, security ops (0x0b), CSR ops (0x73), or any fault/trap event
            if (ex_is_ls || ex_op == 7'h0b || ex_op == 7'h73 || ex_fnow || ex_trap) begin
                $fdisplay(fd_tx, "%0d,%08x,%08x,%02x,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%08x,%0d,%0d,%0d,%08x,%05x,%04x,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%08x,%08x,%0d,%0d,%08x",
                    cyc, ex_pc, ex_inst, ex_op, ex_f3, ex_rs1, ex_rd,
                    ex_saf, ex_lck, ex_frz, ex_mchit, ex_mcstl,
                    ex_is_ls, ex_is_st, ex_addr,
                    ex_hpid, ex_stat, ex_pw, ex_orig, ex_ext, ex_ver,
                    ex_rej, ex_fnow, ex_reas, ex_herr, ex_regill,
                    ex_alloc, ex_free, ex_finop, ex_hfail, ex_trap,
                    m0_req, m0_we, m0_addr, m0_wdata,
                    ex_fwe, ex_fwad, ex_fwda);
            end

            // Check committed completion mailbox at 0x2000F000 (word index 0x3c00 = 15360)
            mbox_magic = u_ram._ram[15360];
            mbox_done  = u_ram._ram[15361];
            mbox_fail  = u_ram._ram[15362];
            if (mbox_done == 32'hDEADFACE) begin
                $display("R15_FW_FAIL cyc=%0d fail_code=0x%08x magic=0x%08x", cyc, mbox_fail, mbox_magic);
                done_seen = 1;
                cyc = max_cyc + 1;
            end else if (mbox_done == 32'hCAFEBABE) begin
                done_seen = 1;
                $display("R15_FW_DONE cyc=%0d magic=0x%08x fail=0x%08x win_cyc=%0d en_drop=%0d lck_drop=%0d",
                    cyc, mbox_magic, mbox_fail, win_en_cycles, win_en_drop_cycles, win_lock_drop_cycles);
                cyc = max_cyc + 1;
            end
        end

        $fclose(fd_tx);

        // Dump mailbox words [0..63]
        fd_mb = $fopen(mbfile, "w");
        for (i = 0; i < 64; i = i + 1) begin
            $fdisplay(fd_mb, "M%0d=%08x", i, u_ram._ram[15360 + i]);
        end
        $fdisplay(fd_mb, "WIN_CYCLES=%0d", win_en_cycles);
        $fdisplay(fd_mb, "WIN_EN_DROP=%0d", win_en_drop_cycles);
        $fdisplay(fd_mb, "WIN_LOCK_DROP=%0d", win_lock_drop_cycles);
        $fdisplay(fd_mb, "DONE_SEEN=%0d", done_seen);
        $fdisplay(fd_mb, "END_SAF=%0d", ex_saf);
        $fdisplay(fd_mb, "END_LCK=%0d", ex_lck);

        // Dump key sentinel & full RAM
        fd_ram = $fopen(ramfile, "w");
        for (i = 0; i < 16384; i = i + 1) begin
            $fdisplay(fd_ram, "%08x", u_ram._ram[i]);
        end
        $fclose(fd_ram);

        // Optional A5 re-reset verification: assert rst=0 and confirm safety_check_en & safety_lock clear to 0
        if (rereset_en) begin
            rst = 0;
            repeat (4) @(negedge clk);
            $fdisplay(fd_mb, "RERESET_SAF=%0d", ex_saf);
            $fdisplay(fd_mb, "RERESET_LCK=%0d", ex_lck);
            $display("R15_RERESET saf=%0d lck=%0d", ex_saf, ex_lck);
        end
        $fclose(fd_mb);

        if (!done_seen) begin
            $fatal(1, "R15_TIMEOUT max_cyc=%0d pc=%08x", max_cyc, dut.pc_pc_o);
        end
        if (mbox_done == 32'hDEADFACE) begin
            $fatal(1, "R15_FW_REPORTED_FAIL code=%08x", mbox_fail);
        end
        $finish;
    end
endmodule
