`timescale 1ns/1ps
`include "defines.v"

/* =========================================================================
 * Table VII Full-CPU Non-Intrusive Hardware Interrupt Latency Testbench
 *  - Real tinyriscv (BASE_MODE / SEHTAG V3 / SEHTAG V7) + rib + 64KB ram + 32KB rom
 *  - MMIO Hardware Timer & Synthetic Sensor Peripheral on RIB slave_3 (0x30000000)
 *  - Passive cycle-accurate capture of T0..T6 for EVERY interrupt (ZERO artificial delays)
 *  - Tracks req/resp/lost/dup/timeout/deadline_miss/xz/fault counts
 *  - Optional targeted VCD dump (+VCD=... +VCD_START_IRQ=... +VCD_END_IRQ=...)
 * ========================================================================= */
module tb_table7_irq;
    reg clk = 1'b0;
    reg rst = 1'b0;
    always #5 clk = ~clk; /* 100 MHz nominal clock (10 ns period) */

    /* CPU <-> RIB wires */
    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire        m0_req, m0_we, m0_tag_we;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] m1_addr, m1_rdata;
    wire        rib_hold;
    wire        fault_o;
    wire [3:0]  fault_code_o;
    wire [31:0] fault_pc_o;

    /* RIB slaves */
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

    /* 32 KB Instruction ROM (8,192 words) */
    reg [31:0] rom [0:8191];
    assign s0_rdata = rom[s0_addr[14:2]];

    /* 64 KB Data RAM at 0x20000000..0x2000FFFF */
    wire [3:0] ram_tag_o;
    ram u_ram (
        .clk(clk), .rst(rst),
        .we_i(s2_we), .addr_i(s2_addr - 32'h20000000), .data_i(s2_wdata), .data_o(s2_rdata),
        .tag_we_i(1'b0), .tag_i(4'h0), .tag_o(ram_tag_o)
    );

    /* Hardware Timer & Sensor Peripheral (RIB slave_3: 0x30000000) */
    reg        timer_armed;
    reg        timer_irq;
    reg [31:0] timer_cnt;
    reg [31:0] sensor_val;
    reg [31:0] target_irqs;
    reg [31:0] bg_checksum;
    reg [31:0] ring_ovf;
    reg [31:0] bg_iters;
    reg        fw_done;
    reg        fw_pass;

    wire [7:0] int_bus = {7'b0, timer_irq};

    /* Combinational MMIO read on s3 (note rib.v strips top nibble: s3_addr[7:0]) */
    always @(*) begin
        case (s3_addr[7:0])
            8'h04: s3_rdata = sensor_val;
            8'h0C: s3_rdata = target_irqs;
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

    /* Plusargs & runtime parameters */
    reg [1023:0] rom_path, csv_path, vcd_path, cfg_name, wl_name;
    reg [31:0]   isr_entry_pc, isr_body_pc, isr_mret_pc;
    integer      period, jitter, seed, max_cyc, timeout_cyc, deadline_cyc;
    integer      vcd_start_irq, vcd_end_irq, vcd_enabled, vcd_active;
    integer      csv_fd, i;

    /* Deterministic 32-bit xorshift PRNG for reproducible timer jitter */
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
                if (p < 40) p = 40;
                next_period = p;
            end
        end
    endfunction

    /* Per-IRQ non-intrusive tracking state */
    reg [63:0] cyc;
    reg        irq_in_flight;
    reg [31:0] cur_irq_id;
    reg [63:0] t0_cyc, t1_cyc, t2_cyc, t3_cyc, t4_cyc, t5e_cyc, t5b_cyc, t6m_cyc, t6r_cyc;
    reg        got_t1, got_t2, got_t3, got_t4, got_t5e, got_t5b, got_t6m;
    reg [31:0] saved_mepc;
    reg        t0_freeze, t0_life, t0_mcstall, t0_rib, t0_jump;
    reg [31:0] t0_inst, t0_pc;

    /* Global counters */
    integer req_cnt, resp_cnt, complete_cnt, lost_cnt, dup_cnt, timeout_cnt;
    integer deadline_miss_cnt, xz_cnt, fault_cnt;
    reg     in_isr_entry_seen;

    initial begin
        if (!$value$plusargs("ROM=%s", rom_path)) begin $display("ERR: missing +ROM"); $finish; end
        if (!$value$plusargs("CFG=%s", cfg_name)) cfg_name = "sehtag_v3";
        if (!$value$plusargs("WL=%s", wl_name)) wl_name = "wl0";
        if (!$value$plusargs("ISR_ENTRY=%h", isr_entry_pc)) isr_entry_pc = 32'h0;
        if (!$value$plusargs("ISR_BODY=%h", isr_body_pc)) isr_body_pc = 32'h0;
        if (!$value$plusargs("ISR_MRET=%h", isr_mret_pc)) isr_mret_pc = 32'h0;
        if (!$value$plusargs("TARGET_IRQS=%d", target_irqs)) target_irqs = 100;
        if (!$value$plusargs("PERIOD=%d", period)) period = 240;
        if (!$value$plusargs("JITTER=%d", jitter)) jitter = 40;
        if (!$value$plusargs("SEED=%d", seed)) seed = 10001;
        if (!$value$plusargs("MAXCYC=%d", max_cyc)) max_cyc = 50000000;
        if (!$value$plusargs("TIMEOUT_CYC=%d", timeout_cyc)) timeout_cyc = 2000;
        if (!$value$plusargs("DEADLINE_CYC=%d", deadline_cyc)) deadline_cyc = 120;
        if (!$value$plusargs("VCD_START_IRQ=%d", vcd_start_irq)) vcd_start_irq = -1;
        if (!$value$plusargs("VCD_END_IRQ=%d", vcd_end_irq)) vcd_end_irq = -1;

        csv_fd = 0;
        if ($value$plusargs("CSV=%s", csv_path)) begin
            csv_fd = $fopen(csv_path, "w");
            $fwrite(csv_fd, "irq_id,t0,t1,t2,t3,t4,t5_exec,t5_body,t6_mret,t6_resume,t0_freeze,t0_life,t0_mcstall,t0_rib,t0_jump,t0_pc,t0_inst,mepc\n");
        end

        vcd_enabled = 0; vcd_active = 0;
        if ($value$plusargs("VCD=%s", vcd_path)) begin
            vcd_enabled = 1;
            $dumpfile(vcd_path);
            $dumpvars(0, tb_table7_irq);
            if (vcd_start_irq >= 0) begin
                $dumpoff;
                vcd_active = 0;
            end else begin
                vcd_active = 1;
            end
        end

        for (i = 0; i < 8192; i = i + 1) rom[i] = 32'h00000013;
        $readmemh(rom_path, rom);

        timer_armed = 0; timer_irq = 0; timer_cnt = 10; sensor_val = 32'hA5A50001;
        bg_checksum = 0; ring_ovf = 0; bg_iters = 0; fw_done = 0; fw_pass = 0;
        prng_state = (seed == 0) ? 32'h13579BDF : seed;
        cyc = 0;
        irq_in_flight = 0; cur_irq_id = 0;
        req_cnt = 0; resp_cnt = 0; complete_cnt = 0; lost_cnt = 0; dup_cnt = 0;
        timeout_cnt = 0; deadline_miss_cnt = 0; xz_cnt = 0; fault_cnt = 0;
        got_t1 = 0; got_t2 = 0; got_t3 = 0; got_t4 = 0; got_t5e = 0; got_t5b = 0; got_t6m = 0;
        in_isr_entry_seen = 0;

        rst = 1'b0; repeat (4) @(negedge clk); rst = 1'b1;

        for (cyc = 1; cyc <= max_cyc; cyc = cyc + 1) begin
            @(posedge clk); #1;

            /* X/Z and hardware fault integrity check */
            if ((^{m0_req, m0_we, fault_o, dut.freeze, dut.clint_int_assert_o, dut.pc_pc_o}) === 1'bx)
                xz_cnt = xz_cnt + 1;
            if (fault_o === 1'b1)
                fault_cnt = fault_cnt + 1;

            /* MMIO peripheral writes on RIB slave_3 (0x30000000) */
            if (s3_we == `WriteEnable) begin
                case (s3_addr[7:0])
                    8'h00: begin
                        /* Timer IRQ ACK from ISR */
                        timer_irq <= 1'b0;
                    end
                    8'h08: begin
                        if (s3_wdata == 32'h1) begin
                            timer_armed <= 1'b1;
                            prng_state = next_rand(prng_state);
                            timer_cnt <= 32'd25 + (prng_state % 32'd37);
                        end else if (s3_wdata == 32'h2) begin
                            fw_done = 1'b1;
                            fw_pass = 1'b1;
                        end else if (s3_wdata == 32'hDEAD) begin
                            fw_done = 1'b1;
                            fw_pass = 1'b0;
                        end
                    end
                    8'h10: bg_checksum <= s3_wdata;
                    8'h14: ring_ovf    <= s3_wdata;
                    8'h18: bg_iters    <= s3_wdata;
                endcase
            end

            /* Targeted VCD window management */
            if (vcd_enabled && vcd_start_irq >= 0) begin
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
                        /* Previous IRQ did not finish before next tick -> lost/missed! */
                        lost_cnt = lost_cnt + 1;
                        prng_state = next_rand(prng_state);
                        timer_cnt <= next_period(prng_state);
                    end else begin
                        req_cnt = req_cnt + 1;
                        cur_irq_id = req_cnt;
                        sensor_val <= (req_cnt * 32'h00010003) ^ 32'hA5A50001;
                        timer_irq <= 1'b1;
                        irq_in_flight = 1'b1;
                        t0_cyc = cyc;
                        t1_cyc = 0; t2_cyc = 0; t3_cyc = 0; t4_cyc = 0;
                        t5e_cyc = 0; t5b_cyc = 0; t6m_cyc = 0; t6r_cyc = 0;
                        got_t1 = 0; got_t2 = 0; got_t3 = 0; got_t4 = 0;
                        got_t5e = 0; got_t5b = 0; got_t6m = 0;
                        saved_mepc = 32'h0;
                        t0_freeze  = dut.freeze;
                        t0_life    = dut.lifecycle;
                        t0_mcstall = dut.mc_stall;
                        t0_rib     = rib_hold;
                        t0_jump    = dut.ex_jump_flag_o;
                        t0_pc      = dut.ie_inst_addr_o;
                        t0_inst    = dut.ie_inst_o;
                        prng_state = next_rand(prng_state);
                        timer_cnt <= next_period(prng_state);
                    end
                end else begin
                    timer_cnt <= timer_cnt - 32'd1;
                end
            end

            /* Passive hardware event capture T1..T6 */
            if (irq_in_flight) begin
                /* T1: CLINT accepts async interrupt (transitions S_CSR_IDLE -> S_CSR_MEPC) */
                if (!got_t1 && dut.u_clint.csr_state == 5'b00100) begin
                    t1_cyc = cyc - 64'd1; /* accepted on posedge transitioning into S_CSR_MEPC */
                    saved_mepc = dut.u_clint.inst_addr;
                    got_t1 = 1'b1;
                end
                /* T2: CLINT asserts jump to mtvec */
                if (got_t1 && !got_t2 && dut.clint_int_assert_o == 1'b1 && dut.clint_int_addr_o == isr_entry_pc) begin
                    t2_cyc = cyc;
                    got_t2 = 1'b1;
                end
                /* T3: First ISR instruction fetched (pc_o == isr_entry_pc, strictly after T2 jump assert) */
                if (got_t2 && !got_t3 && (cyc > t2_cyc) && dut.pc_pc_o == isr_entry_pc) begin
                    t3_cyc = cyc;
                    got_t3 = 1'b1;
                end
                /* T4: First ISR instruction enters EX */
                if (got_t3 && !got_t4 && dut.ie_inst_addr_o == isr_entry_pc && !dut.freeze) begin
                    t4_cyc = cyc;
                    got_t4 = 1'b1;
                    resp_cnt = resp_cnt + 1;
                end
                /* T5_exec: First ISR instruction finishes EX */
                if (got_t4 && !got_t5e && (cyc > t4_cyc)) begin
                    t5e_cyc = cyc;
                    got_t5e = 1'b1;
                end
                /* T5_body: First ISR body instruction (post-prologue) enters EX */
                if (got_t4 && !got_t5b && dut.ie_inst_addr_o == isr_body_pc && !dut.freeze) begin
                    t5b_cyc = cyc;
                    got_t5b = 1'b1;
                    if ((t5b_cyc - t0_cyc) > deadline_cyc)
                        deadline_miss_cnt = deadline_miss_cnt + 1;
                end
                /* T6_mret: CLINT asserts return jump to saved_mepc */
                if (got_t5b && !got_t6m && dut.clint_int_assert_o == 1'b1 && dut.clint_int_addr_o == saved_mepc) begin
                    t6m_cyc = cyc;
                    got_t6m = 1'b1;
                end
                /* T6_resume: CPU fetches interrupted background PC (saved_mepc) */
                if (got_t6m && dut.pc_pc_o == saved_mepc) begin
                    t6r_cyc = cyc;
                    complete_cnt = complete_cnt + 1;
                    if (csv_fd != 0) begin
                        $fwrite(csv_fd, "%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%08x,%08x,%08x\n",
                            cur_irq_id, t0_cyc, t1_cyc, t2_cyc, t3_cyc, t4_cyc, t5e_cyc, t5b_cyc, t6m_cyc, t6r_cyc,
                            t0_freeze, t0_life, t0_mcstall, t0_rib, t0_jump, t0_pc, t0_inst, saved_mepc);
                    end
                    irq_in_flight = 1'b0;
                end

                /* Per-IRQ timeout detection */
                if (irq_in_flight && ((cyc - t0_cyc) > timeout_cyc)) begin
                    timeout_cnt = timeout_cnt + 1;
                    $display("IRQ_TIMEOUT id=%0d cyc=%0d t0=%0d got_t1=%0d got_t2=%0d got_t3=%0d got_t4=%0d got_t5b=%0d got_t6m=%0d pc=%08x mepc=%08x mstatus=%08x",
                        cur_irq_id, cyc, t0_cyc, got_t1, got_t2, got_t3, got_t4, got_t5b, got_t6m,
                        dut.pc_pc_o, dut.u_csr_reg.mepc, dut.u_csr_reg.mstatus);
                    irq_in_flight = 1'b0;
                    timer_irq <= 1'b0;
                    if (timeout_cnt >= 5) begin
                        $display("ABORT: >=5 IRQ timeouts");
                        $finish;
                    end
                end
            end else begin
                /* Detect unexpected duplicate EX execution of ISR entry when no IRQ is in flight */
                if (timer_armed && dut.ie_inst_addr_o == isr_entry_pc && !dut.freeze && !in_isr_entry_seen) begin
                    dup_cnt = dup_cnt + 1;
                    in_isr_entry_seen = 1'b1;
                end else if (dut.ie_inst_addr_o != isr_entry_pc) begin
                    in_isr_entry_seen = 1'b0;
                end
            end

            if (fw_done) begin
                /* Flush a few cycles and exit cleanly */
                if (csv_fd != 0) $fclose(csv_fd);
                $display("T7_SUMMARY cfg=%0s wl=%0s target=%0d req=%0d resp=%0d complete=%0d lost=%0d dup=%0d timeout=%0d deadline_miss=%0d xz=%0d faults=%0d ring_ovf=%0d bg_iters=%0d bg_chk=0x%08x fw_pass=%0d total_cyc=%0d",
                    cfg_name, wl_name, target_irqs, req_cnt, resp_cnt, complete_cnt,
                    lost_cnt, dup_cnt, timeout_cnt, deadline_miss_cnt, xz_cnt, fault_cnt,
                    ring_ovf, bg_iters, bg_checksum, fw_pass, cyc);
                $finish;
            end
        end

        if (csv_fd != 0) $fclose(csv_fd);
        $display("T7_MAXCYC_ABORT cfg=%0s wl=%0s target=%0d req=%0d resp=%0d complete=%0d lost=%0d dup=%0d timeout=%0d xz=%0d faults=%0d pc=%08x mstatus=%08x",
            cfg_name, wl_name, target_irqs, req_cnt, resp_cnt, complete_cnt,
            lost_cnt, dup_cnt, timeout_cnt, xz_cnt, fault_cnt, dut.pc_pc_o, dut.u_csr_reg.mstatus);
        $finish;
    end
endmodule
