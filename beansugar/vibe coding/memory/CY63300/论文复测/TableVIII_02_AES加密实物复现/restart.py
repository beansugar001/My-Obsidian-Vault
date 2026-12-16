from run import *
s=P('tb.sv').read_text().replace('integer i,t=0','integer again=0;\ninteger i,t=0')
s=s.replace('if(dwell>0)begin',"""if(again==1 && ram[15362]===3 && ram[15363]===0)begin
 if(ram[15360]!==19||ram[15376]!==18||ram[15392]!==18||ram[15378]!==1||ram[15394]!==1||ram[15364]!==0||ram[15388]!==0||ram[15404]!==0)$fatal;
 for(i=0;i<4;i=i+1)if(ram[15382+i]!==expected[i]||ram[15398+i]!==expected[i])$fatal;
 if(ram[4096]!==32'h33221100)$fatal;
 $display("RESTART PASS seq=%d old=%d oldPass=%d newPass=%d flags=%h,%h,%h firstInput=%h oldFirst=%h",ram[15360],ram[15376],ram[15378],ram[15363],ram[15364],ram[15388],ram[15404],ram[4096],ram[15382]);$finish;
 end
 if(dwell>0)begin""")
s=s.replace('t);$finish;', 't); @(negedge clk);rst=0;dwell=0;again=1;repeat(6) @(negedge clk);rst=1;')
P('restart.sv').write_text(s)
for name in ['std','tag']:
 command=P(name+'.build').read_text(encoding='utf8',errors='replace').splitlines()[0].split()
 command=[('restart'+name+'.vvp') if x==name+'.vvp' else 'restart.sv' if x=='tb.sv' else x for x in command]
 run('restart'+name+'.build',*command)
 log=run('restart'+name+'.log','vvp','restart'+name+'.vvp','+park=448','+base=r1_32','+n=1','+words=8')
 print(log[-240:])
 assert 'RESTART PASS' in log
