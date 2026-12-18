p=a/'docs'
readme="""# Table IV D6｜作者回复条件下的整核 RTL 复测
1. Windows 64位，解压到短英文目录如 D:\\TIV_D6，不要双击压缩包内的脚本。只使用根目录，control 是封存的 D5。需要 Python 3.10、Vivado 2022.2 和 xPack riscv-none-embed GCC 8.3.0（含 objcopy、objdump），bin 目录加入 PATH。预留数 GB，关闭自动休眠。无需上板或等待100MHz布线。
2. 双击 01_START.cmd。默认 XSim，自动核对工具、封存哈希，跑6组独立自检，再自动进入全量。正式矩阵见 manifest.csv。72组×20轮，每轮100000次目标、配对或对应控制迭代，另外3次单样本 live253 诊断。每轮独立启动。自检19次、验收37次、单次诊断都不计正式均值。长任务可能数天，请确保供电。手动方法见 docs/零基础手动Vivado仿真.md。可选 Icarus 12 交叉验证，cmd 执行 01_START.cmd icarus，续跑补收也须带 icarus；不要并用同一目录。
3. 进度看 results/xsim/FORMAL/full/rounds.csv。20/20只是当前组。全量1440行，summary.csv 72行。查看 table_IV_primary.csv 与 docs/方法与口径.md。前四行是事件代理值，第1、4行为少量分层样本。第5、10行读历史记录，不是十行全部同口径测完。
4. 看到 SEND 后交 RETURN/RETURN_IV_D6_xsim_FULL_REVIEW_数字.zip 原包，附姓名、机器、工具、耗时和异常。失败交 FAILED；中断确认进程已停，双击03_RECOVER.cmd 补收，发 RECOVER_UNVERIFIED，然后02_RESUME.cmd 续跑。NO_DATA 表示没有日志。无 ZIP 发 RETURN/bootstrap.txt、控制台和截图。勿编辑、移动或复制单轮数据。AUDIT_ONLY 禁止作为正式结果。
"""
(a/'00_README.md').write_text(readme,encoding='utf8')
(a/'00_先读我.txt').write_text(readme,encoding='utf-8-sig')
for f in [p/'full.tcl',p/'零基础手动Vivado仿真.md']:
 s=f.read_text(encoding='utf8').replace('D5','D6').replace('WIN 是 D6','D6 是新增事件，WIN 是旧版').replace('5组','6组')
 if f.suffix=='.md':s+="""
## 五、D6 复核
XSim 先执行6组自检。进入正式任务后每个模式先自动进行一次 live253，STEP 只对72个主组提示。第1个 RUN 之前会构建 BASE 诊断，可能等待较久。单独看近满波形把 ROM 换成 SEHTAGlive253_C.hex，只有一次测量，不能纳入 full 统计。普通分配用 SEHTAGpair_C.hex。BASE 观察 m0_req、m0_addr、m0_we，链表头0x20008004。观察缓存时展开 dut/u_mc_t4，添加 valid、line_oid、gen、hit，核对 dut/src_oid、snap、mc_stall、mc_refill_done、fault_o。注意复位后分配已填入缓存，cold 指无软件预热。全量会自动归档首批分配 VCD 和逐轮日志。手动单波形不计正式成绩。
"""
 f.write_text(s,encoding='utf8')
(p/'方法与口径.md').write_text("""# D6 预登记及十行映射
依据作者 TDSC_Response_含实验 的 R2-Q4-1 和时序安全流程。RV32IM、-O2、ILP32、裸机、UART禁用。256项HAT、64字节块、4位标签、8项缓存、8项隔离、4项recent-free。串行主组，W8只改分配搜索。未做 Verilator 5.020 或 Zynq-7020 同ELF板测。D5对照在control。XSim和Icarus单列，时钟周期不证明100MHz收敛。旧手册仅供历史对照。
 
## 指标与边界
程序主值 (gross−empty)/N，Extra 为防护减 BASE，安全停顿为两次0x7C3差值/N。观察器独立核对同窗口冻结、各原因并集与快照，预热、总线和清理分开。D6行保留补充计数；跨轮按算术平均与样本标准差。matched 再减去目标的控制循环净值，solo 去掉辅助处理，均为诊断；不要根据误差切换。十万次连续，独立20轮；相同确定性输入，无随机抽样。配对单位是对，不除二。主预热1000，九对象 paper 组实际1000次，旧 miss 对照9000次，pair 无预热复现公开C。先在 ELF 核对 head 地址。统一以反汇编、快照和实际事件三者核对，未知值、事件错位、校验失败中止正式组。相对差百分比为(复测/论文−1)×100，超过10%须给证据；15%仅作目标。确定性重复不等于不同工作负载。
 
## 结果文件
table_IV_primary.csv 为十行索引，table_IV.csv 提供其他口径，rounds.csv 是逐轮原始数据。前四行只在 C 索引附上事件代理值，非论文净循环值，误差只作量级对照。BASE 以CPU总线请求读链表头至写回该头含首尾，按中间读块或写块区分弹出/压回，B6保留PC。防护以执行请求到完成含首尾。二者起止不同，不把相减直接解释成纯防护代价。事件均值与分母见 event_audit、lifecycle、stall_windows、events 和日志。A5示例由pool_tick减accept复算，另列请求到选块、含选块拍、结果有效、完成和完整CSR。主候选[HAT接受,选块)，全程须连续冻结；作者只明确了第一行终点。F5为接受至匹配候选，匹配边沿同步入队。硬件服务和单条指令退休不可混用。无完整退休计数。
 
1. pair 中真实 MEM_FREE 新建，另用物理首用数交叉验证。9个首用样本/轮，仅诊断，BASE取同轮pair整体均值。
2. warmPair 先预热1000对。检查隔离队头出队后下一次分配的实际地址、代际和占用。限定单一待复用块轨迹，不证明多个待复用块任意顺序。
3. near245 预置245个存活对象，稳定隔离8，存活95.70%，合计98.83%。另看 live253_diagnostic.csv，预分配253个存活对象、0隔离，独立冷态测下一次分配释放。二者不得混报。分配必须不覆盖存活槽，核对位图及返回地址；原32块函数只作旁路低32块优先级对照。实际布局未披露。
4. pair 前8次未满释放为正常释放诊断，检查QUARANTINE、magic=DE和队列顺序；队满逐出在warmPair中另列。BASE取pair全轮。
5. 历史exp05核对1000次异常数及XZ，未确认不入队和作者计时口径。历史数见上级historical_only.csv，不能充当D6。
6–9. LDMeta、受检LW/SW分别统计，读写等权为本组选择。D6在分配完成装入元数据，命中同时比地址范围、有效OID和16位代际；10位本地槽号承载256项，非全宽pid。原地址范围旁路、寄存器影子传递和合法性判定保留。相同标签的控制场景维持 D5 POL=3 年龄替换，不主张复现其他实验的热点策略。无软件预热的LDMeta现在预期分配已填入。统计正式每次放行的pid一致性、回填数和真实堆请求；pidpass含回填后放行，不是首次命中次数。M5到放行不等于退休。代码见 rtl/metacache_t4.v、tinyriscv.v、tb.v。保持同ROM；不能把不同口径填为作者原测。
10. 历史exp10四个TRAP子项各10000次，复核故障数及XZ。检测→处理入口和禁止提交证据仍须原始波形核实，禁止用原8拍直接填入。history.csv 为原始CSV筛选，历史来源和整份哈希见history_source.txt。第5、10行按原任务书不新增异常程序。
 
## 归档
分配波形截前5微秒，含预热，非全程波形。自检与正式使用独立进程。每轮保留源码、命令、哈希、日志、反汇编。恢复须核签名与原日志，近满单样本重新测。R8和本包无依赖。表中缺证位置不赋0。
""",encoding='utf8')

