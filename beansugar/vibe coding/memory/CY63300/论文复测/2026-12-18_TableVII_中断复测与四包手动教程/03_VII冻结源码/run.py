import csv,re,hashlib,subprocess as sp,os,sys,zipfile,time,struct,shutil,math,traceback
from pathlib import Path as P
root=P(__file__).resolve().parent
os.chdir(root)
job=sys.argv[1]
if job=='collect':
 d=P(P('last').read_text())
 with zipfile.ZipFile('RETURN_VII_'+d.name+'_'+str(time.time_ns())+'.zip','w',8) as z:
  for p in d.rglob('*'):
   if p.is_file() and p.suffix!='.sim':z.write(p,p.relative_to(d))
 sys.exit()
d=P('out')/(job+'_'+str(time.time_ns()));d.mkdir(parents=True);P('last').write_text(str(d))
for n in ['rtl','history']:shutil.copytree(n,d/n)
for n in ['run.py','normal.S','tb.v','manifest.txt']:shutil.copy(n,d)
os.chdir(d)
def run(*args,log='tools.log'):
 with open('commands.txt','a') as f:print(sp.list2cmdline(args),file=f)
 with open(log,'ab') as f:sp.run(args,stdout=f,stderr=sp.STDOUT,check=True)
def save(name,rows):
 with open(name+'.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def parse(k,source,n,per):
 s=P(k+'.log').read_text(errors='replace')
 def ev(prefix):return dict(re.findall(r'(\w+)=([^\s]+)',next(l for l in s.splitlines() if l.startswith(prefix))))
 q=ev('T7_JOINT_SUMMARY')
 r=list(csv.DictReader(open(k+'.csv')))
 if not (len(r)==n and all(int(q[x])==n for x in ('req','resp','complete')) and all(int(q[x])==0 for x in ('lost','dup','timeout','xz')) and q['fw_pass']=='1'):raise ValueError(q)
 ts=[int(x['t0']) for x in r]
 periods=sorted(set(b-a for a,b in zip(ts,ts[1:])))
 if per and periods!=[per]:raise ValueError(periods)
 for i,x in enumerate(r):
  a,b,c,e=[int(x[f]) for f in ('t0','t4','t5_body','t6_resume')]
  if not (int(x['irq_id'])==i+1 and a<=b<=c<=e and b-a==int(x['lat_t4']) and c-a==int(x['lat_t5'])):raise ValueError(x)
 def stats(f):
  v=sorted(int(x[f]) for x in r);return v[math.ceil(n*.99)-1],v[-1]
 a,b=stats('lat_t4');c,e=stats('lat_t5')
 alarm=int(q['faults'])
 faults=ev('T7_FAULT_EVENT') if source=='history' else {}
 return dict(source=source,name=P(k).name,N=n,periods=str(periods),irq_entry_p99=a,irq_entry_max=b,body_p99=c,body_max=e,deadline_misses=sum(int(x['t6_resume'])-int(x['t0'])>=(per or 100000) for x in r),alarm_cycles=alarm,trap= faults.get('entry_lat','NA'),resume=faults.get('recov_lat','NA'),code=faults.get('hw_code','NA'),status='review' if alarm or source=='history' else 'inspect deadline')
def main():
 for l in P('manifest.txt').read_text().splitlines():
  h,n=l.split('  ',1)
  if hashlib.sha256((root/n).read_bytes()).hexdigest()!=h:raise ValueError(n)
 prefix='riscv-none-embed-'
 for t in ['iverilog','vvp',prefix+'gcc',prefix+'objcopy',prefix+'objdump',prefix+'nm']:run(t,'-V' if t in ['iverilog','vvp'] else '--version')
 hist=[parse('history/'+k,'history',25,None) for k in 'normal_base normal_v7 BND UAF DF PROV ILLOP FLOW GEN'.split()]
 save('historical_review',hist)
 if job=='check':return
 n,per={'smoke':(70,512),'run':(100000,100000),'pilot':(25,100000)}[job]
 result=[]
 for k in ['BASE','SEHTAG']:
  defs=['BASE_MODE'] if k=='BASE' else ['TRAP_HANDLER']
  rtl=sorted(x.as_posix() for x in P('rtl').glob('*.v') if x.name!='defines.v')
  macros=['CAP=8','POL=4','HAT_ALLOC_MODE=3','HAT_MATCH_MODE=2','HAT_MATCH_WIDTH=16','FREE_PIPE=1']+defs
  run('iverilog','-g2012','-Irtl',*['-D'+x for x in macros],'-s','tb_table7_joint','-o',k+'.sim','tb.v',*rtl)
  run(prefix+'gcc','-nostdlib','-march=rv32im','-mabi=ilp32','-Wl,-Ttext=0,-e,_start,--no-relax',*(['-DBASE_MODE'] if k=='BASE' else []),'-o',k+'.elf','normal.S')
  run(prefix+'objdump','-d',k+'.elf',log=k+'.dis')
  run(prefix+'nm',k+'.elf',log=k+'.sym')
  run(prefix+'objcopy','-O','binary',k+'.elf',k+'.bin')
  P(k+'.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',P(k+'.bin').read_bytes())))
  syms={l.split()[-1]:l.split()[0] for l in P(k+'.sym').read_text().splitlines() if l.split()}
  args=['+ROM='+k+'.hex','+CSV='+k+'.csv','+CFG='+k,'+SCENE=normal','+TARGET_IRQS='+str(n),'+JITTER=0','+PERIOD='+str(per),'+DEADLINE_CYC='+str(per),'+MAXCYC='+str(n*per+20000)]+['+'+x.upper()+'='+syms[x] for x in ['isr_entry','isr_body','isr_mret','fault_hat_entry','fault_tcu_entry']]
  run('vvp','-n',k+'.sim',*args,log=k+'.log')
  result.append(parse(k,job,n,per));save('normal_IRQ',result)
 return any(x['alarm_cycles'] or x['deadline_misses'] for x in result)
try:
 review=main()
 P('status.txt').write_text(job+(' REVIEW alarms/deadlines' if review else ' completed'))
 if review:sys.exit(2)
except Exception:
 P('status.txt').write_text(traceback.format_exc());raise

