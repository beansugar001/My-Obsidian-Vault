from pathlib import Path
import os,sys,subprocess,hashlib,difflib,json
here=Path(__file__).resolve().parent
src=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here.parent/'第二轮完整补测'
core=next(src.glob('03_*'))/'core'
os.environ['PATH']=r'D:\project\tools\iverilog-msys2-v12\ucrt64\bin;'+os.environ['PATH']
tb=(core.parent/'cpu.sv').read_text().replace(' $display("CPU,',''' $display("HAT,%0d,%h,%b,%b,%h,%h,%h,%b,%b,%h,%h,%h,%h",$time,dut.ie_inst_o,dut.hat_enable,dut.hat_operation,dut.hat_addr,dut.hat_size,dut.hat_tag,dut.hat_valid,dut.hat_error,dut.hat_error_type,dut.u_hat.memory_pool_bitmap,dut.u_hat.quarantine_count,dut.u_hat.state);
 $display("CPU,''')
top=core/'tinyriscv.v'
base=top.read_text()
result={}
for val in [0,1]:
 p=here/('enable_'+str(val));p.mkdir(exist_ok=True)
 code=base.replace("assign hat_enable = 1'b0;",f"assign hat_enable = 1'b{val};")
 assert code.count(f"assign hat_enable = 1'b{val};")==1
 (p/'tinyriscv.v').write_text(code)
 (p/'cpu.sv').write_text(tb)
 (p/'change.diff').write_text(''.join(difflib.unified_diff(base.splitlines(True),code.splitlines(True),'orig','copy')))
 commands=[['iverilog','-g2012','-I',str(core),'-s','cpu','-o','sim.vvp',*[str(f) for f in sorted(core.glob('*.v')) if f!=top],'tinyriscv.v','cpu.sv'],['vvp','sim.vvp']]
 (p/'commands.txt').write_text('\n'.join(map(subprocess.list2cmdline,commands)),encoding='utf8')
 for name,cmd in zip(['compile','raw'],commands):
  with (p/(name+'.log')).open('wb') as f,(p/(name+'.err')).open('wb') as e:subprocess.run(cmd,cwd=p,stdout=f,stderr=e,check=True,timeout=45)
 rows=[s.split(',')[1:] for s in (p/'raw.log').read_text().splitlines() if s.startswith('HAT,')]
 assert len(rows)==320 and all(r[2]==str(val) for r in rows)
 assert all(int(v,16)>=0 for r in rows for v in r)
 focus=[r for r in rows if r[1] in ['0020918b','0001a00b']]
 assert len(focus)==2
 (p/'signals.csv').write_text('ns,exInst,enable,operation,address,size,tag,valid,error,errorType,bitmap,queueCount,state\n'+'\n'.join(','.join(r) for r in rows))
 result[val]=dict(cycles=len(rows),operations=sorted(set(r[3] for r in rows)),valid=sum(int(r[7]) for r in rows),errors=sum(int(r[8]) for r in rows),codes=sorted(set(r[9] for r in rows if int(r[8]))),bitmap=sorted(set(r[10] for r in rows)),queue=sorted(set(r[11] for r in rows)),execute=focus)
print(result)
(here/'summary.json').write_text(json.dumps(result,indent=2))
