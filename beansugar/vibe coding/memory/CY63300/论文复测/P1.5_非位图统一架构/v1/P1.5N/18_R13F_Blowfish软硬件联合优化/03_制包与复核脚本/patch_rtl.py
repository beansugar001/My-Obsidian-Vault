from pathlib import Path
def patch(d):
    rtl=d/'engine/rtl'
    def read(p):return p.read_text(encoding='utf8')
    def save(p,s):p.write_bytes(s.encode())
    idp=rtl/'id.v'
    old=read(idp)
    assert old.count('`ifdef R6_POP')==1
    save(idp,old.replace('R6_POP','R13_IDX4').replace('funct7 == 0 && funct3 == 0',"funct7 == 7'd1 && funct3 < 4"))
    exp=rtl/'ex.v'
    src=read(exp)
    i=src.index('`ifdef R6_POP')
    j=src.index('`endif',i)
    src=src[:i]+"""`ifdef R13_IDX4
    // General-purpose scaled indexing. No memory operation, no table in the ALU.
    wire [7:0] idx_byte = (funct3[1:0]==2'd0) ? op1_i[7:0] :
                          (funct3[1:0]==2'd1) ? op1_i[15:8] :
                          (funct3[1:0]==2'd2) ? op1_i[23:16] : op1_i[31:24];
"""+src[j:]
    src=src.replace('R6_POP','R13_IDX4').replace("op2_i + {26'b0,r6_count}","op2_i + {22'b0,idx_byte,2'b00}")
    assert 'r6_count' not in src
    save(exp,src)
    tb=d/'engine/table08/tb_bench.v'
    src=read(tb)
    i=src.index('`ifdef R6_POP')
    j=src.index('`endif',i)
    src=src[:i]+"""`ifdef R13_IDX4
  if(dut.ie_inst_o[6:0] == 7'h2b && !dut.freeze) begin
    if(dut.ie_inst_o[31:25]!==7'd1 || dut.ie_inst_o[14]!==1'b0) $fatal(1,"unknown IDX4");
    r6_ops=r6_ops+1;
    r6_gold=dut.ie_op2_o+(((dut.ie_op1_o >> (8*dut.ie_inst_o[13:12])) & 32'hff) << 2);
    if((^r6_gold)===1'bx || dut.ex_reg_wdata_o!==r6_gold) $fatal(1,"IDX4 mismatch %d",r6_ops);
  end
"""+src[j:]
    save(tb,src.replace('r6_ops','idx_ops').replace('r6_gold','idx_gold').replace('R6_OPS','IDX4_OPS').replace('idx_ops,r6_k','idx_ops'))
    runner=d/'engine/common/runner.py'
    save(runner,read(runner).replace('R6_POP','R13_IDX4').replace('task.get("pop")','task.get("idx")'))
    cp=d/'engine/common/collector.py'
    save(cp,read(cp).replace("t['pop']","t['idx']").replace('R6_POP','R13_IDX4'))
