`timescale 1ns/1ps
`include "defines.v"

/* =========================================================================
 * Table VII Joint Full-CPU IRQ + 7-Class Controlled Fault Testbench
 *  - Real tinyriscv (BASE_MODE / SEHTAG V7 / SEHTAG V3) + rib + 64KB ram + 32KB rom
 *  - Passive cycle-accurate capture of:
 *      (1) EVERY Timer IRQ: T0..T6 (T0->T4, T0->T5_body, T0->T6_resume, lost/dup/timeout/deadline_miss)
 *      (2) The 1 Controlled Fault Event (when FAULT_CASE != 0):
 *            f_start_cyc   : faulting instruction enters EX (at FAULT_PC)
 *            f_alarm_cyc   : first hardware alarm (fault_o || fault_now || tcu_illegal_op)
 *            f_entry_cyc   : first valid handler instruction enters EX (at FAULT_ENTRY_PC)
 *            f_recov_cyc   : first post-fault recovery marker instruction enters EX (at FAULT_RECOV_PC)
 *            f_hw_code     : hardware fault_code_o (for HAT/MC traps)
 *            f_hw_mcause   : hardware CSR mcause (for CLINT/TCU traps)
 *            f_irq_overlap : whether a timer IRQ arrived during [f_start_cyc, f_recov_cyc]
 *  - Supports compact histogram-only mode (NO_CSV=1) or full per-IRQ CSV (+CSV=...)
 *  - Supports targeted VCD dump around fault window (+VCD_FAULT=1) or IRQ window (+VCD_START_IRQ=...)
 * ========================================================================= */
module tb_table7_joint;
    reg clk = 1'b0;
    reg rst = 1'b0;
    always #5 clk = ~clk; /* 100 MHz nominal clock */

    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire        m0_req, m0_we, m0_tag_we;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] m1_addr, m1_rdata;
    wire        rib_hold;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    wire [31:0] s0_addr, s0_wdata, s0_rdata;
    wire        s0_we;
    wire [31:0] s1_addr, s1_wdata;
    wire        s1_we, s1_tag_we;
    wire [3:0]  s1_tag_o;
    wire [31:0] s2_addr, s2_wdata, s2_rdata;
    wire        s2_we;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    reg  [31:0] s3_rdata;
    wire        s3_we, s4_we, s5_we, s6_we, s6_clr;

    reg [31:0] rom [0:8191];
    assign s0_rdata = rom[s0_addr[14:2]];

    wire [3:0] ram_tag_o;
    ram u_ram (
        .clk(clk), .rst(rst),
        .we_i(s2_we), .addr_i(s2_addr - 32'h20000000), .data_i(s2_wdata), .data_o(s2_rdata),
        .tag_we_i(1'b0), .tag_i(4'h0), .tag_o(ram_tag_o)
    );

    reg        timer_armed;
    reg        timer_irq;
    reg [31:0] timer_cnt;
    reg [31:0] sensor_val;
    reg [31:0] target_irqs;
    reg [31:0] inject_at_irq;
    reg [31:0] bg_checksum;
    reg [31:0] bg_movavg;
    reg [31:0] bg_iters;
    reg [31:0] fault_handled_mmio;
    reg        fw_done;
    reg        fw_pass;

    wire [7:0] int_bus = {7'b0, timer_irq};

    always @(*) begin
        case (s3_addr[7:0])
            8'h04: s3_rdata = sensor_val;
            8'h0C: s3_rdata = target_irqs;
            8'h1C: s3_rdata = inject_at_irq;
            default: s3_rdata = 32'h0;
        endcase
    end

    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(32'h0), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(4'h0), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(s3_rdata), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(32'h0), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(32'h0), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold),
        .s6_addr_o(s6_addr), .s6_data_o(s6_wdata), .s6_data_i(32'h0), .s6_we_o(s6_we),
        .s6_clear_o(s6_clr), .s6_ptr_id_o(s6_pid)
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
        .int_i(int_bus)
    );

    reg [1023:0] rom_path, csv_path, vcd_path, cfg_name, scene_name;
    reg [31:0]   isr_entry_pc, isr_body_pc, isr_mret_pc;
    reg [31:0]   fault_pc, fault_recov_pc, fault_hat_entry_pc, fault_tcu_entry_pc;
    integer      period, jitter, seed, timeout_cyc, deadline_cyc;
    reg [63:0]   max_cyc;
    integer      vcd_fault_only, vcd_start_irq, vcd_end_irq, vcd_enabled, vcd_active;
    integer      csv_fd, i;

    /* PRNG for reproducible timer jitter */
    reg [31:0] prng_state;
    function [31:0] next_rand;
        input [31:0] s;
        reg [31:0] x;
        begin
            x = s;
            x = x ^ (x << 13);
            x = x ^ (x >> 17);
            x = x ^ (x << 5);
            next_rand = (x == 32'h0) ? 32'h12345678 : x;
        end
    endfunction

    function [31:0] next_period;
        input [31:0] r;
        integer span, delta, p;
        begin
            if (jitter <= 0) begin
                next_period = period;
            end else begin
                span = (2 * jitter) + 1;
                delta = (r % span) - jitter;
                p = period + delta;
                if (p < 80) p = 80;
                next_period = p;
            end
        end
    endfunction

    /* Per-IRQ tracking */
    reg [63:0] cyc;
    reg        irq_in_flight;
    reg [31:0] cur_irq_id;
    reg [63:0] t0_cyc, t1_cyc, t2_cyc, t3_cyc, t4_cyc, t5b_cyc, t6m_cyc, t6r_cyc;
    reg        got_t1, got_t2, got_t3, got_t4, got_t5b, got_t6m;
    reg [31:0] saved_mepc;
    reg        t0_freeze, t0_life, t0_mcstall, t0_rib;
    reg [31:0] t0_pc, t0_inst;

    /* Exact latency histograms (0..255 cycles) for lossless nearest-rank quantiles even without CSV */
    integer hist_t4 [0:255];
    integer hist_t5 [0:255];
    integer hist_t4_ovf, hist_t5_ovf;
    integer max_t4_val, max_t5_val, max_t5_irq_id;
    reg [31:0] max_t5_pc, max_t5_inst;
    reg [3:0]  max_t5_flags;

    /* Per-Fault non-intrusive tracking */
    reg        f_seen_start, f_seen_alarm, f_seen_entry, f_seen_recov;
    reg        f_irq_overlap;
    reg [63:0] f_start_cyc, f_alarm_cyc, f_entry_cyc, f_recov_cyc;
    reg [3:0]  f_hw_code;
    reg [31:0] f_hw_mcause, f_entry_pc_seen;
    integer    f_tcu_cnt, f_hat_cnt;

    /* Global counters */
    integer req_cnt, resp_cnt, complete_cnt, lost_cnt, dup_cnt, timeout_cnt;
    integer deadline_miss_cnt, xz_cnt, fault_cnt;
    integer d4, d5;

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: missing +ROM"); $finish; end
        if (!$value$plusargs("CFG=%s", cfg_name)) cfg_name = "sehtag_v7";
        if (!$value$plusargs("SCENE=%s", scene_name)) scene_name = "normal";
        if (!$value$plusargs("ISR_ENTRY=%h", isr_entry_pc)) isr_entry_pc = 32'h0;
        if (!$value$plusargs("ISR_BODY=%h", isr_body_pc)) isr_body_pc = 32'h0;
        if (!$value$plusargs("ISR_MRET=%h", isr_mret_pc)) isr_mret_pc = 32'h0;
        if (!$value$plusargs("FAULT_PC=%h", fault_pc)) fault_pc = 32'hFFFFFFFF;
        if (!$value$plusargs("FAULT_RECOV=%h", fault_recov_pc)) fault_recov_pc = 32'hFFFFFFFF;
        if (!$value$plusargs("FAULT_HAT_ENTRY=%h", fault_hat_entry_pc)) fault_hat_entry_pc = 32'hFFFFFFFF;
        if (!$value$plusargs("FAULT_TCU_ENTRY=%h", fault_tcu_entry_pc)) fault_tcu_entry_pc = 32'hFFFFFFFF;
        if (!$value$plusargs("TARGET_IRQS=%d", target_irqs)) target_irqs = 100;
        if (!$value$plusargs("INJECT_AT_IRQ=%d", inject_at_irq)) inject_at_irq = 5;
        if (!$value$plusargs("PERIOD=%d", period)) period = 200;
        if (!$value$plusargs("JITTER=%d", jitter)) jitter = 35;
        if (!$value$plusargs("SEED=%d", seed)) seed = 10001;
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 64'd50000000;
        if (!$value$plusargs("TIMEOUT_CYC=%d", timeout_cyc)) timeout_cyc = 2000;
        if (!$value$plusargs("DEADLINE_CYC=%d", deadline_cyc)) deadline_cyc = 180;
        if (!$value$plusargs("VCD_FAULT=%d", vcd_fault_only)) vcd_fault_only = 0;
        if (!$value$plusargs("VCD_START_IRQ=%d", vcd_start_irq)) vcd_start_irq = -1;
        if (!$value$plusargs("VCD_END_IRQ=%d", vcd_end_irq)) vcd_end_irq = -1;

        csv_fd = 0;
        if ($value$plusargs("CSV=%s", csv_path)) begin
            csv_fd = $fopen(csv_path, "w");
            $fwrite(csv_fd, "irq_id,t0,t4,t5_body,t6_resume,lat_t4,lat_t5,t0_freeze,t0_life,t0_mcstall,t0_rib,t0_pc\n");
        end

        vcd_enabled = 0; vcd_active = 0;
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            vcd_enabled = 1;
            $dumpfile(vcd_path);
            $dumpvars(0, clk, rst, dut.ie_inst_addr_o, dut.ie_inst_o, m1_addr,
                      timer_irq, dut.clint_int_assert_o, dut.clint_int_addr_o,
                      fault_o, fault_code_o, fault_pc_o, dut.freeze, dut.mc_stall,
                      dut.mc_hit, dut.tcu_illegal_op, dut.trap_take, dut.fault_now,
                      dut.u_csr_reg.mcause, dut.u_csr_reg.mepc, dut.u_csr_reg.mstatus,
                      dut.u_regs.regs[30], dut.u_regs.regs[31], m0_req, m0_we);
            if (vcd_fault_only || vcd_start_irq >= 0) begin
                $dumpoff;
                vcd_active = 0;
            end else begin
                vcd_active = 1;
            end
        end

        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);
        for (i = 0; i < 32; i = i + 1) dut.u_regs.regs[i] = 32'h0;
        for (i = 0; i < 256; i = i + 1) begin hist_t4[i] = 0; hist_t5[i] = 0; end
        hist_t4_ovf = 0; hist_t5_ovf = 0;
        max_t4_val = 0; max_t5_val = 0; max_t5_irq_id = 0;
        max_t5_pc = 0; max_t5_inst = 0; max_t5_flags = 0;

        timer_armed = 0; timer_irq = 0; timer_cnt = 10; sensor_val = 32'hA5A50001;
        bg_checksum = 0; bg_movavg = 0; bg_iters = 0; fault_handled_mmio = 0;
        fw_done = 0; fw_pass = 0;
        prng_state = (seed == 0) ? 32'h13579BDF : seed;
        cyc = 0;
        irq_in_flight = 0; cur_irq_id = 0;
        req_cnt = 0; resp_cnt = 0; complete_cnt = 0; lost_cnt = 0; dup_cnt = 0;
        timeout_cnt = 0; deadline_miss_cnt = 0; xz_cnt = 0; fault_cnt = 0;
        got_t1 = 0; got_t2 = 0; got_t3 = 0; got_t4 = 0; got_t5b = 0; got_t6m = 0;

        f_seen_start = 0; f_seen_alarm = 0; f_seen_entry = 0; f_seen_recov = 0;
        f_irq_overlap = 0;
        f_start_cyc = 0; f_alarm_cyc = 0; f_entry_cyc = 0; f_recov_cyc = 0;
        f_hw_code = 4'h0; f_hw_mcause = 32'h0; f_entry_pc_seen = 32'h0;
        f_tcu_cnt = 0; f_hat_cnt = 0;

        rst = 1'b0; repeat (4) @(negedge clk); rst = 1'b1;

        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;

            if ((^{m0_req, m0_we, fault_o, dut.freeze, dut.clint_int_assert_o, dut.pc_pc_o}) === 1'bx)
                xz_cnt = xz_cnt + 1;
            if (fault_o === 1'b1) begin fault_cnt = fault_cnt + 1; $display("NORMAL_OBSERVATION cycle=%d code=%h pc=%h",cyc,fault_code_o,fault_pc_o); end

            /* Fault trigger-window VCD arming: turn on when t6==0xF001, turn off 30 cycles after recovery */
            if (vcd_enabled && vcd_fault_only) begin
                if (!vcd_active && dut.u_regs.regs[31] === 32'h0000F001) begin
                    $dumpon;
                    vcd_active = 1;
                end else if (vcd_active && f_seen_recov && (cyc > f_recov_cyc + 64'd20)) begin
                    $dumpoff;
                    vcd_active = 0;
                end
            end

            /* Passive Fault-Event Capture (1 controlled fault per scenario) */
            if (fault_pc !== 32'hFFFFFFFF) begin
                if (!f_seen_start && dut.ie_inst_addr_o === fault_pc) begin
                    f_seen_start = 1;
                    f_start_cyc = cyc;
                end
                if (f_seen_start && !f_seen_recov) begin
                    if (timer_irq || irq_in_flight) f_irq_overlap = 1;
                    if (!f_seen_alarm) begin
`ifndef BASE_MODE
                        if (dut.fault_now || fault_o) begin
                            f_seen_alarm = 1;
                            f_alarm_cyc = cyc;
                            f_hat_cnt = f_hat_cnt + 1;
                        end else if (dut.tcu_illegal_op) begin
                            f_seen_alarm = 1;
                            f_alarm_cyc = cyc;
                            f_tcu_cnt = f_tcu_cnt + 1;
                        end
`endif
                    end
                    if (fault_o && f_hw_code == 4'h0) f_hw_code = fault_code_o;
                    /* First valid handler instruction enters EX (either mtvec/isr_entry when t5!=0 or fault_hat/tcu_entry) */
                    if (!f_seen_entry && (cyc > f_start_cyc) && !dut.freeze) begin
                        if ((dut.ie_inst_addr_o === isr_entry_pc && (dut.u_regs.regs[30] !== 32'h0 || dut.u_csr_reg.mcause === 32'd5)) ||
                            dut.ie_inst_addr_o === fault_hat_entry_pc ||
                            dut.ie_inst_addr_o === fault_tcu_entry_pc) begin
                            f_seen_entry = 1;
                            f_entry_cyc = cyc;
                            f_entry_pc_seen = dut.ie_inst_addr_o;
                            f_hw_mcause = dut.u_csr_reg.mcause;
                        end
                    end
                    /* First post-fault recovery marker instruction enters EX */
                    if (f_seen_entry && !f_seen_recov && dut.ie_inst_addr_o === fault_recov_pc && !dut.freeze) begin
                        f_seen_recov = 1;
                        f_recov_cyc = cyc;
                        if (f_hw_code == 4'h0 && fault_o) f_hw_code = fault_code_o;
                    end
                end
            end

            /* MMIO peripheral writes on RIB slave_3 (0x30000000) */
            if (s3_we == `WriteEnable) begin
                case (s3_addr[7:0])
                    8'h00: timer_irq <= 1'b0;
                    8'h08: begin
                        if (s3_wdata == 32'h1) begin
                            timer_armed <= 1'b1;
                            prng_state = next_rand(prng_state);
                            timer_cnt <= (jitter > 0) ? (32'd35 + (prng_state % 32'd37)) : period;
                        end else if (s3_wdata == 32'h2) begin
                            fw_done = 1'b1;
                            fw_pass = 1'b1;
                        end else if (s3_wdata == 32'hDEAD) begin
                            fw_done = 1'b1;
                            fw_pass = 1'b0;
                        end
                    end
                    8'h10: bg_checksum        <= s3_wdata;
                    8'h14: bg_movavg          <= s3_wdata;
                    8'h18: bg_iters           <= s3_wdata;
                    8'h20: fault_handled_mmio <= s3_wdata;
                endcase
            end

            /* Targeted IRQ VCD window */
            if (vcd_enabled && !vcd_fault_only && vcd_start_irq >= 0) begin
                if (!vcd_active && (req_cnt + 1 >= vcd_start_irq) && (req_cnt + 1 <= vcd_end_irq) && timer_cnt <= 20) begin
                    $dumpon;
                    vcd_active = 1;
                end else if (vcd_active && (complete_cnt > vcd_end_irq)) begin
                    $dumpoff;
                    vcd_active = 0;
                end
            end

            /* Hardware timer countdown & IRQ assertion (T0) */
            if (timer_armed && (req_cnt < target_irqs)) begin
                if (timer_cnt == 32'd0) begin
                    if (irq_in_flight || timer_irq) begin
                        lost_cnt = lost_cnt + 1;
                        prng_state = next_rand(prng_state);
                        timer_cnt <= next_period(prng_state);
                    end else begin
                        req_cnt = req_cnt + 1;
                        cur_irq_id = req_cnt;
                        sensor_val <= ((req_cnt * 32'h00010003) ^ 32'h0000A5A5) & 32'h0000FFFF;
                        timer_irq <= 1'b1;
                        irq_in_flight = 1'b1;
                        t0_cyc = cyc;
                        t1_cyc = 0; t2_cyc = 0; t3_cyc = 0; t4_cyc = 0;
                        t5b_cyc = 0; t6m_cyc = 0; t6r_cyc = 0;
                        got_t1 = 0; got_t2 = 0; got_t3 = 0; got_t4 = 0; got_t5b = 0; got_t6m = 0;
                        saved_mepc = 32'h0;
                        t0_freeze  = dut.freeze;
`ifndef BASE_MODE
                        t0_life    = dut.lifecycle;
                        t0_mcstall = dut.mc_stall;
`else
                        t0_life    = 1'b0;
                        t0_mcstall = 1'b0;
`endif
                        t0_rib     = rib_hold;
                        t0_pc      = dut.ie_inst_addr_o;
                        t0_inst    = dut.ie_inst_o;
                        prng_state = next_rand(prng_state);
                        timer_cnt <= next_period(prng_state);
                    end
                end else begin
                    timer_cnt <= timer_cnt - 32'd1;
                end
            end

            /* Passive IRQ event capture T1..T6 */
            if (irq_in_flight) begin
                if (!got_t1 && dut.u_clint.csr_state == 5'b00100) begin
                    t1_cyc = cyc - 64'd1;
                    saved_mepc = dut.u_clint.inst_addr;
                    got_t1 = 1'b1;
                end
                if (got_t1 && !got_t2 && dut.clint_int_assert_o == 1'b1 && dut.clint_int_addr_o == isr_entry_pc) begin
                    t2_cyc = cyc;
                    got_t2 = 1'b1;
                end
                if (got_t2 && !got_t3 && (cyc > t2_cyc) && dut.pc_pc_o == isr_entry_pc) begin
                    t3_cyc = cyc;
                    got_t3 = 1'b1;
                end
                if (got_t3 && !got_t4 && dut.ie_inst_addr_o == isr_entry_pc && !dut.freeze) begin
                    t4_cyc = cyc;
                    got_t4 = 1'b1;
                    resp_cnt = resp_cnt + 1;
                end
                if (got_t4 && !got_t5b && dut.ie_inst_addr_o == isr_body_pc && !dut.freeze) begin
                    t5b_cyc = cyc;
                    got_t5b = 1'b1;
                    if ((t5b_cyc - t0_cyc) > deadline_cyc)
                        deadline_miss_cnt = deadline_miss_cnt + 1;
                end
                if (got_t5b && !got_t6m && dut.clint_int_assert_o == 1'b1 && dut.clint_int_addr_o == saved_mepc) begin
                    t6m_cyc = cyc;
                    got_t6m = 1'b1;
                end
                if (got_t6m && dut.pc_pc_o == saved_mepc) begin
                    t6r_cyc = cyc;
                    complete_cnt = complete_cnt + 1;
                    d4 = t4_cyc - t0_cyc;
                    d5 = t5b_cyc - t0_cyc;
                    if (d4 >= 0 && d4 < 256) hist_t4[d4] = hist_t4[d4] + 1; else hist_t4_ovf = hist_t4_ovf + 1;
                    if (d5 >= 0 && d5 < 256) hist_t5[d5] = hist_t5[d5] + 1; else hist_t5_ovf = hist_t5_ovf + 1;
                    if (d4 > max_t4_val) max_t4_val = d4;
                    if (d5 > max_t5_val) begin
                        max_t5_val = d5;
                        max_t5_irq_id = cur_irq_id;
                        max_t5_pc = t0_pc;
                        max_t5_inst = t0_inst;
                        max_t5_flags = {t0_freeze, t0_life, t0_mcstall, t0_rib};
                    end
                    if (csv_fd != 0) begin
                        $fwrite(csv_fd, "%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%08x\n",
                            cur_irq_id, t0_cyc, t4_cyc, t5b_cyc, t6r_cyc, d4, d5,
                            t0_freeze, t0_life, t0_mcstall, t0_rib, t0_pc);
                    end
                    irq_in_flight = 1'b0;
                end

                if (irq_in_flight && ((cyc - t0_cyc) > timeout_cyc)) begin
                    timeout_cnt = timeout_cnt + 1;
                    $display("IRQ_TIMEOUT id=%0d cyc=%0d t0=%0d got_t1=%0d got_t4=%0d got_t5b=%0d pc=%08x mstatus=%08x",
                        cur_irq_id, cyc, t0_cyc, got_t1, got_t4, got_t5b, dut.pc_pc_o, dut.u_csr_reg.mstatus);
                    irq_in_flight = 1'b0;
                    timer_irq <= 1'b0;
                    if (timeout_cnt >= 5) begin $display("ABORT: >=5 timeouts"); $finish; end
                end
            end

            if (fw_done) begin
                if (csv_fd != 0) $fclose(csv_fd);
                $display("T7_JOINT_SUMMARY cfg=%0s scene=%0s target=%0d req=%0d resp=%0d complete=%0d lost=%0d dup=%0d timeout=%0d deadline_miss=%0d xz=%0d faults=%0d fault_handled=%0d bg_iters=%0d bg_chk=0x%08x bg_avg=%0d fw_pass=%0d total_cyc=%0d max_t4=%0d max_t5=%0d max_t5_id=%0d max_t5_pc=0x%08x max_t5_flags=0x%01x",
                    cfg_name, scene_name, target_irqs, req_cnt, resp_cnt, complete_cnt,
                    lost_cnt, dup_cnt, timeout_cnt, deadline_miss_cnt, xz_cnt, fault_cnt,
                    fault_handled_mmio, bg_iters, bg_checksum, bg_movavg, fw_pass, cyc,
                    max_t4_val, max_t5_val, max_t5_irq_id, max_t5_pc, max_t5_flags);
                $display("T7_FAULT_EVENT scene=%0s entered=%0d recovered=%0d f_start=%0d f_alarm=%0d f_entry=%0d f_recov=%0d entry_lat=%0d recov_lat=%0d alarm_to_entry=%0d hw_code=0x%01x hw_mcause=0x%08x entry_pc=0x%08x overlap=%0d hat_cnt=%0d tcu_cnt=%0d",
                    scene_name, f_seen_entry, f_seen_recov,
                    f_start_cyc, f_alarm_cyc, f_entry_cyc, f_recov_cyc,
                    (f_seen_entry ? (f_entry_cyc - f_start_cyc) : 64'd0),
                    (f_seen_recov ? (f_recov_cyc - f_start_cyc) : 64'd0),
                    (f_seen_entry && f_seen_alarm ? (f_entry_cyc - f_alarm_cyc) : 64'd0),
                    f_hw_code, f_hw_mcause, f_entry_pc_seen, f_irq_overlap, f_hat_cnt, f_tcu_cnt);
                /* Emit exact non-zero histogram bins for T0->T4 and T0->T5_body */
                for (i = 0; i < 256; i = i + 1) begin
                    if (hist_t4[i] > 0) $display("HIST_T4 %0d %0d", i, hist_t4[i]);
                end
                if (hist_t4_ovf > 0) $display("HIST_T4_OVF %0d", hist_t4_ovf);
                for (i = 0; i < 256; i = i + 1) begin
                    if (hist_t5[i] > 0) $display("HIST_T5 %0d %0d", i, hist_t5[i]);
                end
                if (hist_t5_ovf > 0) $display("HIST_T5_OVF %0d", hist_t5_ovf);
                $finish;
            end
        end

        if (csv_fd != 0) $fclose(csv_fd);
        $display("T7_MAXCYC_ABORT cfg=%0s scene=%0s req=%0d complete=%0d pc=0x%08x mstatus=0x%08x f_start=%0d f_entry=%0d f_recov=%0d",
            cfg_name, scene_name, req_cnt, complete_cnt, dut.pc_pc_o, dut.u_csr_reg.mstatus,
            f_seen_start, f_seen_entry, f_seen_recov);
        $finish;
    end
endmodule
