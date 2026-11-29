`timescale 1ns/1ps
module tb_ecall;
    reg clk = 0, rst = 0;
    always #5 clk = ~clk;
    tinyriscv_soc_top dut (
        .clk(clk), .rst(rst), .uart_debug_pin(1'b0), .uart_rx_pin(1'b1),
        .jtag_TCK(1'b0), .jtag_TMS(1'b1), .jtag_TDI(1'b0), .spi_miso(1'b0)
    );
    integer i;
    initial begin
        $readmemh("reference.hex", dut.u_rom._rom, 0, 255);
        repeat (5) @(negedge clk);
        rst = 1;
        begin : waiting
            for (i = 0; i < 1200; i = i + 1) begin
                @(negedge clk);
                if (dut.u_ram._ram[1] === 32'h45434131) disable waiting;
                if (dut.u_ram._ram[1][31:8] === 24'h454341 &&
                    dut.u_ram._ram[1][7:4] === 4'he) begin
                    $display("Firmware stop=%h expected=%h mepc=%h/%h stage=%h",
                        dut.u_ram._ram[1], dut.u_ram._ram[2], dut.u_ram._ram[9],
                        dut.u_ram._ram[10], dut.u_ram._ram[13]);
                    $fatal(1, "Unexpected diagnostic stop");
                end
            end
            $fatal(1, "No terminal marker");
        end
        if (dut.u_ram._ram[0] !== 32'h45434130 ||
            dut.u_ram._ram[2] + 4 !== dut.u_ram._ram[3] ||
            dut.u_ram._ram[4] !== dut.u_ram._ram[5] ||
            dut.u_ram._ram[4] !== dut.u_ram._ram[6] ||
            dut.u_ram._ram[2] !== dut.u_ram._ram[7] ||
            dut.u_ram._ram[8] !== 32'd11 ||
            dut.u_ram._ram[2] !== dut.u_ram._ram[9] ||
            dut.u_ram._ram[2] !== dut.u_ram._ram[10] ||
            dut.u_ram._ram[3] !== dut.u_ram._ram[11] ||
            dut.u_ram._ram[3] !== dut.u_ram._ram[12] ||
            dut.u_ram._ram[13] !== 2 ||
            {dut.u_ram._ram[14], dut.u_ram._ram[15]} !== 64'h11223344_11223344)
            $fatal(1, "Incorrect trap fields or returned PC");
        $display("TRAP site=%h mtvec=%h handler=%h mcause=%h mepc=%h/%h next=%h reached=%h",
            dut.u_ram._ram[2], dut.u_ram._ram[5], dut.u_ram._ram[6], dut.u_ram._ram[8],
            dut.u_ram._ram[9], dut.u_ram._ram[10], dut.u_ram._ram[11], dut.u_ram._ram[12]);
        $display("PASS: standard ECALL entry and MRET return");
        $finish;
    end
endmodule
