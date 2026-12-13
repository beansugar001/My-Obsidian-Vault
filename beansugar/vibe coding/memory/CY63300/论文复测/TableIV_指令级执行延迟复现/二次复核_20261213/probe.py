from pathlib import Path
import os,subprocess,sys,json
root=Path(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\TableIV_指令级执行延迟复现')
os.chdir(sys.argv[1])
rtl=next(root.glob('06_*'))/'rtl'
os.environ['PATH']=r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin;'+os.environ['PATH']
tb=(rtl.parent/'tb_table_iv_cpu.v').read_text('utf8')
probe="""
always @(posedge clk) begin
 if (rst && dut.hat_enable)
  $display("REQ,%t,%d,%h,%h",$time,dut.hat_operation,dut.hat_addr,dut.hat_size);
 if (rst && dut.finish_op)
  $display("FIN,%t,%b,%b,%h,%h,%d",$time,dut.alloc_ex,dut.hfailed,dut.hat_alloc_addr,dut.hat_addr,dut.u_hat.quarantine_count);
end
"""
Path('observed.v').write_text(tb.replace('endmodule',probe+'endmodule'),encoding='utf8')
def run(args,file):
 with open('commands.txt','a',encoding='utf8') as f: print(subprocess.list2cmdline(list(map(str,args))),file=f)
 with open(file,'wb') as f:subprocess.run(args,stdout=f,stderr=f,check=True,timeout=90)
run(['iverilog','-g2012','-I',rtl,'-s','tb_table_iv_cpu','-o','observed.vvp',*sorted(rtl.glob('*.v')),'observed.v'],'observed.compile')
result={}
for pattern in ['sv_sv08*16B','exp02*first','exp03*253','exp04*','exp05*']:
 p=next(Path().glob(pattern+'_SEHTAG_WRAP.hex'));name='observed_'+p.stem+'.log'
 run(['vvp','observed.vvp','+ROM='+p.name],name)
 data=Path(name).read_text().splitlines()
 a=[z.split(',') for z in data if z.startswith('REQ,')]
 b=[z.split(',') for z in data if z.startswith('FIN,')]
 assert len(a)==len(b) and len(a)>0
 assert all((int(q[2])==1)==bool(int(r[2])) for q,r in zip(a,b))
 n=sum(int(r[3]) for r in b)
 assert n==(100 if pattern.startswith('exp05') else 0)
 if pattern.startswith('exp04'):
  assert len(b)==16 and [int(r[5],16) for r in b[-8:]]==[0x20000000+64*i for i in range(8)]
  assert [int(r[6]) for r in b[-8:]]==list(range(1,9))
 if pattern.startswith('exp03'):assert len(b)==254 and int(b[-1][4],16)==0x20000000+253*64
 if pattern.startswith('sv'):assert [int(r[4],16) for r in b]==[0x20000000+i*64 for i in range(8)]
 if pattern.startswith('exp02'):assert int(b[-1][4],16)==0x20000000 and int(b[-1][6])==8
 result[p.stem]=[len(a),len(b),n,b[-1]]
 print(p,len(a),len(b),n,b[-1],flush=True)
Path('observed.json').write_text(json.dumps(result,indent=1))
