from gen import ASM_PREAMBLE,ASM_EPILOGUE
import re,struct
from pathlib import Path as P
def snapshot(s):
 s=re.sub(r'(?m)^([ \t]*li +x31, *3)[ \t]*$',r' csrr x25,0x7c3\n\1',s)
 return re.sub(r'(?m)^([ \t]*li +x31, *4)[ \t]*$',r'\1\n csrr x26,0x7c3',s)
def check(s,q):
 a,b,c,d,*rest=map(int,next(l for l in s.splitlines() if l.startswith('CSR ')).split()[1:])
 if a!=c or b!=d or b-a!=int(q['sec_stalls']):raise ValueError((a,b,c,d,q))
 return rest
def firmware(base,pins,w,n,case):
 setup=""" li a0,32
 li a1,15
 li s4,0
"""
 if base:
  setup+=""" li s5,0x2000ff00
 li t0,0x20000000
 li t1,256
 sw t0,0(s5)
2: addi t1,t1,-1
 beqz t1,3f
 addi t2,t0,64
 sw t2,0(t0)
 mv t0,t2
 j 2b
3: sw zero,0(t0)
"""
  a=" lw s0,0(s5)\n beqz s0,90f\n lw t2,0(s0)\n sw t2,0(s5)\n"
  f=" lw t2,0(s5)\n sw t2,0(s0)\n sw s0,0(s5)\n"
 else:a=" HALLOC s0,a0,a1\n";f=" HFREE s0\n"
 def loop(tag,k,body):
  return f' li t0,{k}\n{tag}:\n'+body+f' addi t0,t0,-1\n bnez t0,{tag}b\n' if k else ''
 pair=a+' xor s4,s4,s0\n'+f
 s=ASM_PREAMBLE+setup+loop(6,pins,a)+loop(7,w,pair)
 if case=='release':s+=a
 body0={'release':f,'pair':pair}.get(case,a)
 for flag,body in [(1,''),(3,body0)]:
  s+=f' li t0,{n}\n li x31, {flag}\n{flag+10}:\n'+body+f' addi t0,t0,-1\n bnez t0,{flag+10}b\n li x31, {flag+1}\n'
 s+=" li x29,0\n li x28,%d\n mv x27,s4\n"%n
 if base and case in ("pair","release"):s+=f' lw t2,0(s5)\n li a4,{0x20000000+pins*64}\n bne t2,a4,91f\n lw a3,0(t2)\n addi a4,a4,64\n bne a3,a4,91f\n'
 if case not in ('pair','release'):
  exp=0x20000000+(pins+n-1)*64
  s+=f' li a4,{exp}\n bne s0,a4,91f\n'
  if base:s+=f' lw a3,0(s5)\n addi a4,a4,64\n bne a3,a4,91f\n'
 s+=' li x29,1\n j 91f\n90: li x29,0\n91: nop\n'+ASM_EPILOGUE
 return s if base else snapshot(s)

def test(run,save,full):
 w,n,R=(1000,100000,20) if full else ((12,37,2) if __import__("sys").argv[1]=="audit" else (10,19,1))
 rows=[];bins=[];anchors=[]
 for mode in ['BASE','serial','W8']:
  base=mode=='BASE'
  cfg=P('config.txt').read_text()
  if mode=='W8':cfg=cfg.replace('ALLOC_MODE=0','ALLOC_MODE=1')
  sim=mode+'.sim'
  folder='base' if base else 'rtl'
  run('iverilog','-g2012','-I'+folder,*(['-DBASE_MODE'] if base else []),*['-D'+x for x in cfg.split()],'-s','tb_table_iv_full20','-o',sim,*P('BASE_CORE.lst' if base else 'SEHTAG_CORE.lst').read_text().split(),folder+'/rib.v','active.v' if base else 'measure.v')
  for case,pins,w,n in [('freepool',0,0,8),('reuse',0,9,1),('nearfull',253,0,1),('release',0,0,1)]+[('pair',i,1000 if full else (12 if __import__("sys").argv[1]=="audit" else 10),100000 if full else (37 if __import__("sys").argv[1]=="audit" else 19)) for i in [0,245]]:
   k=mode+'_'+case+'_'+str(pins)
   P(k+'.S').write_text(firmware(base,pins,w,n,case))
   run('riscv-none-embed-gcc','-march=rv32im','-mabi=ilp32','-nostdlib','-nostartfiles','-Wl,-Ttext=0','-o',k+'.elf',k+'.S')
   run('riscv-none-embed-objdump','-d',k+'.elf',log=k+'.dis')
   run('riscv-none-embed-objcopy','-O','binary',k+'.elf',k+'.bin')
   P(k+'.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',P(k+'.bin').read_bytes())))
   for j in range(R):
    log=k+'_'+str(j)+'.log'
    run('vvp','-n',sim,'+ROM='+k+'.hex','+BENCH='+k,'+CFG='+mode,'+MAXCYC=120000000',*(['+VCD='+k+'.vcd','+VCD_LITE=1'] if j==0 and case in ['freepool','reuse','release'] else []),log=log)
    s=P(log).read_text()
    q=dict(x.split('=') for x in next(x for x in s.splitlines() if x.startswith('T4F20_RESULT')).split(',')[1:])
    if [int(q[x]) for x in ('pass','faults','xz','n_ops')]!=[1,0,0,n]:raise ValueError(q)
    if case!='pair':
     stalls='NA'
     if not base:
      ac,fc,am,fm,live,quar=check(s,q)
      expected={'freepool':(8,0,8,0),'nearfull':(1,0,254,0),'release':(0,1,0,1),'reuse':(1,0,1,8)}[case]
      if (ac,fc,live,quar)!=expected or am+fm!=int(q['sec_stalls']):raise ValueError((case,ac,fc,live,quar,q))
      stalls=(am+fm)/n
     anchors.append(dict(mode=mode,case=case,trial=j+1,N=n,empty=q['emp_cyc'],gross=q['meas_cyc'],net=int(q['net_cyc'])/n,stalls=stalls,log=log))
     save('anchors',anchors)
     continue
    alloc=free=sa=sf='NA'
    if not base:
     ac,fc,am,fm,live,quar=check(s,q)
     if (ac,fc,am+fm,live,quar)!=(n,n,int(q['sec_stalls']),pins,8):raise ValueError((ac,fc,am,fm,live,quar,q))
     alloc=1+am/n;free=1+fm/n;sa=am/n;sf=fm/n
     sums=[0,0]
     for i,v in re.findall(r'HIST\s+(\d+)\s+(\d+)',s):
      t,c=divmod(int(i),512);sums[t]+=int(v)
      bins.append(dict(mode=mode,pins=pins,trial=j+1,op=['alloc','free'][t],cycles=c,count=v))
     if sums!=[n,n]:raise ValueError(sums)
     save('service_hist',bins)
    rows.append(dict(mode=mode,pinned=pins,trial=j+1,N=n,warmup=w,empty=q['emp_cyc'],gross=q['meas_cyc'],net_pair=int(q['net_cyc'])/n,alloc_service=alloc,free_service=free,alloc_stall=sa,free_stall=sf,log=log))
    save('continuous',rows)


 import statistics
 summary=[]
 for kind,data,metrics in [('anchor',anchors,['net','stalls']),('pair',rows,['net_pair','alloc_service','free_service','alloc_stall','free_stall'])]:
  for mode in ('BASE','serial','W8'):
   for label in (['freepool','reuse','nearfull','release'] if kind=='anchor' else [0,245]):
    group=[x for x in data if x['mode']==mode and x.get('case',x.get('pinned'))==label]
    if len(group)!=R:raise ValueError((mode,label))
    for metric in metrics:
     v=[x[metric] for x in group if x[metric]!='NA']
     if v:summary.append(dict(scope=kind,mode=mode,label=label,metric=metric,trials=len(v),mean=statistics.mean(v),sd=statistics.stdev(v) if len(v)>1 else 'NA'))
 save('lifecycle_stats',summary)
 return anchors
