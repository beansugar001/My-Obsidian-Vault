`include "defines.v"

// Synthesizable Whole-System SoC Top (tinyriscv + RIB + 16KB ROM + 64KB RAM) for Table V Whole-System ablation
module soc_top(
    input  wire        clk,
    input  wire        rst,
    input  wire [7:0]  int_i,
    input  wire        rom_we_i,
    input  wire [11:0] rom_waddr_i,
    input  wire [31:0] rom_wdata_i,
    output wire        fault_o,
    output wire [3:0]  fault_code_o,
    output wire [31:0] fault_pc_o,
    input wire [1:0] pads_i,input wire rx_i,miso_i,output wire tx_o,mosi_o,ss_o,sck_o,irq_o,output wire [31:0] ctrl_o,gpio_out_o
);
    wire [31:0] m0_addr, m0_wdata, m0_rdata, m1_addr, m1_rdata;
    wire        m0_req, m0_we, m0_tag_we, rib_hold;
    wire [3:0]  m0_tag_o, m0_tag_i;
    wire [31:0] s0_addr, s0_wdata, s1_addr, s1_wdata, s2_addr, s2_wdata;
    wire [31:0] s3_addr, s3_wdata, s4_addr, s4_wdata, s5_addr, s5_wdata, s6_addr, s6_wdata, s6_pid;
    wire        s0_we, s1_we, s1_tag_we, s2_we, s3_we, s4_we, s5_we, s6_we, s6_clr;
    wire [3:0]  s1_tag_o;

    // 16 KB M10K Instruction ROM (4096 x 32b)
    reg [31:0] rom_mem [0:4095];
    reg [31:0] s0_rdata_r;
    always @(posedge clk) begin
        if (rom_we_i) rom_mem[rom_waddr_i] <= rom_wdata_i;
        s0_rdata_r <= rom_mem[s0_addr[13:2]];
    end

    // 64 KB M10K Data RAM (16384 x 32b)
    reg [31:0] ram_mem [0:16383];
    reg [31:0] s2_rdata_r;
    always @(posedge clk) begin
        if (s2_we) ram_mem[s2_addr[15:2]] <= s2_wdata;
        s2_rdata_r <= ram_mem[s2_addr[15:2]];
    end

    wire [31:0] g,t,u,s;
gpio u_gpio(.clk(clk),.rst(rst),.data_i(s3_wdata),.addr_i({20'b0,s3_addr[11:0]}),.we_i(s3_we && s3_addr[13:12]==2'd0),.data_o(g),.io_pin_i(pads_i),.reg_ctrl(ctrl_o),.reg_data(gpio_out_o));
timer u_timer(.clk(clk),.rst(rst),.data_i(s3_wdata),.addr_i({20'b0,s3_addr[11:0]}),.we_i(s3_we && s3_addr[13:12]==2'd1),.data_o(t),.int_sig_o(irq_o));
uart u_uart(.clk(clk),.rst(rst),.data_i(s3_wdata),.addr_i({20'b0,s3_addr[11:0]}),.we_i(s3_we && s3_addr[13:12]==2'd2),.data_o(u),.rx_pin(rx_i),.tx_pin(tx_o));
spi u_spi(.clk(clk),.rst(rst),.data_i(s3_wdata),.addr_i({20'b0,s3_addr[11:0]}),.we_i(s3_we && s3_addr[13:12]==2'd3),.data_o(s),.spi_miso(miso_i),.spi_mosi(mosi_o),.spi_ss(ss_o),.spi_clk(sck_o));
    rib u_rib (
        .clk(clk), .rst(rst),
        .m0_addr_i(m0_addr), .m0_data_i(m0_wdata), .m0_data_o(m0_rdata), .m0_req_i(m0_req), .m0_we_i(m0_we),
        .m0_tag_i(m0_tag_o), .m0_tag_o(m0_tag_i), .m0_tag_we_i(m0_tag_we),
        .m1_addr_i(m1_addr), .m1_data_i(32'h0), .m1_data_o(m1_rdata), .m1_req_i(1'b1), .m1_we_i(1'b0),
        .m2_addr_i(32'h0), .m2_data_i(32'h0), .m2_data_o(), .m2_req_i(1'b0), .m2_we_i(1'b0),
        .m3_addr_i(32'h0), .m3_data_i(32'h0), .m3_data_o(), .m3_req_i(1'b0), .m3_we_i(1'b0),
        .s0_addr_o(s0_addr), .s0_data_o(s0_wdata), .s0_data_i(s0_rdata_r), .s0_we_o(s0_we),
        .s1_addr_o(s1_addr), .s1_data_o(s1_wdata), .s1_data_i(32'h0), .s1_we_o(s1_we),
        .s1_tag_o(s1_tag_o), .s1_tag_i(4'h0), .s1_tag_we_o(s1_tag_we),
        .s2_addr_o(s2_addr), .s2_data_o(s2_wdata), .s2_data_i(s2_rdata_r), .s2_we_o(s2_we),
        .s3_addr_o(s3_addr), .s3_data_o(s3_wdata), .s3_data_i(s3_addr[13]? (s3_addr[12]?s:u):(s3_addr[12]?t:g)), .s3_we_o(s3_we),
        .s4_addr_o(s4_addr), .s4_data_o(s4_wdata), .s4_data_i(32'h0), .s4_we_o(s4_we),
        .s5_addr_o(s5_addr), .s5_data_o(s5_wdata), .s5_data_i(32'h0), .s5_we_o(s5_we),
        .hold_flag_o(rib_hold),
        .s6_addr_o(s6_addr), .s6_data_o(s6_wdata), .s6_data_i(32'h0), .s6_we_o(s6_we),
        .s6_clear_o(s6_clr), .s6_ptr_id_o(s6_pid)
    );

    tinyriscv u_cpu (
        .clk(clk), .rst(rst),
        .fault_o(fault_o), .fault_code_o(fault_code_o), .fault_pc_o(fault_pc_o),
        .rib_pc_addr_o(m1_addr), .rib_pc_data_i(m1_rdata),
        .rib_ex_addr_o(m0_addr), .rib_ex_data_o(m0_wdata), .rib_ex_data_i(m0_rdata),
        .rib_ex_req_o(m0_req), .rib_ex_we_o(m0_we),
        .rib_ex_tag_i(m0_tag_i), .rib_ex_tag_we_o(m0_tag_we), .rib_ex_tag_o(m0_tag_o),
        .jtag_reg_addr_i(5'b0), .jtag_reg_data_i(32'b0), .jtag_reg_we_i(1'b0), .jtag_reg_data_o(),
        .rib_hold_flag_i(rib_hold), .jtag_halt_flag_i(1'b0), .jtag_reset_flag_i(1'b0),
        .int_i(int_i | {7'b0,irq_o})
    );
endmodule
