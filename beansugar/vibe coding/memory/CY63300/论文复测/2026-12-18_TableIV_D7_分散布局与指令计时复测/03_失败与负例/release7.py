from pathlib import Path as P
import shutil,zipfile,hashlib,json
a=P('TIV_D7')
def edit(f,*pairs):
 p=a/f;s=p.read_text(encoding='utf8')
 for x,y in pairs:s=s.replace(x,y)
 p.write_text(s,encoding='utf8')
edit('engine/tb.v',('integer sample;', '''integer sample;
reg [31:0] head7;'''),(' if(!$value$plusargs("ROM',' if(!$value$plusargs("HEAD=%h",head7))head7=32\'h20008004;\n if(!$value$plusargs("ROM'),("m0_addr==32'h20008004","m0_addr==head7"))
edit('engine/build.py',(' if x:\n  opts=m+\'_\'+k', ''' if m=='BASE' and any(v in k for v in ['pair','Pair','near245','live253','scatter']):
  sym=P(k+'.symbols')
  sym.write_text('')
  run(['riscv-none-embed-objdump','-t',k+'.elf'],sym)
  addr,=[line.split()[0] for line in sym.read_text().splitlines() if line.split()[-1:]==['head']]
  if int(addr,16) not in (0x20008000,0x20008004):raise ValueError(addr)
  args.append('+HEAD='+addr)
 if x:
  opts=m+'_'+k'''),("args[1][1:]+' -runall'","args[1][1:]+' -runall'"),("args[1][1:]+' -runall\\n'","args[1][1:]+''.join(' -testplusarg '+p[1:] for p in args[2:])+' -runall\\n'"))
edit('engine/dispatch.py',('def report7(*a):pass',P('report7.txt').read_text()),('if stage==\'selftest\' and not x:',"if stage=='selftest' and not x and m!='BASE':"),('check(len(chosen)==5 and all(','''check(len(chosen)==5 and all(int(v['pass'])==1 and int(v['meas_cyc'])-int(v['emp_cyc'])==int(v['net_cyc']) and '''),("if idx<4:\n   t.update","if idx<4:\n   t.update"),("or (m=='W8' and i==4)","or (m=='W8' and i==4)"),("if stage=='selftest' and not ((","if stage=='selftest' and not (("))
for f in ['docs/full.tcl','docs/零基础手动Vivado仿真.md','00_README.md','00_先读我.txt']:
 edit(f,('D6','D7'),('D5','D6'),('1440','1860'),('72组','93组'),('72行','93行'),('72个','93个'),('72 prompts','93 prompts'),('另外3次','另外4次'),('链表头0x20008004','链表头以 ELF 符号 head 为准，BASEscatter 手动需补 -testplusarg HEAD=20008000'))
d=a/'docs'
shutil.copyfile('TIV_D6/docs/方法与口径.md',d/'D6_历史口径.md')
(d/'方法与口径.md').write_text("""# Table IV D7 预登记与读表指南

作者回复 R2-Q4-1 与公开 C 是依据。D6 原包见 control。CPU 整核 RTL，RV32IM ILP32 -O2，裸机无 UART，256 项 HAT、64 B 块、4 位标签、8 项 MetaCache 与 8 项隔离。XSim 主跑，Icarus 交叉验证，未上板也不证明 100 MHz 收敛。主实验预热 1000，100000 次 × 20 独立启动。19 次自检、37 次验收、单次 live253 均排除。manifest 含 93 组，包括旧程序 pair 不预热及旧九对象 9000 次预热对照。重复相同输入只检验重复性。

|行|输入和证据|限制|
|---|---|---|
|1|pair 开始的 9 个新槽，accept 至 pool 选定，另记 request 到 finish 含端点|无预热的启动分层，非十万次新块分配|
|2|warmPair 逐次校验 FIFO 淘汰和地址返回|只在队满稳态统计重用|
|3|near245 和 scatter，看 near.csv 的 search、accept_to_pool、alloc_service|近满布局是重建假设|
|4|pair 首 8 次非满释放，accept 至地址匹配，另记 valid 和 finish|队满淘汰另列，非十万次普通释放|
|5|historical_only.csv 的 exp05，查 pass、faults、XZ、净周期|历史 1000 次，不计新轮次|
|6|LDMetahit，命中与 PID、代际逐次检查|缓存命中允许冻结为零|
|7|LDpaper 轮换九对象，miss 和 fills 须等于 N|与旧 LDMetamiss 分列|
|8|LWhit 和 SWhit 分列，汇总等权|写匹配差不解释为单条延迟|
|9|LWpaper 和 SWpaper 分列，检查回填、读累加与写回|旧 LWmiss、SWmiss 单列|
|10|historical_only.csv 四条 trap 历史记录，按越界与 UAF 区分|每项 10000 次，不合并为新测|

任务书要求 5、10 只核已有异常证据。源表位置与 SHA 见 engine/history_source.txt。第 1 至 4 行只看服务和事件列，BASE 链表与保护硬件窗口不等长，禁止直接相减。aligned.csv 对比同预热、同 N、同操作的 C 净值，分配释放按整对，不能除二。BASE 使用软件自由链表，运行时从 ELF 读取 head。C = (gross−empty)/N；matched 再减相同辅助控制净值，只是边际成本；solo 用寄存器每组九条再补一条，扣 N//9 组循环，包含准备余量。cache.csv 分列三者，不择优。summary.csv 为逐组均值与样本标准差。table_IV_primary.csv 保留 C 口径与事件分栏。Extra 只对同单位配对。偏差按 (实测/论文−1)×100%，超过 10% 查证据，15% 仅作目标。

近满连续组保留 245 个对象，分散组先真实分配 254 个再依次释放 98、3、217、147、68、71、8、201、73（Python Random(20261218).sample(range(254),9)）。两组稳态 245 活跃、8 隔离、3 空位。固定分散样本不能推断随机总体。串行主组，W4、W8 只改分配宽度，释放仍串行。每笔用实际槽号验证搜索拍数等于 floor(slot/width)+1，失败即报错。live253 是独立无隔离诊断。

安全停顿主计数为 0x7C3 前后差/N，与同窗口 freeze、分配、释放、回填去重核对。stall_windows.csv 与 events.csv 给出波形事件，accept 到 pool 取左闭右开，另列包含选中拍的请求窗口；释放匹配和访存放行是重建边界。缓存 M5 从首次请求至许可。前若干笔保留逐拍时间戳，所有操作累计。VCD 为起始片段，非全程。失败回传 FAILED，缺少事件不能当作 0。正式回传须人工核查异常、分母、反汇编和控制流。
""",encoding='utf8')
files=[p for p in a.rglob('*') if p.is_file() and not set(p.parts)&{'results','RETURN','__pycache__'}]
(a/'seal.json').write_text(json.dumps({p.relative_to(a).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.name!='seal.json'}))
with zipfile.ZipFile('TIV_D7_release.zip','w',8) as z:
 for p in files:z.write(p,p)
