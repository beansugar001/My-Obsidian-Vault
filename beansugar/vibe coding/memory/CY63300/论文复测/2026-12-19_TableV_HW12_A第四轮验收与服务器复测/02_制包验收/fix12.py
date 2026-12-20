from pathlib import Path as P
e=P('HW12build/TV12/engine')
for k in ['bram','both']:
 p=e/k/'rtl/tinyriscv.v'
 b=p.read_bytes()
 old=b'assign check_addr = (ex_mem_we_o == '+bytes([96])+b'WriteEnable) ? ex_mem_waddr_o : ex_mem_raddr_o;'
 assert b.count(old)==1
 p.write_bytes(b.replace(old,b"""// Check the decoded store address before gating write enable with the check result.
    assign check_addr = (ie_inst_o[6:0] == 7'h23) ? ex_mem_waddr_o : ex_mem_raddr_o;"""))
p=e/'build.tcl'
s=p.read_text().replace('write_checkpoint synth.dcp',"""write_checkpoint synth.dcp
set checks [get_drc_checks -quiet LUTLP-1]
if {![llength $checks]} {error "LUTLP-1 check missing"}
report_drc -checks $checks -file loops.rpt
set loop_violations [get_drc_violations -quiet -of_objects $checks]
puts "HW12_LOOP_COUNT [llength $loop_violations]"
check_timing -verbose -file check_timing.rpt
report_timing_summary -report_unconstrained -file timing_synth.rpt""")
p.write_text(s)
p=e/'main.py'
s=p.read_text().replace("['synth.dcp','synth.rpt','synth_h.rpt','console.log']","['synth.dcp','synth.rpt','synth_h.rpt','console.log','loops.rpt','check_timing.rpt','timing_synth.rpt']")
s=s.replace(' vals={};hier=[]',' vals={};hier=[];flags=[]').replace("  for j in jobs:\n   if j not","  for j in jobs:\n   if j not")
s=s.replace("w.writerow([j,'REVIEW' if v[2] else 'SYNTH'", """count=re.search(r'(?m)^HW12_LOOP_COUNT (\\d+)',read(d/'console.log'))
   flagged=not count or int(count[1])>0 or 'LUTLP-1#' in read(d/'loops.rpt') or v[2]>0
   flags.append(flagged)
   w.writerow([j,'REVIEW' if flagged else 'SYNTH'""")
s=s.replace("return len(vals)==len(jobs) and not any(v[2] for v in vals.values())","return len(vals)==len(jobs) and not any(flags)")
s=s.replace("check failed jobs or latch","check failed jobs, LUTLP-1 or latch")
p.write_text(s)
p=e/'README.md'
p.write_text(p.read_text(encoding='utf8')+"""
## 组合环路核查

A 回传 G01 与 G15 的布线报告均出现 LUTLP-1。bram、both 两组统一改为根据执行级 store 操作码选检查地址，避免用已受边界检查结果控制的写使能反选地址。真实写入仍由原写使能门控。该变化可能影响被取消的写操作，尚未完成所有异常及中断路径的等价证明。两组对照只变影子表。服务器保存 loops.rpt、check_timing.rpt、timing_synth.rpt，发现锁存器或组合环路标 REVIEW，最终可能为 FAILED，仍应回传。不得放宽约束隐藏告警。综合期未报环路不能证明布线后无环路。后续实现另行立项。
""",encoding='utf8')

