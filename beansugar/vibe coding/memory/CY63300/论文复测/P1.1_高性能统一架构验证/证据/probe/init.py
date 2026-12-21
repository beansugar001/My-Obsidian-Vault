from pathlib import Path as P
s=P('../iv11.py').read_text()
P('probe.py').write_text(s.replace(s.splitlines()[5],"for name,w in [('BASE',1),('M16',16)]:").replace("    if P('event.csv')","    P('edges.csv').rename(l+'_edges.csv')\n    if P('event.csv')"))
p=P('engine/tb.v')
s=p.read_text().replace('integer sample;', '''integer sample;
integer ed11,id11=-1,ex11=-1;reg [31:0] prev11,addr11;
initial begin ed11=$fopen("edges.csv","w");$fdisplay(ed11,"id,ex,done,pc,op");end''')
s=s.replace(" c=c+1;",''' c=c+1;
 if(k==1 &&
 BACKTICKifdef BASE_MODE
 m0_req && m0_addr>=32'h20000000 && m0_addr<32'h20004000
 BACKTICKelse
 (dut.checked_access || dut.ldmeta_ex || dut.start || ex11>=0)
 BACKTICKendif
 )begin
 if(ex11<0)begin
 ex11=c;addr11=dut.ie_inst_addr_o;id11=prev11===addr11?c-1:-1;
 end
 BACKTICKifndef BASE_MODE
 if(!dut.freeze && !dut.reject)begin
 BACKTICKelse
 begin
 BACKTICKendif
 $fdisplay(ed11,"%0d,%0d,%0d,%h,%h",id11,ex11,c,addr11,dut.ie_inst_o);ex11=-1;
 end
 end
 prev11=dut.id_inst_addr_o;'''.replace('BACKTICK',chr(96)))
p.write_text(s)
