`timescale 1ns/1ps
module tb_boot_marker;
    reg clk = 0, rst = 0, dbg_reset = 0, halt = 0;
    always #5 clk = ~clk;
    reg [31:0] rom [0:127];
    reg [31:0] clock_enable = 32'h80000, gpio_dir = 32'h12, odr = 32'h2b;
    reg [31:0] afr1 = 32'h81b, afr2 = 32'h21f, osod = 32'hcc, pupd = 32'h103;
    reg [31:0] mailbox [0:3];
    wire req, we;
    wire [31:0] pc, address, data;
    reg [31:0] read_data;
    wire pin_low = clock_enable[0] && gpio_dir[0] && osod[0] && !odr[0];
    reg was_low = 0;
    integer falling = 0, rising = 0, completions = 0;
    integer base;
    integer anchor;

    always @* begin
        case (address)
            32'h4002180c: read_data = clock_enable;
            32'h40000204: read_data = gpio_dir;
            32'h40000200: read_data = odr;
            32'h40000268: read_data = afr1;
            32'h4000026c: read_data = afr2;
            32'h40000258: read_data = osod;
            32'h4000025c: read_data = pupd;
            default: read_data = 0;
        endcase
    end
    tinyriscv dut (
        .clk(clk), .rst(rst), .rib_ex_req_o(req), .rib_ex_we_o(we),
        .rib_ex_addr_o(address), .rib_ex_data_o(data), .rib_ex_data_i(read_data),
        .rib_pc_addr_o(pc), .rib_pc_data_i(pc < 512 ? rom[pc[8:2]] : 32'h00000013),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0),
        .rib_hold_flag_i(1'b0), .jtag_halt_flag_i(halt), .jtag_reset_flag_i(dbg_reset),
        .int_i(8'b0)
    );

    always @(posedge clk) if (rst && req && we) begin
        case (address)
            32'h4002180c: clock_enable <= data;
            32'h40000204: gpio_dir <= data;
            32'h40000200: odr <= data;
            32'h40000268: afr1 <= data;
            32'h4000026c: afr2 <= data;
            32'h40000258: osod <= data;
            32'h4000025c: pupd <= data;
            32'h2000f000, 32'h2000f004, 32'h2000f008, 32'h2000f00c: begin
                mailbox[address[3:2]] <= data;
                if (address[3:2] == 3 && data == 32'h42544d32)
                    completions <= completions + 1;
            end
            default: $fatal(1, "Unexpected write %h", address);
        endcase
    end

    always @(negedge clk) begin
        if (pin_low && !was_low) falling = falling + 1;
        if (!pin_low && was_low) rising = rising + 1;
        was_low = pin_low;
    end

    task check(input integer runs);
        if (falling != runs * 2 || rising != runs * 2 || pin_low || completions != runs)
            $fatal(1, "Unexpected pulse count: falling=%d rising=%d completions=%d", falling, rising, completions);
        if (mailbox[0] !== 32'h42544d31 || mailbox[1] !== 0 ||
            mailbox[2] !== anchor || mailbox[3] !== 32'h42544d32)
            $fatal(1, "Incorrect CPU anchors or completion: %h %h %h %h",
                mailbox[0], mailbox[1], mailbox[2], mailbox[3]);
        if (clock_enable !== 32'h80001 || gpio_dir !== 32'h12 || odr !== 32'h2a ||
            afr1 !== 32'h818 || afr2 !== 32'h21c || osod !== 32'hcd || pupd !== 32'h142)
            $fatal(1, "GPIO unrelated bits changed");
    endtask

    initial begin
        if (!$value$plusargs("anchor=%h", anchor)) $fatal(1, "Missing anchor");
        $readmemh("simulation.hex", rom);
        repeat (5) @(negedge clk);
        rst = 1;
        repeat (1800) @(negedge clk);
        check(1);
        $display("PASS: cold startup pulse pair and CPU address anchors");
        halt = 1;
        repeat (40) @(negedge clk);
        halt = 0;
        repeat (100) @(negedge clk);
        check(1);
        $display("PASS: halt and release produce no new pulse");
        rst = 0;
        repeat (5) @(negedge clk);
        rst = 1;
        repeat (1800) @(negedge clk);
        check(2);
        $display("PASS: external reset produces one new pulse pair without clearing SRAM");
        dbg_reset = 1;
        repeat (5) @(negedge clk);
        dbg_reset = 0;
        repeat (1800) @(negedge clk);
        check(3);
        $display("PASS: debug reset produces one new pulse pair in the reference core");
        $finish;
    end
endmodule
