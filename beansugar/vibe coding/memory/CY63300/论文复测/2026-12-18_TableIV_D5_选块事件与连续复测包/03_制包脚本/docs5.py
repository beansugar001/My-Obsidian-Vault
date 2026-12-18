r="""Table IV D5｜Windows 运行与回传
1. 整包解压到短英文目录，如 D:\\TIV_D5。不要从 control 运行。不要单独拖出 cmd。需要 Windows 64位、Python 3.10、Vivado 2022.2 和 xPack riscv-none-embed GCC 8.3.0（含 objdump、objcopy）。将 Python、工具链和 Vivado bin 加入 PATH。D:\\Xilinx 默认路径自动识别。预留数 GB 并关闭休眠，不上板。
2. 双击 01_START.cmd。默认 XSim，校验文件和工具后运行5组独立自检，随后自动进入正式全量。自检19次不计入结果。正式72组，每组独立启动20轮，每轮100000次操作、配对或相应控制迭代，合计1440次启动。三种镜像是 C、ctrl、solo，统计输出 C、matched、solo。近满串行每次需扫描数百项，整套可能持续多天。不要同时打开同一目录的多个入口。
3. 看 results/xsim/FORMAL/full/rounds.csv。进度示例 full SEHTAG SEHTAGwarmPair_C_01/20。每组20/20并非整套结束。看到 SEND 才检查回传包。手动正式运行见 docs/零基础手动Vivado仿真.md，二选一。可选 Icarus 12，cmd 执行 01_START.cmd icarus，续跑和补收也加 icarus。
4. 完成后将 RETURN/RETURN_IV_D5_xsim_FULL_REVIEW_数字.zip 原样交负责人，附姓名、工具版本、机器、耗时和异常。不要只发截图。FAILED 失败包也发。断电或中断后确认进程已停，03_RECOVER.cmd 补收，先发送 RECOVER_UNVERIFIED 包，再用 02_RESUME.cmd 续跑。NO_DATA 表示无原始日志。没有 ZIP 请发 RETURN/bootstrap.txt、控制台文字和截图。不要手工删改文件。AUDIT_ONLY 只代表制包验收。
5. 本包不声称全部十行已复现。读 docs/方法与口径.md。第1行普通首次使用为诊断，第2至4行独立观察硬件服务时间，第5及10行只核历史证据，缺失不补。D4 原包含 D3/D2 保存在 control。
"""
put(a/'00_先读我.txt','\ufeff'+r)
put(a/'00_README.md','# '+r.replace('\n','\n\n'))
p=a/'docs/full.tcl'
put(p,read(p).replace('D4','D5').replace('780','1440').replace('39','72'))
p=a/'docs/零基础手动Vivado仿真.md'
s=read(p).replace('D4','D5').replace('780','1440').replace('39','72').replace('BASE 15、防护 21、W8 3','BASE 27、防护 36、W8 9').replace('W8.f 只配 SEHTAGpair_C.hex','W8.f 可配 SEHTAGpair、SEHTAGwarmPair、SEHTAGnear245 的三种镜像').replace('xsim WATCH -testplusarg ROM=../ROM_100k/SEHTAGLWhit_C.hex -testplusarg LIMIT=300000000 -gui','echo WATCH -testplusarg ROM=../ROM_100k/SEHTAGLWhit_C.hex -testplusarg LIMIT=300000000 -gui>watch.f\nxsim -f watch.f').replace('ATTR 为 D5 计数','WIN 是 D5 事件汇总，ATTR 是 D4 冻结分类')
put(p,s+"""
## 四、手动检查第一行
在上面 Windows cmd 的 echo 行把 SEHTAGLWhit_C.hex 换成 SEHTAGpair_C.hex。观察 dut 下 start、hat_enable、freeze、hat_valid、finish_op。展开 dut/u_hat/u_hat_par，添加 state、free_index、pool_found_comb、pool_idx_comb。Restart 后先 Run For 5 us，放大第一个 start。state=0 且 hat_enable 为1时接受请求，state=3 且找到有效块时截止。不要把一直为1的 pool_found_comb 单独当作终点。Run All 后在 A5 中核对 accept 和 pool_tick。窗口只用于看波形，正式回传走第一节。
自动 XSim 在 SEHTAG warmPair C 第1轮另存 allocation.vcd（前5微秒，含首批请求，属于预热样例）。正式事件查 events.csv 和原始日志。若使用 GUI 看近满场景，初始化时间更长，先定位正式快照。不要将窗口截屏代替原始日志。
""")
p=a/'docs/方法与口径.md'
put(a/'docs/D4_历史方法.md',read(p))
put(p,"""# D5 实验登记与结果解读

## 证据与主要假设
作者的第一行口述为找到空闲内存块即结束安全停顿。作者 reference/mcu_memory_security.v 的 SEARCH 选择槽，ALLOCATE 调用 find_free_pool_block()。32块组合优先查找不等于32拍。D5 继承D4核，保留每拍一槽串行查找，W8 只改分配。影子观察器按原函数优先级独立扫描低32块，不驱动核。src32ok5 表示一致，src32other5 表示前32块已无空位，本地256块仍可能成功，不能作为原32块实现的结果。原设计允许 QUARANTINE，当前实现只用 FREE/FREED，要求隔离队列先出队，绝不强行改成同一语义。每拍校验握手、块保留、地址、代际递增、FIFO出队、完成数、停顿和回填计数。未覆盖所有硬件异常路径。

## 冻结窗口
均按核时钟上升沿采样。A5 的 tick 为执行请求，accept 是空闲状态接受，slot_tick 是进入分配状态的前一个边沿，pool_tick 是接受有效块的边沿，valid 为 HAT 结果，finish 是执行端完成。检查从请求至完成前每一拍均冻结。本地事件主候选 [accept,pool_tick)，取 pool_tick−accept，依据是查找请求真正被接受后开始，首拍和找到当拍是否包含尚待作者确认。同步报 request_to_pool、through_pool（从请求包含找到拍）、accept_to_slot、post_pool、完整冻结、从复位至第二次快照累计。正常释放 F5 在串行匹配边沿入队，以 [accept,match) 作候选，另存结果有效与完整服务。M5 记录检查到允许，实际安全等待只计 mc_stall。服务周期 tick 至 finish 含两端，不等于 C 周期，也不代表架构退休。读写、元数据和配对用完成事件交叉验证。没有独立全核指令退休计数。CSR 0x7C3 仍作前后差分；普通总线保持可能重叠，不能相加。复位累计仅诊断。
 
## 矩阵
manifest.csv 逐项锁定。每轮重启，轮内连续、UART关闭，确定性无随机抽样。主组为串行 SEHTAG，BASE 采用D4重建的256块空闲链表，释放即回链。程序输入相同但内存复用历史可能不同。LW/LDMeta/SW hit 预热1000次。LWpaper、LDpaper、SWpaper 对九对象精确预热1000次，起始下标取负预热次数模9，保持正式从0开始的连续轮询。D4 的 miss 对照预热9000次。pair 沿用作者配对无预热，warmPair 预热1000对，near245 先保留245块再预热1000对，稳定占用245+8=253项，98.83%为重建条件，非作者明示。每轮100000对各含100000次分配和释放。ctrl 只替代正式目标，保留准备过程。九对象 solo 展开九次再处理余数。每组20轮，按样本标准差报告。不同条件不合并。
 
## 如何看结果
- rounds.csv 原始逐轮。WIN 数值是总和。first5 首用，used5 已出队重用，near5 近满重用，freefull5 满队列释放。每轮 N 与实测完成数交叉核验。第一次分配示例在 A5，按 pool_tick 减 accept 复算。events.csv 只摘取关键样例，统计覆盖全部。W8 不改变释放查找。
- stall_windows.csv 逐轮完整边界。lifecycle.csv 分开报告 C 镜像下首次、重用与释放的服务、等待、样本数、均值及标准差。第1行只取 pair 首用子集；有限池预热后无足够首次样本，不能称十万次纯首次分配。第2行 warmPair 验证出队地址重用，第3行 near245，第4行为 warmPair 满队列释放，不冒充未满释放。free-match 终点为匹配，不等价于完成。
- three_metrics.csv、summary.csv 中 C=(毛−空)/N，matched=(C净−ctrl净)/N，solo=精简净/N。辅助寄存器调度可能变化，不以差分取代原程序。沉淀在 volatile sink、地址索引和快照的耗时会留在 C 中。ctrl 等待必须为零，solo 丢弃部分结果，不能单凭它证明数据正确。单位每对或每迭代，勿除二。
- table_IV.csv 按三种口径分行。前四行仅在 C 行附硬件 service_cycles 和 event_wait，不能将配对结果写成独立 C 延迟。第5和10行未独立测试。第6–9行以 C 为程序主结果，读写等权为本组规则。与论文偏差=(复测−论文)/论文×100%，仅数值对照，超过10%复核，±15%不作为筛选条件。coverage.csv 为场景覆盖，不代表正式达标。
- 全量校验要求没有失败、1440条原始记录、72条汇总、30行分口径主表。FULL_REVIEW 表示程序完成，仍须复核。回传保留命令、版本、日志、源码及 seal.json。D4_历史方法仅解释旧版，D5以本文件为准。
""")

