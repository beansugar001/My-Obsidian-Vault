from pathlib import Path as P
import shutil,zipfile,sys
a=P('TIV_D4');e=a/'engine'
if not e.exists():
 with zipfile.ZipFile('TIV_D3.zip') as f:f.extractall('d4src')
 shutil.copytree('d4src/TIV_D3',a)
 shutil.copy('TIV_D3.zip',a/'control')
shutil.copy('d4variant.py',e/'variant.py')
d=P('d4src/TIV_D3/engine')
s=(d/'build.py').read_text()
s=s.replace('def compile_c(base,i,n,w):','''from variant import variant
def compile_c(base,i,n,w,kind="C"):
 if kind=="solo" and i in (1,3,7) and n%9!=1: raise ValueError("unroll tail")''').replace("+cases[i]","+cases[i]+'_'+kind\n P(k+'.c').write_text(variant(i,kind))").replace("'bench.c','-o'","k+'.c','-o'").replace(" run([pre+'objdump'", " P(k+'.dis').write_text('')\n run([pre+'objdump'")
(e/'build.py').write_text(s)
s=(d/'tb.v').read_text().replace('integer heap_ops',"""integer aw=0,fw=0,refwait=0,shared=0,bus=0,prewait=0,before_empty=0,after_empty=0,ts=0,te=0;
integer heap_ops""").replace(' ticks[j]=c;',""" if(j==0)before_empty=prewait;
 if(j==1)after_empty=prewait;
 ticks[j]=c;""").replace(' sec[k]=dut.d3_data;',""" if(k==0)ts=c;else te=c;
 sec[k]=dut.d3_data;""").replace(' prev=dut.d3_addr;',""" prev=dut.d3_addr;
 if(k==1 && rib_hold)bus=bus+1;""").replace(' if(dut.freeze)freeze_n=freeze_n+1;',""" if(^{dut.freeze,dut.mc_stall,dut.lifecycle,dut.finish_op}===1'bx)$fatal(1,"unknown stall state");
 if(dut.alloc_ex && !dut.finish_op)aw=aw+1;
 if(dut.free_ex && !dut.finish_op)fw=fw+1;
 if(dut.mc_stall)refwait=refwait+1;
 if(dut.mc_stall && dut.lifecycle && !dut.finish_op)shared=shared+1;
 if(dut.freeze)freeze_n=freeze_n+1;""").replace(' if(dut.finish_op && dut.hfailed)',""" if(k==0 && dut.freeze)prewait=prewait+1;
 if(dut.finish_op && dut.hfailed)""").replace(' $display("CHECK',""" $display("ATTR from_tick=%0d to_tick=%0d pre=%0d init_warm=%0d empty_wait=%0d alloc_wait=%0d free_wait=%0d refill_wait=%0d overlap=%0d bus_hold=%0d",ts,te,prewait,before_empty,after_empty-before_empty,aw,fw,refwait,shared,bus);
 $display("CHECK""")
(e/'tb.v').write_text(s)

