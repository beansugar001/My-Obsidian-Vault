`timescale 1ns/1ps
`include "defines.v"

module tb_cy63300_batch2;
    reg clk = 0;
    reg rst = 0;
    always #10 clk = ~clk;

    wire [31:0] m0_addr, m0_wdata, m0_rdata;
    wire m0_req, m0_we;
    wire [31:0] m1_addr, m1_wdata, m1_rdata;
    wire m1_req, m1_we;

    wire [31:0] s0_addr, s0_wdata;
    wire s0_we;
    reg  [31:0] s0_rdata;

    wire [31:0] s1_addr, s1_wdata;
    wire s1_we;
    reg  [31:0] s1_rdata;

    wire [31:0] s2_addr, s2_wdata;
    wire s2_we;
    reg  [31:0] s2_rdata;

    wire [31:0] s3_addr, s3_wdata;
    wire s3_we;
    reg  [31:0] s3_rdata;

    wire [31:0] s4_addr, s4_wdata;
    wire s4_we;
    wire [31:0] s4_rdata = 32'h0;

    wire [31:0] s5_addr, s5_wdata;
    wire s5_we;
    wire [31:0] s5_rdata = 32'h0;

    wire rib_hold;
    wire jtag_halt = 1'b0;

    reg [31:0] rom_mem [0:16383];   // up to 16 KiB
    reg [31:0] ram_mem [0:16383];  // 64 KiB
    reg [31:0] gpio_regs [0:63];
    reg [31:0] sys_regs  [0:15];
    reg [31:0] base_addr;
    reg [31:0] park_pc;
    integer max_cycles;
    integer cyc;
    integer hit_ff;
    integer parked_cycles;
    integer post_park_writes;
    integer gpio_toggle_cnt;
    reg [31:0] last_gpio_odr;
    reg [4095:0] hex_file;
    reg [4095:0] dump_file;
    integer dump_base_word;
    integer dump_words;
    integer i, fd;

`ifdef FLR_TAG
    wire [3:0] m0_tag_i = 4'h0;
    wire [3:0] m0_tag_o;
    wire m0_tag_we;
    wire [3:0] s1_tag_i = 4'h0;
    wire [3:0] s1_tag_o;
    wire s1_tag_we;
    tinyriscv u_cpu (
        .clk(clk), .rst(rst),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_i(m0_rdata), .rib_ex_data_o(m0_wdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_o(m0_tag_o), .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .jtag_reg_addr_i(5'h0), .jtag_reg_data_i(32'h0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(jtag_halt), .int_i(8'h0)
    );
    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(s1_rdata), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(s1_tag_i), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(s3_rdata), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(s4_rdata), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(s5_rdata), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold)
    );
`else
    tinyriscv u_cpu (
        .clk(clk), .rst(rst),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_i(m0_rdata), .rib_ex_data_o(m0_wdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .jtag_reg_addr_i(5'h0), .jtag_reg_data_i(32'h0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(jtag_halt), .int_i(8'h0)
    );
    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(s1_rdata), .s1_we_o(s1_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(s3_rdata), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(s4_rdata), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(s5_rdata), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold)
    );
`endif

    // ROM s0 (0x0xxxxxxx)
    always @(*) begin
        if (s0_addr >= base_addr && (s0_addr - base_addr) < 32'h10000)
            s0_rdata = rom_mem[(s0_addr - base_addr) >> 2];
        else
            s0_rdata = 32'hFFFFFFFF;
    end
    // RAM s1 (0x1xxxxxxx in standard rib, or 0x2xxxxxxx mapped via s2!)
    // In tinyriscv rib.v: slave_0=0x0, slave_1=0x1, slave_2=0x2(ram/timer), slave_3=0x3, slave_4=0x4(gpio/sysctrl)
    // Wait: let's map 0x20000000..0x2000FFFF to s2! And 0x40000000.. to s4?
    // In tinyriscv rib.v, s2 handles 0x2xxxxxxx and strips top nibble [31:28] -> s2_addr is 0x00000000..0x0000FFFF!
    always @(*) begin
        s1_rdata = 32'h0;
        if (s2_addr < 32'h00010000)
            s2_rdata = ram_mem[s2_addr[15:2]];
        else
            s2_rdata = 32'h0;
        s3_rdata = 32'h0;
    end

    always @(posedge clk) begin
        if (rst) begin
            if (s2_we && s2_addr < 32'h00010000) begin
                ram_mem[s2_addr[15:2]] <= s2_wdata;
                if (parked_cycles > 0) post_park_writes <= post_park_writes + 1;
            end
            // Intercept MMIO writes/reads directly on m0 for 0x40000200 / 0x40021800
            if (m0_req && m0_we && m0_addr >= 32'h40000200 && m0_addr < 32'h40000300) begin
                if (((m0_addr - 32'h40000200) >> 2) == 1) begin
                    if ((m0_wdata & 1) != (last_gpio_odr & 1)) gpio_toggle_cnt <= gpio_toggle_cnt + 1;
                    last_gpio_odr <= m0_wdata;
                end
                gpio_regs[(m0_addr - 32'h40000200) >> 2] <= m0_wdata;
            end
        end
    end

    initial begin
        for (i = 0; i < 16384; i = i + 1) rom_mem[i] = 32'hFFFFFFFF;
        for (i = 0; i < 16384; i = i + 1) ram_mem[i] = 32'h0;
        for (i = 0; i < 64; i = i + 1) gpio_regs[i] = 32'h0;
        for (i = 0; i < 16; i = i + 1) sys_regs[i] = 32'h0;

        base_addr = 32'h0;
        park_pc = 32'h1F4;
        max_cycles = 5000000;
        dump_base_word = 0;
        dump_words = 0;
        dump_file = "";
        if (!$value$plusargs("HEX=%s", hex_file)) begin
            $display("RTL_ERR NO_HEX");
            $finish;
        end
        $readmemh(hex_file, rom_mem);
        void'($value$plusargs("BASE=%h", base_addr));
        void'($value$plusargs("PARK=%h", park_pc));
        void'($value$plusargs("MAXCYC=%d", max_cycles));
        void'($value$plusargs("DUMP=%s", dump_file));
        void'($value$plusargs("DUMP_OFF_W=%d", dump_base_word));
        void'($value$plusargs("DUMP_WORDS=%d", dump_words));

        hit_ff = 0;
        parked_cycles = 0;
        post_park_writes = 0;
        gpio_toggle_cnt = 0;
        last_gpio_odr = 0;
        cyc = 0;

        rst = 0;
        #45;
        // Force initial PC to base_addr and ra=0x4C80688A right at release
        force u_cpu.u_pc_reg.pc_o = base_addr;
        u_cpu.u_regs.regs[1] = 32'h4C80688A;
        rst = 1;
        @(posedge clk);
        release u_cpu.u_pc_reg.pc_o;

        while (cyc < max_cycles && parked_cycles < 120) begin
            @(posedge clk);
            cyc = cyc + 1;
            if (m1_rdata == 32'hFFFFFFFF && u_cpu.u_pc_reg.pc_o >= base_addr) begin
                hit_ff = hit_ff + 1;
            end
            if (u_cpu.u_pc_reg.pc_o == (base_addr + park_pc)) begin
                parked_cycles = parked_cycles + 1;
            end
        end

        $display("RTL_DONE cyc=%0d parked=%0d hit_ff=%0d post_park_wr=%0d gpio_toggles=%0d final_pc=0x%08x ra=0x%08x",
                 cyc, parked_cycles, hit_ff, post_park_writes, gpio_toggle_cnt, u_cpu.u_pc_reg.pc_o, u_cpu.u_regs.regs[1]);
        for (i = 0; i < 32; i = i + 1) begin
            $display("MB[%0d]=0x%08x", i, ram_mem[(32'hF000 >> 2) + i]);
        end
        for (i = 0; i < 32; i = i + 1) begin
            $display("EX[%0d]=0x%08x", i, ram_mem[(32'hF100 >> 2) + i]);
        end
        if (dump_words > 0) begin
            fd = $fopen(dump_file, "w");
            for (i = 0; i < dump_words; i = i + 1) begin
                $fwrite(fd, "%08x\n", ram_mem[dump_base_word + i]);
            end
            $fclose(fd);
        end
        $finish;
    end
endmodule
