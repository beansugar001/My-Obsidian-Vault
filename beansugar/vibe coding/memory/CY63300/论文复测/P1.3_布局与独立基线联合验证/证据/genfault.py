from pathlib import Path as P
p=P('monitor.vh')
s=p.read_text().replace('integer mode','integer start13,det13,flag13,entry13,jump13,cs13,returned13=0;\ninteger mode')
s=s.replace('ts=c;', 'start13=c;cs13=dut.sec_stall_cnt;ts=c;').replace('td=c;', 'td=c;det13=c;').replace('flags=flags+1;', 'flag13=c;flags=flags+1;').replace('if(pc===256)begin','if(pc===256)begin entry13=c;')
s=s.replace('if(pc===288)begin','''if(pc===260)jump13=c;
 if(pc===132)begin
 if(n!==returned13+1 || jump13<entry13 || entry13<=flag13 || jump13>=c || ^dut.sec_stall_cnt===1'bx)$fatal(1,"return");
 returned13=returned13+1;
 if(n>1000)$display("RETURN %0d %0d %0d %0d %0d %0d %0d %0d",n,start13,det13,flag13,entry13,jump13,c,dut.sec_stall_cnt-cs13);
 end
 if(pc===288)begin
 if(returned13!=n)$fatal(1,"resume count");''')
p.write_text(s)
