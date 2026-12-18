from gen import *
from pathlib import Path as P
import stream,re,struct,statistics
names=['halloc / free-pool','halloc / quarantine reuse','halloc / HAT near-full','hfree / normal','hfree / double-free','LDMeta / hit','LDMeta / miss','Checked load/store / hit','Checked load/store / miss','Bounds/UAF detection']
def test(run,save,full):
 n,w,R=(100000,1000,20) if full else ((37,12,2) if __import__("sys").argv[1]=="audit" else (19,10,1))
 rows=[];bad=[]
 for base in [False,True]:
  mode='BASE' if base else 'SEHTAG'
  tb=P('measure.v').read_text(encoding='utf8')
  if base:
   tb=tb.replace('module tb_table_iv_full20;',"""module tb_table_iv_full20;
   integer bus_count=0; always @(posedge clk) if(rst && m0_req) bus_count<=bus_count+1;""").replace('dut.commit_ls_cnt','bus_count')
   tb=re.sub(r'dut\.(freeze|reject|mc_hit_cnt|mc_miss_cnt|mc_hit|mc_stall|sec_stall_cnt|non_sec_stall_cnt|fault_cnt_r|ldmeta_cnt)\b',"1'b0",tb)
  P('active.v').write_text(tb,encoding='utf8')
  run('iverilog','-g2012','-I'+('base' if base else 'rtl'),*(['-DBASE_MODE'] if base else []),*['-D'+x for x in P('config.txt').read_text().split()],'-s','tb_table_iv_full20','-o','sim',*P(mode+'_CORE.lst').read_text().split(),('base' if base else 'rtl')+'/rib.v','active.v')
  for op in (['LW','SW'] if base else ['LDMeta','LW','SW']):
   for miss in [False,True]:
    k=mode+op+('miss' if miss else 'hit')
    args=(n//9,w,True) if miss else (n,w)
    asm=((gen_ldmeta_miss if miss else gen_ldmeta_hit)(*args) if op=='LDMeta' else (gen_checked_ls_miss if miss else gen_checked_ls_hit)(op=='SW',base,*args))
    asm=re.sub(r'li\s+a0, 16','li a0, 32',asm)
    asm=re.sub(r'li\s+a1, 1','li a1, '+('3' if miss or op=='LDMeta' else '15'),asm)
    if not base:asm=stream.snapshot(asm)
    P(k+'.S').write_text(asm)
    run('riscv-none-embed-gcc','-march=rv32im','-mabi=ilp32','-O2','-nostdlib','-nostartfiles','-Wl,-Ttext=0x0','-o',k+'.elf',k+'.S')
    run('riscv-none-embed-objcopy','-O','binary',k+'.elf',k+'.bin')
    run('riscv-none-embed-objdump','-d',k+'.elf',log=k+'.dis')
    P(k+'.hex').write_text(''.join('%08x\n'%x for x in struct.iter_unpack('<I',P(k+'.bin').read_bytes())))
    for i in range(R):
     f=k+str(i)+'.log'
     run('vvp','-n','sim','+ROM='+k+'.hex','+BENCH='+k,'+CFG='+mode,*([] if full else ['+VCD='+k+'.vcd','+VCD_LITE=1']),log=f)
     line=next(x for x in P(f).read_text().splitlines() if x.startswith('T4F20_RESULT'))
     q=dict(x.split('=') for x in line.split(',')[1:])
     ok=all(int(q[x])==v for x,v in [('pass',1),('faults',0),('xz',0),('n_ops',n),('commits_ldm' if op=='LDMeta' else 'commits_ls',n)]) and (base or int(q['mc_misses' if miss else 'mc_hits'])==n)
     if not base:
      stream.check(P(f).read_text(),q)
      alloc=re.findall(r'ALLOC_OK (\w+)',P(f).read_text())
      ok=ok and len(set(alloc))==(9 if miss else 1)
     if not ok:bad.append(f)
     rows.append(dict(version=P('release_id').read_text(),scenario=op+str(int(miss)),mode=mode,round=i+1,input=k,warmup=w*9 if miss else w,N=n,log=f,valid=ok,cycles=(int(q['meas_cyc'])-int(q['emp_cyc']))/n,**q))
     save('rounds',rows)
 table=[];cov=[]
 for j,name in enumerate(names):
  key={0:['freepool'],1:['reuse'],2:['nearfull'],3:['release'],5:['LDMeta0'],6:['LDMeta1'],7:['LW0','SW0'],8:['LW1','SW1']}.get(j,[])
  def vals(m):return [x['cycles'] for x in rows if x['valid'] and x['mode']==m and x['scenario'] in key]
  a,b=vals('BASE'),vals('SEHTAG')
  def avg(v):return statistics.mean(v) if key and len(v)==R*len(key) else '未验证'
  na=j in [4,5,6,9]
  table.append({'Operation / Scenario':name,'BASE':'N/A' if na else avg(a),'SEHTAG':avg(b),'Extra':'N/A' if na else avg([y-x for x,y in zip(a,b)]) if len(a)==len(b) else '未验证','Sec. stalls':'未验证，代理单列'})
  if key:
   sv=[int(x['sec_stalls'])/x['N'] for x in rows if x['scenario'] in key and x['mode']=='SEHTAG' and x['valid']]
   if len(sv)==len(key)*R:table[-1]['Sec. stalls']='CSR-local %.6f'%statistics.mean(sv)
  cov.append(dict(scenario=name,valid_components=len(b),sd=statistics.stdev(b) if len(b)>1 else 'N/A',status='缺场景' if not key else '详见逐轮'))
 stats=[]
 for key in sorted(set(x['input'] for x in rows)):
  v=[x['cycles'] for x in rows if x['valid'] and x['input']==key]
  stats.append(dict(input=key,rounds=len(v),mean=statistics.mean(v) if v else 'failed',sd=statistics.stdev(v) if len(v)>1 else 'N/A'))
 save('stats',stats)
 save('table_IV',table);save('coverage',cov)
 if bad:raise ValueError(bad)
 anchors=stream.test(run,save,full)
 for mode in ('serial','W8'):
  output=[dict(x) for x in table]
  for i,case in enumerate(('freepool','reuse','nearfull','release')):
   def m(g,k):return statistics.mean(x[k] for x in anchors if x['case']==case and x['mode']==g)
   a=m('BASE','net');b=m(mode,'net')
   output[i].update(BASE=a,SEHTAG=b,Extra=b-a)
   output[i]['Sec. stalls']=m(mode,'stalls')
  save('table_IV_'+mode,output)
  if mode=='serial':save('table_IV',output)
 for i in range(4):cov[i].update(valid_components=R,status='fixed layout diagnostics only',sd='see lifecycle_stats')
 save('coverage',cov)
 save('rounds',[{k:x.get(k,'N/A') for k in rows[0]} for x in rows]+[dict.fromkeys(rows[0],'N/A') | dict(input=x['case'],version=P('release_id').read_text(),scenario=x['case'],mode=x['mode'],round=x['trial'],warmup=0,N=x['N'],log=x['log'],valid=True,cycles=x['net'],emp_cyc=x['empty'],meas_cyc=x['gross'],sec_stalls=(x['stalls']*x['N'] if x['mode']!='BASE' else 'N/A')) for x in anchors])


