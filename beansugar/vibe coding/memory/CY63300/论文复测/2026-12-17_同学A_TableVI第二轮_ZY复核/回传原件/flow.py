from pathlib import Path as P
import hashlib,sys,os,json,csv,shutil,re,subprocess as sp,time,traceback,zipfile
if not __debug__:raise RuntimeError('No -O')
os.chdir(P(__file__).resolve().parent)
role=P('ROLE').read_text().strip()
assert role in ['A','B']
F=P('fpga').resolve()
out=P('out').resolve()
files=json.loads((F/'filelists.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):p.write_bytes(s.encode('utf8'))
def text(p):return p.read_text(encoding='utf8',errors='replace')
def tool(n):
 x=shutil.which(n)
 if not x:raise RuntimeError('not found on PATH: '+n)
 return x
def run(d,log,cmd,timeout=5400):
 d.mkdir(parents=True,exist_ok=True)
 with (d/'commands.txt').open('a',encoding='utf8') as fh:print(json.dumps(cmd),file=fh)
 with (d/log).open('wb') as f:sp.run([tool(cmd[0]),*cmd[1:]],cwd=d,stdout=f,stderr=sp.STDOUT,check=True,timeout=timeout)
 return text(d/log)
def vivado(d,tcl):
 write(d/'job.tcl',tcl+'\nputs TEAM_DONE\nexit\n')
 s=run(d,'console.log',['vivado','-mode','batch','-notrace','-source','job.tcl'])
 if 'TEAM_DONE' not in s.splitlines() or re.search('^ERROR:',s,re.M):raise RuntimeError(d)
def cfg(key):
 k,h,m,top,mhz,syn,phys=matrix[key]
 variant='v7_xil' if k in ('candidate','ablation') else k
 folder=F/'rtl'/k
 defs=[] if k=='base_clean' else [f'CAP={m}','FREE_PIPE=1','HAT_ALLOC_MODE=3',f'HAT_ENTRIES={h}','HAT_MATCH_MODE=2','HAT_MATCH_WIDTH=16','PIPE=0','POL=4']
 return variant,folder,defs
matrix={}
def add(name,k='v7_xil',h=256,m=8,top='cpu',mhz=100,syn='',phys=''):
 matrix[name]=(k,h,m,top,mhz,syn,phys)
add('ref')
add('base','base_clean')
if role=='A':
 add('retime',syn='-retiming')
 add('fanout',phys='-directive AggressiveFanoutOpt')
 add('postroute',phys='post')
 add('retime104',mhz=104,syn='-retiming')
 add('retime75',mhz=75,syn='-retiming')
else:
 add('share',syn='-resource_sharing on')
 add('flat',syn='-flatten_hierarchy full')
 add('soc_ref',top='soc')
 add('soc_share',top='soc',syn='-resource_sharing on')
 for h in (64,128,512):add('share_h'+str(h),h=h,syn='-resource_sharing on')
 for m in (4,16):add('share_m'+str(m),m=m,syn='-resource_sharing on')
add('candidate','candidate')
add('candidate104' if role=='A' else 'candidate_soc','candidate',mhz=104 if role=='A' else 100,top='cpu' if role=='A' else 'soc')
gold={'crc32':'cbf43926','aes128':'3925841d','hat':'00022920','mc':'00001040'}
def wl(key,x):return x+('_base' if key=='base' else '_sehtag') if x in ['hat','mc'] else x
def reg(key,d,quick=False):
 v,r,defs=cfg(key)
 assert (r/'tinyriscv.v').is_file()
 cmd=['iverilog','-g2012','-I',str(r),*['-D'+x for x in (defs or ['NO_FAULT_PORTS'])],'-s','tb_reg_vcd','-o','reg.vvp',str(F/'tb/reg.v'),*[str(x) for x in sorted(r.glob('*.v')) if x.name!='defines.v']]
 run(d,'compile.log',cmd,180)
 records=[]
 for x in (['mc'] if quick else gold):
  w=wl(key,x)
  log=run(d,w+'.log',['vvp','reg.vvp','+ROM='+(F/'fw'/(w+'.hex')).as_posix(),'+VER='+key,'+WL='+w,'+HALF_NS=10','+MAXCYC=300000'],600)
  [ln]=[s for s in log.splitlines() if s.startswith('REG_SUMMARY ')]
  a=dict(y.split('=') for y in ln.split()[1:])
  assert a['wl']==w and a['pass']=='1' and a['xz']==a['faults']=='0' and a['res'].lower()=='0x'+gold[x] and int(a['csr_cyc'])>0,ln
  if defs and x in ['mc','hat']:
   assert (int(a['mc_hits']),int(a['mc_miss']))==((160,32) if x=='hat' else ((896,10) if matrix[key][2]==16 else (256,650))),ln
  records.append(a);print(ln,flush=True)
 write(d/'reg.json',json.dumps(records,indent=2))
def design(key,d,rtl=False):
 k,h,m,top,mhz,syn,phys=matrix[key];v,r,defs=cfg(key)
 d.mkdir(parents=True,exist_ok=True)
 xdc=text(F/'clock.xdc').replace('10.0000',f'{1000/mhz:.6f}')
 write(d/'clock.xdc',xdc)
 src=[(F/'rtl' if x=='soc_top.v' else r)/x for x in files[v+'_'+top]]
 assert all(f.is_file() for f in src),key
 srcs='\n'.join('read_verilog {'+p.as_posix()+'}' for p in src)
 args=' '.join('-verilog_define '+x for x in defs)
 if not rtl and 'flatten' not in syn:syn+=' -flatten_hierarchy rebuilt'
 tcl=f"""set_param general.maxThreads 4
set_part xc7z020clg400-1
{srcs}
read_xdc clock.xdc
synth_design {'-rtl' if rtl else ''} -top {'tinyriscv' if top=='cpu' else 'soc_top'} -part xc7z020clg400-1 -mode out_of_context -include_dirs [list {{{r.as_posix()}}} {{{(F/'rtl').as_posix()}}}] {args} {'' if rtl else syn}
"""
 if rtl:return tcl
 return tcl+f"""
report_utilization -hierarchical -file synth_hier.rpt
opt_design
place_design
phys_opt_design {phys if phys!='post' else ''}
route_design
{'phys_opt_design' if phys=='post' else ''}
report_route_status -file route.rpt
if {{[catch {{report_utilization -hierarchical -hierarchical_depth 20 -hierarchical_min_primitive_count 0 -file deep.rpt}} msg]}} {{puts "OPTIONAL $msg"}}
set fh [open cells.tsv w]
puts $fh "instance\tref\torig"
foreach c [get_cells -hierarchical] {{
 puts $fh "$c\t[get_property REF_NAME $c]\t[get_property -quiet ORIG_REF_NAME $c]"
}}
close $fh
report_utilization -file util.rpt
report_utilization -hierarchical -file hier.rpt
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -file timing.rpt
report_timing -delay_type max -max_paths 20 -input_pins -file setup.rpt
report_timing -delay_type min -max_paths 10 -file hold.rpt
report_drc -file drc.rpt
report_methodology -file methodology.rpt
report_power -file power.rpt
write_checkpoint -force routed.dcp
""" + ('write_verilog -force -mode funcsim routed.v\n' if top=='cpu' else '')
def power(key,d,x):
 v,r,_=cfg(key)
 assert matrix[key][3]=='cpu' and x in ('mc','hat','crc32','aes128')
 sub=d/('saif_'+x);sub.mkdir(exist_ok=True)
 glbl=P(os.environ.get('XILINX_VIVADO',P(tool('vivado')).resolve().parents[1]))/'data/verilog/src/glbl.v'
 assert glbl.exists(),glbl
 shutil.copyfile(F/'fw'/(wl(key,x)+'.hex'),sub/'rom.hex')
 shutil.copyfile(F/'tb'/(v+'.v'),sub/'tb.v')
 run(sub,'compile.log',['xvlog','-i',str(r),str(glbl),str(r/'rib.v'),'../routed.v','tb.v'])
 run(sub,'elab.log','xelab -debug typical -L unisims_ver -L unimacro_ver work.tb_xsim_saif work.glbl -s sim_saif'.split())
 write(sub/'sim.tcl','run 120ns\nopen_saif activity.saif\nlog_saif [get_objects -r /tb_xsim_saif/dut/*]\nrun all\nclose_saif\nquit\n')
 run(sub,'sim.log','xsim sim_saif -tclbatch sim.tcl -log xsim.log'.split())
 [s]=[l for l in text(sub/'xsim.log').splitlines() if l.startswith('SAIF_SIM_DONE')]
 assert 'pass=1 res=0x'+gold[x]+' ' in s and 'faults=0 half_ns=10' in s and (sub/'activity.saif').stat().st_size>1024,s
 vivado(sub,"""set_param general.maxThreads 4
open_checkpoint ../routed.dcp
create_clock -name clk -period 20.000 [get_ports clk]
report_timing_summary -delay_type min_max -file timing50.rpt
read_saif -strip_path tb_xsim_saif/dut activity.saif
report_power -file power50.rpt
if {[catch {report_power -hier all -file power50_deep.rpt} why]} {puts "OPTIONAL $why"}
create_clock -name clk -period 10.000 [get_ports clk]
report_power -file power100_scaled.rpt
if {[catch {report_power -hier all -file power100_deep.rpt} why]} {puts "OPTIONAL $why"}""")
 log=text(sub/'console.log')
 z=re.search(r'([\d.]+)% of nets annotated',log)
 assert z and float(z[1])>0,'check SAIF annotation'
 write(sub/'coverage.txt',z[0]+'\n'+s)
def parse(t,u,p):
 a=re.search(r'WNS\(ns\)[^\n]*\n[^\n]*\n\s*([ 0-9.\-]+)',t)
 assert a
 vals=a[1].split()
 result=dict(zip(['WNS','TNS','WHS','THS','WPWS'],[float(vals[i]) for i in (0,1,4,5,8)]))
 for k,n in zip(['LUT','FF','BRAM','DSP'],['Slice LUTs','Slice Registers','Block RAM Tile','DSPs']):
  result[k]=float(re.search(r'\|\s*'+n+r'\s*\|\s*([\d.]+)',u)[1])
 result['estimate_W']=float(re.search(r'Total On-Chip Power \(W\)\s*\|\s*([\d.]+)',p)[1])
 return result

def stamp(key):
 v,r,defs=cfg(key)
 return hashlib.sha256((json.dumps(matrix[key])+''.join(sha(f) for f in [P('flow.py'),P('run.py'),F/'clock.xdc',F/'filelists.json',F/'rtl/soc_top.v',*sorted(r.glob('*.v')),*sorted((F/'fw').glob('*.hex')),*sorted((F/'tb').glob('*.v'))])).encode()).hexdigest()
def implement(key):
 d=out/key
 sig=stamp(key)
 if (d/'result.json').exists():
  row=json.loads(text(d/'result.json'))
  assert row['input']==sig,'inputs changed, archive out/'+key
  print('resume',key);return
 if d.exists() and list(d.iterdir()):raise RuntimeError('archive previous incomplete directory first: '+str(d))
 print('start',key,flush=True)
 reg(key,d)
 tcl=design(key,d)
 vivado(d,tcl)
 a=parse(*[text(d/(n+'.rpt')) for n in ('timing','util','power')])
 a.update(job=key,input=sig,target_MHz=matrix[key][4],timing='CHECK_REPORTS' if min(a[x] for x in ['WNS','WHS','WPWS'])>=0 and a['TNS']==a['THS']==0 else 'VIOLATED')
 write(d/'result.json',json.dumps(a,indent=2))
 print(a,flush=True)
def do_power(key):
 d=out/key
 assert json.loads(text(d/'result.json'))['input']==stamp(key)
 for x in ['hat','mc']:
  if not (d/('saif_'+x)/'coverage.txt').exists():power(key,d,x)
