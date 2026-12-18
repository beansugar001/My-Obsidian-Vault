from pathlib import Path as P
for p in P('d4src/TIV_D3').rglob('*'):
 if p.name not in ['00_README.md','方法与口径.md','零基础手动Vivado仿真.md','full.tcl']:continue
 s=p.read_text(encoding='utf8')
 if p.name!='方法与口径.md':
  s=s.replace('D3','D4').replace('CHECK、D4','ATTR、CHECK、D3').replace('260','780').replace('13','39').replace('.hex','_C.hex')
  if p.name=='00_README.md':
   s=s.replace('summary.csv、','three_metrics.csv、summary.csv、').replace('只在 summary.csv','在明细与 summary.csv').replace('D2 对照包','D3 原包见 control/TIV_D3.zip。D2 对照包')
  if p.name.startswith('零'):s+="""
## 三、怎样检查三条路径
一次 STEP 按提示依次跑 C、ctrl、solo。单独看波形时将 _C.hex 改成 _ctrl.hex 或 _solo.hex，ctrl 正式段应无目标事件。控制台 D3 是兼容的旧邮箱记录名，顶层仍叫 d3。ATTR 为 D4 计数。手动 STEP 与自动入口运行同一脚本和正式矩阵。在 Vivado GUI 的 Tcl Console 中不保证能交互，请用独立 Tcl Shell 或 cmd。正式 39 组包括 BASE 15、防护 21、W8 3。每种模式下都要跑齐，核对 780 条原始记录和 39 条汇总，确认没有 errors.csv。
"""
 else:
  s=s.replace('# D3','# D4').replace('每组分别重新启动','每组分 C、ctrl、solo 三个镜像，各重新启动')
  s+="""
## D4 三种口径和检验边界
- C 为主，保留 D3 正式 ROM。净值是毛周期减实测空循环，除以目标次数。读、LDMeta 与配对沿用作者流程。写为本组补充。一次 warm 对九对象场景代表一轮九次，即9000次预访问，配对无预热。
- matched 为配对差分。对同轮同模式同输入分别求 C 净值和 ctrl 净值，再相减除以次数。读以已知值代替访存，LDMeta 用地址代替返回值，写只保留操作数，配对以固定有效地址模拟返回并保留结果处理。见 engine/variant.py 和各镜像 .dis。寄存器分配、依赖和调度可能变化，不能保证只删一条机器指令，负差也保留。ctrl 安全等待必须为零。
- solo 为精简循环。读或 LDMeta 不累计结果，写零并回读核查，配对保留指针检查。九对象固定寄存器展开，11111轮再加1次，共100000次，空循环扣11111轮。快照、尾部和装载操作数成本可能残留。solo 验证事件数量，丢弃读结果的路径不证明数据正确。不能按离论文距离选择口径。
- 三条路径在 three_metrics.csv 并列分行，summary.csv 报20轮均值和样本标准差。table_IV.csv 每行分三种 scope，配对见 summary 而不拆分。rounds.csv 逐轮保留前后时刻、毛值和等待分类，所有计数均按正式目标数归一，BASE 安全停顿不适用。
- 公开头文件定义读取，未确认作者硬件计数使能。重建计数在第一个0x7C3采样拍至第二个采样拍之前，计入未完成分配、未完成释放、缓存等待的并集，重叠只算一次。CSR 差值、邮箱和观察器须一致。pre 是首快照前累计，init_warm 包含初始化与预热，empty_wait 单独核对，bus_hold 可重叠，不累加。自检 cold 为不预热 LDMeta，必须1次未命中并出现回填等待。零值不补偿。本包不测异常处理阶段。
"""
 (P('TIV_D4')/p.relative_to('d4src/TIV_D3')).write_text(s,encoding='utf8')

