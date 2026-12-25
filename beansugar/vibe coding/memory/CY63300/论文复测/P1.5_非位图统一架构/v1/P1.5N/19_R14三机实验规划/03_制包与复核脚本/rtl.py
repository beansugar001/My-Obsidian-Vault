from build import *
def rtl(group):
    dst=out/('R14'+group)/'engine'
    r=dst/'rtl'
    shutil.copytree(src/'R6A/engine/rtl',r,dirs_exist_ok=True)
    p=r/'tinyriscv.v'
    code=read(p).replace('wire [3:0] qtag;','')
    write(p,code.replace('`ifdef BASE_MODE','wire [3:0] qtag;\n`ifdef BASE_MODE',1))
    assert read(p).count('wire [3:0] qtag;')==1
    idp=r/'id.v'
    code=read(idp).replace('`ifdef R6_POP\n            7\'h2b:',"            7'h2b:")
    code=code.replace('reg_we_o = (funct7 == 0 && funct3 == 0);',"""reg_we_o = 1'b0;
`ifdef R6_POP
                if (funct7 == 0 && funct3 == 0) reg_we_o = 1'b1;
`endif
`ifdef R13_IDX4
                if (funct7 == 1 && funct3 < 4) reg_we_o = 1'b1;
`endif""")
    code=code.replace("`endif\n            7'h0b:", "            7'h0b:")
    write(idp,code)
    ex=r/'ex.v'
    code=read(ex)
    idx=read(src/'R13F/engine/rtl/ex.v')
    a=idx.index('`ifdef R13_IDX4')
    b=idx.index('`endif',a)+6
    code=code.replace('`ifdef R6_POP',idx[a:b]+'\n`ifdef R6_POP',1)
    code=code.replace("`ifdef R6_POP\n            7'h2b:","            7'h2b:")
    code=code.replace("reg_wdata = op2_i + {26'b0,r6_count};","""reg_wdata = `ZeroWord;
`ifdef R6_POP
                if (funct7 == 0 && funct3 == 0)
                    reg_wdata = op2_i + {26'b0,r6_count};
`endif
`ifdef R13_IDX4
                if (funct7 == 1 && funct3 < 4)
                    reg_wdata = op2_i + {22'b0,idx_byte,2'b00};
`endif""")
    code=code.replace('`endif\n            `INST_TYPE_I:', '            `INST_TYPE_I:')
    write(ex,code)
    tb=read(basepath('R6A')/'tb_bench.v')
    tb=tb.replace('reg [1023:0] romfile;',"""reg [4095:0] romfile;
integer idx_ops, progress_file, writes, pass_id;
reg [31:0] output_hash;
reg legal;
integer decode_hits;""")
    tb=tb.replace(' r6_ops=0;',""" idx_ops=0; writes=0; pass_id=0; output_hash=32'h811c9dc5;
 decode_hits=0;
 progress_file=$fopen("passes.txt","w");
 r6_ops=0;""")
    a=tb.index('`ifdef R6_POP')
    b=tb.index('`endif',a)+6
    tb=tb[:a]+"""  if(dut.ie_inst_o[6:0] == 7'h2b && !dut.freeze) begin
    legal=0;
    decode_hits=decode_hits+1;
`ifdef R6_POP
    if(dut.ie_inst_o[31:25]==0 && dut.ie_inst_o[14:12]==0) begin
      legal=1; r6_ops=r6_ops+1;
      r6_gold=dut.ie_op2_o;
      for(r6_k=0;r6_k<32;r6_k=r6_k+1) r6_gold=r6_gold+dut.ie_op1_o[r6_k];
    end
`endif
`ifdef R13_IDX4
    if(dut.ie_inst_o[31:25]==1 && dut.ie_inst_o[14]==0) begin
      legal=1; idx_ops=idx_ops+1;
      r6_gold=dut.ie_op2_o+(((dut.ie_op1_o >> (8*dut.ie_inst_o[13:12])) & 32'hff) << 2);
    end
`endif
    if(dut.ie_reg_we_o!==legal || (legal && ((^r6_gold)===1'bx || dut.ex_reg_wdata_o!==r6_gold)))
      $fatal(1,"decode or result mismatch %h",dut.ie_inst_o);
  end
`ifdef TRACE_PASS
  if(m0_req && m0_we && m0_addr>=32'h20004000 && m0_addr<32'h20008000 && u_ram._ram[15371]==3) begin
    if (m0_addr!==32'h20004000+4*writes) $fatal(1,"write order");
    output_hash=(output_hash^m0_wdata)*32'd16777619;
    writes=writes+1;
    if(writes==4096) begin
      pass_id=pass_id+1;
      $fdisplay(progress_file,"%0d %0d %08x %0d %0d",pass_id,cycles,output_hash,loads,stores);
      writes=0;output_hash=32'h811c9dc5;
    end
  end
`endif
"""+tb[b:]
    tb=tb.replace('$display("R6_OPS count=%0d",r6_ops);','''$fclose(progress_file);
    $display("EXT pop=%0d idx=%0d seen=%0d",r6_ops,idx_ops,decode_hits);''')
    write(dst/'table08/tb_bench.v',tb)
    shutil.copyfile(src/'R11S/engine/common/env_check.py',dst/'env_check_tmp.py')
    (dst/'common').mkdir(exist_ok=True)
    (dst/'env_check_tmp.py').replace(dst/'common/env_check.py')
    shutil.copy(src/'R11S/rebuild.py',dst.parent)
if __name__=='__main__':
    for g in 'ABC':rtl(g)
