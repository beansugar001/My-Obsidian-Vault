`timescale 1ns/1ps

// STRICTLY OFFLINE RTL-ONLY TESTBENCH (RUN_DESTRUCTIVE=1: *0x0 = 0xA5A55A5A)
// Instantiates the REAL reference `tinyriscv` + REAL `rib` + REAL `rom` modules
// to authentically observe hardware behavior on `sw 0xA5A55A5A, 0(zero)`.
module tb_null_write_rtl_only;
    reg clk = 0;
    reg rst = 0;
    always #5 clk = ~clk;

    // CPU <-> RIB
    wire [31:0] m0_addr_i, m0_data_i, m0_data_o;
    wire        m0_req_i, m0_we_i;
    wire [31:0] m1_addr_i, m1_data_o;
    wire        rib_hold_flag;
    wire [31:0] ra_val;

    // RIB -> Slave 0 (REAL rom.v at 0x0xxxxxxx)
    wire [31:0] s0_addr_o, s0_data_o, s0_data_i;
    wire        s0_we_o;

    // RIB -> Slave 2 (Mailbox SRAM at 0x2000F000..0x2000F0FF)
    wire [31:0] s2_addr_o, s2_data_o;
    wire        s2_we_o;
    reg  [31:0] s2_data_i;

    reg  [31:0] sram [0:63];
    integer i;
    integer park_off;
    integer trap_off;

`ifdef SEHTAG_CORE
    wire [3:0] m0_tag_i, m0_tag_o;
    wire       m0_tag_we_i;
    wire [3:0] s1_tag_o;
    wire       s1_tag_we_o;
    wire [31:0] s6_addr_o, s6_data_o, s6_ptr_id_o;
    wire        s6_we_o, s6_clear_o;
`endif

    tinyriscv u_cpu (
        .clk(clk),
        .rst(rst),
        .rib_ex_addr_o(m0_addr_i),
        .rib_ex_data_i(m0_data_o),
        .rib_ex_data_o(m0_data_i),
        .rib_ex_req_o(m0_req_i),
        .rib_ex_we_o(m0_we_i),
`ifdef SEHTAG_CORE
        .rib_ex_tag_o(m0_tag_i),
        .rib_ex_tag_i(m0_tag_o),
        .rib_ex_tag_we_o(m0_tag_we_i),
`endif
        .rib_pc_addr_o(m1_addr_i),
        .rib_pc_data_i(m1_data_o),
        .jtag_reg_addr_i(5'd1),
        .jtag_reg_data_i(32'b0),
        .jtag_reg_we_i(1'b0),
        .jtag_reg_data_o(ra_val),
        .rib_hold_flag_i(rib_hold_flag),
        .jtag_halt_flag_i(1'b0),
        .jtag_reset_flag_i(1'b0),
        .int_i(8'b0)
    );

    rib u_rib (
        .clk(clk),
        .rst(rst),
        .m0_addr_i(m0_addr_i),
        .m0_data_i(m0_data_i),
        .m0_data_o(m0_data_o),
        .m0_req_i(m0_req_i),
        .m0_we_i(m0_we_i),
`ifdef SEHTAG_CORE
        .m0_tag_i(m0_tag_i),
        .m0_tag_o(m0_tag_o),
        .m0_tag_we_i(m0_tag_we_i),
`endif
        .m1_addr_i(m1_addr_i),
        .m1_data_i(32'b0),
        .m1_data_o(m1_data_o),
        .m1_req_i(1'b1),
        .m1_we_i(1'b0),
        .m2_addr_i(32'b0),
        .m2_data_i(32'b0),
        .m2_data_o(),
        .m2_req_i(1'b0),
        .m2_we_i(1'b0),
        .m3_addr_i(32'b0),
        .m3_data_i(32'b0),
        .m3_data_o(),
        .m3_req_i(1'b0),
        .m3_we_i(1'b0),
        .s0_addr_o(s0_addr_o),
        .s0_data_o(s0_data_o),
        .s0_data_i(s0_data_i),
        .s0_we_o(s0_we_o),
        .s1_addr_o(),
        .s1_data_o(),
        .s1_data_i(32'b0),
        .s1_we_o(),
`ifdef SEHTAG_CORE
        .s1_tag_o(s1_tag_o),
        .s1_tag_i(4'b0),
        .s1_tag_we_o(s1_tag_we_o),
`endif
        .s2_addr_o(s2_addr_o),
        .s2_data_o(s2_data_o),
        .s2_data_i(s2_data_i),
        .s2_we_o(s2_we_o),
        .s3_addr_o(),
        .s3_data_o(),
        .s3_data_i(32'b0),
        .s3_we_o(),
        .s4_addr_o(),
        .s4_data_o(),
        .s4_data_i(32'b0),
        .s4_we_o(),
        .s5_addr_o(),
        .s5_data_o(),
        .s5_data_i(32'b0),
        .s5_we_o(),
`ifdef SEHTAG_CORE
        .s6_addr_o(s6_addr_o),
        .s6_data_o(s6_data_o),
        .s6_data_i(32'b0),
        .s6_we_o(s6_we_o),
        .s6_clear_o(s6_clear_o),
        .s6_ptr_id_o(s6_ptr_id_o),
`endif
        .hold_flag_o(rib_hold_flag)
    );

    rom u_rom (
        .clk(clk),
        .rst(rst),
        .we_i(s0_we_o),
        .addr_i(s0_addr_o),
        .data_i(s0_data_o),
        .data_o(s0_data_i)
    );

    always @* begin
        if (s2_addr_o >= 32'h0000F000 && s2_addr_o < 32'h0000F100 && s2_addr_o[1:0] == 2'b00) begin
            s2_data_i = sram[s2_addr_o[7:2]];
        end else begin
            s2_data_i = 32'h00000000;
        end
    end

    always @(posedge clk) begin
        if (rst && s2_we_o) begin
            if (s2_addr_o >= 32'h0000F000 && s2_addr_o < 32'h0000F100 && s2_addr_o[1:0] == 2'b00) begin
                sram[s2_addr_o[7:2]] <= s2_data_o;
            end
        end
    end

    initial begin
        if (!$value$plusargs("trap=%h", trap_off)) $fatal(1, "Missing +trap=");
        if (!$value$plusargs("park=%h", park_off)) $fatal(1, "Missing +park=");

        for (i = 0; i < 64; i = i + 1) sram[i] = 32'h00000000;
        for (i = 0; i < 4096; i = i + 1) u_rom._rom[i] = 32'h00000013;
        $readmemh("null_write_rtl_only.hex", u_rom._rom);

        repeat (5) @(negedge clk);
        rst = 1;

        repeat (1500) @(negedge clk);

        for (i = 0; i < 10; i = i + 1) begin
            $display("NW_MAILBOX[%02d]=0x%08x", i, sram[i]);
        end
        $display("ROM0_OBSERVED=0x%08x", u_rom._rom[0]);
        $display("FINAL_PC=0x%08x", m1_addr_i);
        $display("FINAL_RA=0x%08x", ra_val);

        if (sram[0] !== 32'h4E573531 || sram[9] !== 32'h4E573532) begin
            $fatal(1, "FAIL null_write_rtl_only did not complete");
        end
        if (sram[2] !== 32'h00000497) begin
            $fatal(1, "FAIL word0_before=0x%08x expected 0x00000497", sram[2]);
        end
        if (sram[7] !== sram[6]) begin
            $fatal(1, "FAIL mtvec not restored");
        end
        if (ra_val !== park_off) begin
            $fatal(1, "FAIL ra guard mismatch: ra=0x%08x park=0x%08x", ra_val, park_off);
        end

`ifdef SEHTAG_CORE
        $display("PASS: Repo_Fanglongrui SEHTAG core (real rib+rom) - null_write_rtl_only observed: before=0x%08x after=0x%08x rom0=0x%08x trap_cnt=%0d mcause=0x%08x",
                 sram[2], sram[3], u_rom._rom[0], sram[4], sram[5]);
`else
        $display("PASS: tinyriscv-master reference core (real rib+rom) - null_write_rtl_only observed: before=0x%08x after=0x%08x rom0=0x%08x trap_cnt=%0d mcause=0x%08x",
                 sram[2], sram[3], u_rom._rom[0], sram[4], sram[5]);
`endif
        $finish;
    end
endmodule
