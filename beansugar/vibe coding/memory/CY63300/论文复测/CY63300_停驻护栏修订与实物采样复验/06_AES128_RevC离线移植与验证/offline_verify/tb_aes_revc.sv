
`timescale 1ns/1ps
module tb;
  reg clk = 0, rst = 0;
  always #5 clk = ~clk;

  reg [31:0] rom[0:383];
  reg [31:0] ram[0:16383];
  reg [31:0] expected[0:4095];

  reg [31:0] base_addr;
  integer n_rounds, n_words, max_cyc;
  string hex_file, exp_file;

  wire [31:0] pc, addr, data, ra;
  wire req, we;

  wire is_rom_pc   = (pc >= base_addr) && (pc < base_addr + 32'd1536);
  wire is_rom_addr = (addr >= base_addr) && (addr < base_addr + 32'd1536);
  wire is_ram_addr = (addr >= 32'h20000000) && (addr < 32'h20010000);

  wire [31:0] rd   = is_rom_addr ? rom[(addr - base_addr) >> 2] :
                     is_ram_addr ? ram[addr[15:2]] : 32'hDEAD0000;
  wire [31:0] inst = req ? 32'h00000001 :
                     is_rom_pc ? rom[(pc - base_addr) >> 2] : 32'hFFFFFFFF;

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

  integer i, t = 0, dwell = 0, wr_cnt = 0;
  reg [31:0] park_abs;

  initial begin
    if (!$value$plusargs("hex=%s", hex_file)) $fatal(1, "missing +hex");
    if (!$value$plusargs("exp=%s", exp_file)) $fatal(1, "missing +exp");
    if (!$value$plusargs("base=%h", base_addr)) base_addr = 32'h0;
    if (!$value$plusargs("rounds=%d", n_rounds)) n_rounds = 1;
    if (!$value$plusargs("words=%d", n_words)) n_words = 4096;
    if (!$value$plusargs("maxcyc=%d", max_cyc)) max_cyc = 5000000;

    $readmemh(hex_file, rom);
    $readmemh(exp_file, expected, 0, n_words - 1);
    for (i = 0; i < 16384; i = i + 1) ram[i] = 32'hAAAAAAAA;
    park_abs = base_addr + 32'h5F4;
    // Note: tinyriscv reset PC is 0; force base_addr only via rom alias or reset pc?
    // Wait: tinyriscv pc_reg resets to 0x00000000! So for base_addr != 0, we force pc_o on reset release!
    repeat (6) @(negedge clk);
    if (base_addr != 32'h0) begin
      force dut.u_pc_reg.pc_o = base_addr;
      rst = 1;
      @(negedge clk);
      release dut.u_pc_reg.pc_o;
    end else begin
      rst = 1;
    end
  end

  always @(posedge clk) if (rst) begin
    t = t + 1;
    if (t > max_cyc) $fatal(1, "TIMEOUT t=%0d pc=%h", t, pc);
    if ((^pc) === 1'bx || !is_rom_pc) $fatal(1, "PC_OOB t=%0d pc=%h base=%h", t, pc, base_addr);
    if (inst === 32'hFFFFFFFF) $fatal(1, "RTL_HIT_FF t=%0d pc=%h", t, pc);

    if (req) begin
      if ((^{addr, we}) === 1'bx || addr[1:0] != 2'b00) $fatal(1, "BAD_MEM t=%0d addr=%h", t, addr);
      if (we) begin
        if (dwell > 0) $fatal(1, "WRITE_AFTER_PARK t=%0d addr=%h data=%h", t, addr, data);
        if (!is_ram_addr) $fatal(1, "WRITE_OOB t=%0d addr=%h", t, addr);
        ram[addr[15:2]] <= data;
        wr_cnt = wr_cnt + 1;
        if (addr == 32'h2000F03C && data == 32'h41455332) dwell = 1;
      end else begin
        if ((^rd) === 1'bx) $fatal(1, "UNKNOWN_READ t=%0d addr=%h", t, addr);
      end
    end

    if (dwell > 0) begin
      dwell = dwell + 1;
      if (dwell > 15 && (ra !== park_abs || pc < park_abs || pc > park_abs + 32'd8))
        $fatal(1, "BAD_PARK t=%0d pc=%h ra=%h exp=%h", t, pc, ra, park_abs);
      if (dwell == 120) begin
        for (i = 0; i < n_words; i = i + 1)
          if (ram[4096 + i] !== expected[i])
            $fatal(1, "CIPHER_MISMATCH idx=%0d got=%h exp=%h", i, ram[4096 + i], expected[i]);
        if (ram[15360] !== 32'h41455332 || ram[15375] !== 32'h41455332) $fatal(1, "BAD_MAGIC");
        if (ram[15361] !== base_addr) $fatal(1, "BAD_ENTRY got=%h exp=%h", ram[15361], base_addr);
        if (ram[15362] !== n_words * 4 || ram[15363] !== n_rounds || ram[15364] !== n_rounds) $fatal(1, "BAD_META");
        if (ram[15369] !== ram[15370]) $fatal(1, "SEQ_MISMATCH");
        if (ram[15371] !== 32'd4) $fatal(1, "BAD_STAGE");
        if (ram[15372] !== park_abs) $fatal(1, "BAD_PARK_ADDR");
        if ((ram[15367] - ram[15366]) !== ram[15368] || ram[15368] === 0) $fatal(1, "BAD_DELTA");
        if (ram[15376] !== expected[0] || ram[15377] !== expected[1] || ram[15378] !== expected[2] || ram[15379] !== expected[3])
          $fatal(1, "BAD_FIRST_BLOCK");
        $display("RTL_AES_PASS base=0x%08X rounds=%0d bytes=%0d cycles=%0d c_start=%0d c_end=%0d pre_park=%0d ra=0x%08X pc=0x%08X wr=%0d",
                 base_addr, n_rounds, n_words*4, ram[15368], ram[15366], ram[15367], ram[15374], ra, pc, wr_cnt);
        $finish;
      end
    end
  end
endmodule
