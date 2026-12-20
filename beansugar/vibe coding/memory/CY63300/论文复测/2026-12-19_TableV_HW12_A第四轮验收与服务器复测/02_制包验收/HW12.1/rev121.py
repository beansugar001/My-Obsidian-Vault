from pathlib import Path as P
import hashlib,zipfile,sys,shutil
source=P(r'D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\2026-12-19_TableV_HW12_A第四轮验收与服务器复测\01_发包\TV12.zip')
h=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert h(source)=='b74704e2469af9136f32cbafb3aa313baf4fae6696306f68e1aa2017bd54cdbe'
r=P('Audit121/TV12');e=r/'engine'
with zipfile.ZipFile(source) as z:z.extractall(r.parent)
def put(p,s):p.write_bytes(s.encode('utf8'))
p=e/'main.py';s=p.read_text(encoding='utf8')
def sub(a,b):
 global s
 assert a in s,a
 s=s.replace(a,b)
sub("status+' HW12 '","status+' HW12.1 '")
sub("def summary():",'''def hat_resources(d):
 # Require the u_hat instance itself, not the sum of its parent and children.
 rows=[[x.strip() for x in line.strip().strip('|').split('|')] for line in read(d/'synth_h.rpt').splitlines() if line.strip().startswith('|')]
 cols=next((row for row in rows if row[0]=='Instance'),[])
 hats=[row for row in rows if row[0]=='u_hat']
 if len(hats)!=1 or not all(k in cols for k in ['RAMB36','RAMB18']):return None
 try:return sum(float(hats[0][cols.index(k)])*factor for k,factor in [('RAMB36',1),('RAMB18',.5)])
 except (ValueError,IndexError):return None
def review(j,d,v):
 notes=[]
 console=read(d/'console.log')
 count=re.search(r'(?m)^HW12_LOOP_COUNT (\\d+)',console)
 if not count or int(count[1]) or 'LUTLP-1#' in read(d/'loops.rpt') or re.search(r'checking loops\\s*\\([1-9]',read(d/'check_timing.rpt'),re.I):notes.append('loop_or_missing_check')
 if v[2]:notes.append('latch')
 hs=read(d/'synth_h.rpt')
 req=[]
 if 'SEHTAG' in j:req+=['u_hat','u_mc_t4','u_bnbcache','u_fnld','u_fnst','u_ldptr']
 if j.endswith('SOC'):
  req+=['u_ram','u_rom','plm_0','gpio_0','spi_0','timer_0','uart_0']
  for k in ['u_uart_debug','u_jtag_top']:
   if j.startswith('no_debug.'):
    if re.search(r'\\|\\s+'+k+r'\\s+\\|',hs):notes.append('unexpected_'+k)
   else:req.append(k)
 for tag in req:
  if not re.search(r'\\|\\s+'+tag+r'\\s+\\|',hs):notes.append('missing_'+tag)
 hat=hat_resources(d)
 if j.startswith(('bram.','both.')) and (hat is None or hat<1):notes.append('check_u_hat_BRAM')
 return notes,hat
def summary():''')
sub("FF_pct,dir","FF_pct,dir,HAT_BRAM,review_notes")
sub("+['']*8","+['']*10")
s=s[:s.index("   count=re.search")]+"""   notes,hat=review(j,d,v)
   flagged=bool(notes)
"""+s[s.index("   flags.append"):]
sub("d.name])","d.name,hat if hat is not None else '',','.join(notes)])")
i=s.index("    if id.startswith('SEHTAG'):")
s=s[:i]+s[s.index("    need((d/'synth.dcp')",i):]
sub("check failed jobs, LUTLP-1 or latch","review results.csv and individual logs")
sub("if a in vals and b in vals:w.writerow([a,b]+[y-x for x,y in zip(vals[a],vals[b])])","if a in vals and b in vals:w.writerow([a,b]+[y-x for x,y in zip(vals[a],vals[b])]+['REVIEW' if any(review(k,W/done[k],vals[k])[0] for k in (a,b)) else 'SYNTH'])")
sub("'delta_LUTRAM']","'delta_LUTRAM','pair_status']")
sub("if d.parent==W and old['sig']==sig", "if d.parent==W and old['job']==mark.stem and d.name.startswith(mark.stem+'_') and old['sig']==sig")
sub('dict(dir=d.name,hash=key(d),sig=sig)','dict(job=j,dir=d.name,hash=key(d),sig=sig)')
sub("stage+'_'+stamp())","stage+'_'+stamp())")
sub("prev=sorted(work.glob(stage+'_*'))","prev=sorted(d for d in work.glob(stage+'_*') if d.is_dir() and (d/'started.txt').exists())")
sub("if act=='resume' and not prev:raise RuntimeError('No previous formal run; use START')","""if act=='resume' and not prev:raise RuntimeError('No previous formal run; use START')
 if act in ['run','smoke']:write(W/'started.txt',time.ctime())""")
sub("for l in read(E/'SHA256.txt').splitlines():","""need(read(E/'jobs.txt').splitlines()==jobs and len(set(jobs))==11,'jobs.txt mismatch')
 for l in read(E/'SHA256.txt').splitlines():""")
sub("write(W/'platform.txt'", "write(W/('platform_'+stamp()+'.txt')")
sub("  if p.exists():need(read(p)==sig", "  if p.exists():need(read(p)==sig")
sub("  summary()\n  need(summary()", "  summary()\n  need(summary()")
sub(" if stage=='run':\n  for j in jobs:", " if stage=='run':\n  summary()\n  for j in jobs:")
sub("if act in ['collect','pickup']:\n collect", "if act in ['collect','pickup']:\n collect")
sub("  for p in W.rglob('*'):", "  sums=[]\n  for p in W.rglob('*'):")
sub("not in p.parts:f.write(p,p.relative_to(W))","""not in p.parts:
    f.write(p,p.relative_to(W));sums.append(sha(p)+'  '+p.relative_to(W).as_posix())
  f.writestr('evidence.sha256','\\n'.join(sums)+'\\n')""")
sub("need(bus,'no bus trace')","""need(len(bus)==12,'expected six exact write/read pairs')
   for i,(addr,value) in enumerate([('40000000',5),('30000008',432),('50000000',16),('10000008',312),('70000000',175),('20000000',81)]):
    need(bus[2*i].startswith('BUS '+addr+' we=1 w=%08x '%value) and bus[2*i+1].startswith('BUS '+addr+' we=0 ') and bus[2*i+1].endswith('r=%08x'%value),'bad device transaction '+addr)""")
sub("  for j in jobs:\n   if j not","  for j in jobs:\n   if j not")
sub("  code=sp.call(cmd,cwd=d,stdout=f,stderr=sp.STDOUT)","  code=sp.call(cmd,cwd=d,stdout=f,stderr=sp.STDOUT)")
put(p,s)
for p in e.glob('*/*_test.v'):
 s=p.read_text(encoding='utf8')
 if 'module cpu_test;' not in s:continue
 i=s.index('if(x.m0_req_i && x.m0_we_i')
 j=s.index('mask=mask|',i)
 s=s[:i]+"""if(x.m0_req_i!==0 && x.m0_req_i!==1)$fatal(1,"unknown request");
if(x.m0_req_i && ^{x.m0_we_i,x.m0_addr_i}===1'bx)$fatal(1,"unknown address or enable");
if(x.m0_req_i && !x.m0_we_i && ^x.m0_data_o===1'bx)$fatal(1,"unknown read");
if(x.m0_req_i && x.m0_we_i) begin
 if(^x.m0_data_i===1'bx)$fatal(1,"unknown write");
 case(x.m0_addr_i)
  32'h20000000: expected=6'b000001;
  32'h10000008: expected=6'b000010;
  32'h30000008: expected=6'b000100;
  32'h40000000: expected=6'b001000;
  32'h50000000: expected=6'b010000;
  32'h70000000: expected=6'b100000;
  default:$fatal(1,"unexpected write address");
 endcase
end else expected=6'b0;
if({x.s6_we_o,x.s5_we_o,x.s4_we_o,x.s3_we_o,x.s2_we_o,x.s1_we_o}!==expected)$fatal(1,"write routing error");
"""+s[j:]
 put(p,s.replace("module cpu_test;","module cpu_test;\nreg [5:0] expected;"))
p=e/'build.tcl'
s=p.read_text().replace('get_drc_violations -quiet -of_objects $checks','get_drc_violations -quiet LUTLP-1*')
s=s.replace('set part xc7z020clg400-1','set part xc7z020clg400-1\nif {$task ni {synth probe}} {error "HW12.1 supports probe and synth only"}')
s=s[:s.index('if {$task eq "route"}')]+s[s.index('puts "SUCCESS'):]
s=s.replace('if {$task eq "elab"} {synth_design -rtl {*}$args} else {','')
put(p,s)
for p in [r/'00_先读我.txt',e/'README.md']:
 s=p.read_text(encoding='utf8').replace('HW12 ','HW12.1 ').replace('HW12 ·','HW12.1 ·')
 put(p,s+"""
HW12.1 修订说明
完整解压到新的短英文目录，不要覆盖 TV12 旧结果。11 组规模和综合 RTL 不变。results.csv 的 HAT_BRAM 取 u_hat 层次 RAMB36 + RAMB18/2，空白代表该层次无可用读数。REVIEW 出现时查看 review_notes 和同目录原报告。资源保留，不能据此宣称通过。delta.csv 的 pair_status 标明是否涉及待复核组。补收包 evidence.sha256 用于检查已收集证据。断点仅限同目录、同一组、相同工具和输入输出哈希。正式计算不需要板卡。服务器使用 01_START，勿手工运行内部脚本替代正式流程。
""")
m=e/'SHA256.txt'
put(m,''.join(h(p)+'  '+p.relative_to(r).as_posix()+'\n' for p in sorted(r.rglob('*')) if p.is_file() and p!=m))
with zipfile.ZipFile('TV12_1.zip','w',8) as z:
 for p in r.rglob('*'):
  if p.is_file():z.write(p,p.relative_to(r.parent))
with zipfile.ZipFile('TV12_1.zip') as z:
 assert not z.testzip()
 z.extractall(sys.argv[1])
print(h(P('TV12_1.zip')))

