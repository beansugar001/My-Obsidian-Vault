from pathlib import Path as P
p=P('engine/tb.v')
m='integer clock12=0,mc12;always @(posedge clk)if(rst) clock12<=clock12+1;\n'+P('id.vh').read_text().replace('TIME12','(clock12+1)')+'\n'
s=p.read_text().replace('reg [31:0] ticks',m+'reg [31:0] ticks')
s=s.replace('if(dut.start)begin','if(dut.start)begin if(k==1)record12;').replace('if(!taken5)begin taken5=c;', 'if(!taken5)begin record12;mc12=dut.sec_stall_cnt;taken5=c;').replace('taken5,c,c,c-taken5,c-taken5','taken5,c,c,c-taken5,dut.sec_stall_cnt-mc12')
s=s.replace('beg6=c;pc6=', 'record12;beg6=c;pc6=').replace('if(k==1 && beg6 && m0_req', '''if(k==1 && !beg6 && m0_req && m0_addr>=32'h20000000 && m0_addr<32'h20004000)begin
 record12;$fdisplay(f10,"3,0,0,%0d,%0d,%0d,%0d,0,-1,0,0",c,c,c,c);end
 if(k==1 && beg6 && m0_req''')
p.write_text(s)
s=P('iv11.py').read_text()
s=s.replace(s.splitlines()[5],"for name,w in [('BASE',1),('BM32',0),('M32',32)]:").replace('900000000','400000000').replace('w or 16','w or 32').replace("    if P('event.csv')","    P('decode.csv').rename(l+'_id.csv')\n    if P('event.csv')")
P('iv12.py').write_text(s)
p=P('monitor.vh');p.write_text(p.read_text().replace('ts=c;', 'ts=c;if(n>=1000)record12;'))
s=P('fault.py').read_text()
s=s.replace(s.splitlines()[5],"for tag,w in [('BM32',32),('M32',32)]:").replace("tag=='BM16'","tag=='BM32'").replace("    P('SEHTAG.wdb')","    P('decode.csv').rename(name+'_id.csv')\n    P('SEHTAG.wdb')")
P('fault12.py').write_text(s)
