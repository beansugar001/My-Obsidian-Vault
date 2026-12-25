from build import *
def patch(root):
    rtl=root/'engine/rtl'
    def sub(p,a,b):
        code=read(p)
        assert code.count(a)==1,a
        write(p,code.replace(a,b))
    sub(rtl/'tinyriscv.v','    ex u_ex(', """`ifdef R14_LX
    // BASE only. Single writer populates every entry before first lookup.
    (* ram_style = "distributed" *) reg [31:0] lx_mem [0:2047];
    wire lx_write = rib_ex_req_o && rib_ex_we_o &&
        (rib_ex_addr_o[31:12]==20'h20001 || rib_ex_addr_o[31:12]==20'h20002);
    always @(posedge clk) begin
        if (rst && lx_write)
            lx_mem[{rib_ex_addr_o[13],rib_ex_addr_o[11:2]}] <= rib_ex_data_o;
    end
    wire [7:0] lx_byte = ie_op1_o >> {ie_inst_o[13:12],3'b000};
    wire [31:0] lx_data = lx_mem[{ie_inst_o[14:12],lx_byte}];
`endif
    ex u_ex(
`ifdef R14_LX
        .lx_data_i(lx_data),
`endif""")
    sub(rtl/'id.v',"if (funct7 == 1 && funct3 < 4) reg_we_o = 1'b1;\n`endif","""if (funct7 == 1 && funct3 < 4) reg_we_o = 1'b1;
`endif
`ifdef R14_LX
                if (funct7 == 2) reg_we_o = 1'b1;
`endif""")
    sub(rtl/'ex.v','module ex(',"""module ex(
`ifdef R14_LX
    input wire [31:0] lx_data_i,
`endif""")
    sub(rtl/'ex.v',"reg_wdata = op2_i + {22'b0,idx_byte,2'b00};\n`endif","""reg_wdata = op2_i + {22'b0,idx_byte,2'b00};
`endif
`ifdef R14_LX
                if (funct7 == 2) reg_wdata = op2_i ^ lx_data_i;
`endif""")
    p=root/'engine/table08/tb_bench.v'
    sub(p,'integer decode_hits;', 'integer decode_hits,lx_ops,lx_pos;')
    sub(p,'decode_hits=0;', 'decode_hits=0;lx_ops=0;')
    sub(p,'    if(dut.ie_reg_we_o',"""`ifdef R14_LX
    if(dut.ie_inst_o[31:25]==2) begin
      legal=1; lx_ops=lx_ops+1;
      lx_pos=1024+256*dut.ie_inst_o[14:12]+((dut.ie_op1_o>>(8*dut.ie_inst_o[13:12]))&255);
      r6_gold=dut.ie_op2_o^u_ram._ram[lx_pos];
      if (dut.lx_data!==u_ram._ram[lx_pos]) $fatal(1,"LX mirror mismatch");
    end
`endif
    if(dut.ie_reg_we_o""")
    sub(p,'$fclose(progress_file);','$fclose(progress_file);\n    $display("LX_COUNT %0d",lx_ops);')
