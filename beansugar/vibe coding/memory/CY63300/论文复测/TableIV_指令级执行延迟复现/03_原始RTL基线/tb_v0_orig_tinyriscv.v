`timescale 1ns/1ps
`include "defines.v"
module tb_v0_orig_tinyriscv;
    reg clk = 0, rst = 0;
    always #5 clk = ~clk;
    wire [31:0] pc, addr, wd, rd;
    wire req, we, tagwe;
    wire [3:0] tag, tagout;
    reg [31:0] rom [0:255];
    wire [31:0] instr = rom[pc[9:2]];

    ram u_ram(.clk(clk), .rst(rst), .we_i(req && we), .addr_i(addr - 32'h20000000),
              .data_i(wd), .data_o(rd), .tag_we_i(1'b0), .tag_i(4'h0), .tag_o(tagout));

    tinyriscv dut(
        .clk(clk), .rst(rst),
        .rib_pc_addr_o(pc), .rib_pc_data_i(instr),
        .rib_ex_data_i(rd), .rib_ex_tag_i(tagout),
        .rib_ex_tag_we_o(tagwe), .rib_ex_tag_o(tag),
        .rib_ex_addr_o(addr), .rib_ex_req_o(req), .rib_ex_we_o(we), .rib_ex_data_o(wd),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0),
        .rib_hold_flag_i(1'b0), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0), .int_i(8'b0)
    );

    integer cyc, i, t0, t1, t2, t3;
    initial begin
        for (i = 0; i < 256; i = i + 1) rom[i] = 32'h00000013; /* NOP */
        /* Tiny hand-assembled RV32I benchmark verifying untouched V0 tinyriscv:
         * 0x00: lui  x10, 0x20000        -> x10 = 0x20000000
         * 0x04: addi x11, x0, 100        -> loop count N=100
         * 0x08: addi x12, x0, 0x123
         * 0x0c: sw   x12, 0(x10)
         * 0x10: csrr x20, cycle (0xC00)  -> t0 (empty loop start)
         * 0x14: addi x11, x11, -1        -> empty loop body
         * 0x18: bne  x11, x0, -4 (0x14)
         * 0x1c: csrr x21, cycle (0xC00)  -> t1 (empty loop end)
         * 0x20: addi x11, x0, 100        -> N=100 LW loop
         * 0x24: csrr x22, cycle (0xC00)  -> t2 (LW loop start)
         * 0x28: lw   x13, 0(x10)
         * 0x2c: addi x11, x11, -1
         * 0x30: bne  x11, x0, -8 (0x28)
         * 0x34: csrr x23, cycle (0xC00)  -> t3 (LW loop end)
         * 0x38: addi x11, x0, 100        -> N=100 SW loop
         * 0x3c: csrr x24, cycle (0xC00)  -> t4 (SW loop start)
         * 0x40: sw   x12, 0(x10)
         * 0x44: addi x11, x11, -1
         * 0x48: bne  x11, x0, -8 (0x40)
         * 0x4c: csrr x25, cycle (0xC00)  -> t5 (SW loop end)
         * 0x50: addi x31, x0, 1          -> DONE sentinel
         * 0x54: jal  x0, 0               -> park
         */
        rom[0]  = 32'h20000537; /* lui x10, 0x20000 */
        rom[1]  = 32'h06400593; /* addi x11, x0, 100 */
        rom[2]  = 32'h12300613; /* addi x12, x0, 0x123 */
        rom[3]  = 32'h00c52023; /* sw x12, 0(x10) */
        rom[4]  = 32'hc0002a73; /* csrr x20, cycle */
        rom[5]  = 32'hfff58593; /* addi x11, x11, -1 */
        rom[6]  = 32'hfe059ee3; /* bne x11, x0, -4 */
        rom[7]  = 32'hc0002af3; /* csrr x21, cycle */
        rom[8]  = 32'h06400593; /* addi x11, x0, 100 */
        rom[9]  = 32'hc0002b73; /* csrr x22, cycle */
        rom[10] = 32'h00052683; /* lw x13, 0(x10) */
        rom[11] = 32'hfff58593; /* addi x11, x11, -1 */
        rom[12] = 32'hfe059ce3; /* bne x11, x0, -8 */
        rom[13] = 32'hc0002bf3; /* csrr x23, cycle */
        rom[14] = 32'h06400593; /* addi x11, x0, 100 */
        rom[15] = 32'hc0002c73; /* csrr x24, cycle */
        rom[16] = 32'h00c52023; /* sw x12, 0(x10) */
        rom[17] = 32'hfff58593; /* addi x11, x11, -1 */
        rom[18] = 32'hfe059ce3; /* bne x11, x0, -8 */
        rom[19] = 32'hc0002cf3; /* csrr x25, cycle */
        rom[20] = 32'h00100f93; /* addi x31, x0, 1 */
        rom[21] = 32'h0000006f; /* jal x0, 0 */

        rst = 0; repeat(4) @(negedge clk); rst = 1;
        for (cyc = 0; cyc < 3000; cyc = cyc + 1) begin
            @(posedge clk);
            if (dut.u_regs.regs[31] == 32'd1) begin
                $display("V0_ORIG_CPU,hat_enable=%b,x13=0x%x,empty100=%0d,lw100=%0d,sw100=%0d,lw_net=%.3f,sw_net=%.3f",
                    dut.hat_enable, dut.u_regs.regs[13],
                    dut.u_regs.regs[21] - dut.u_regs.regs[20],
                    dut.u_regs.regs[23] - dut.u_regs.regs[22],
                    dut.u_regs.regs[25] - dut.u_regs.regs[24],
                    ((dut.u_regs.regs[23] - dut.u_regs.regs[22]) - (dut.u_regs.regs[21] - dut.u_regs.regs[20])) / 100.0,
                    ((dut.u_regs.regs[25] - dut.u_regs.regs[24]) - (dut.u_regs.regs[21] - dut.u_regs.regs[20])) / 100.0);
                $finish;
            end
        end
        $display("V0_ORIG_CPU_TIMEOUT");
        $finish;
    end
endmodule
