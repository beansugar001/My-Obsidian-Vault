from build import *
def docs(g,d):
    pkg='R14'+g
    tasks=json.loads(read(d/'config/tasks.json'))
    example=tasks[0]['id']
    intro={'A':"""# R14A　AES 加密与解密

服务器同学负责。正式共 10 个镜像。E 为加密、D 为解密。每方向 16 KiB × 140 遍，合计 2,293,760 字节。诊断为同一流程一遍。每次输出全部写回，保持原固件的状态延续。两个方向各有独立初值和参考结果。

|版本|执行平台|固定工作与差异|
|---|---|---|
|A0|原 RV32IM|复用 FW02、FW03 正式二进制|
|A1|原 RV32IM|成对调度独立访存，复用末轮判断地址|
|A2|IDX4|在 A1 上合并地址计算，保留真实访存|
|A4|本组 LX 扩展核|原程序先写表，新增 8 KiB 分布式存储镜像。按字节索引读表并异或，末轮单独执行|
|A5|同一 LX 扩展核|十轮共用轮密钥读取和状态提交，分支选择普通轮和最后一轮|

A3 预留给有来源与时序依据的标准 Zkne/Zknd 实现。本次没有可验收的该实现，A3 未测。LX 是新增架构，限 BASE_MODE、单写入者、全部初始化后的两个 4 KiB 表页。实现见 tinyriscv.v、id.v、ex.v。仿真逐次用原 RAM 检查镜像和运算。异步读对时序的影响待实现验证。A4 与 A5 均在诊断筛选阶段提出，所有版本同时报告，避免事后按加解密分别挑选。

M7−M6 必须等于 M8。计入完整数据处理，保持历史固件的轮密钥与表准备在外。passes.txt 逐行记录遍号、仿真周期、输出校验、累计读写计数。用 OpenSSL 独立生成的参考数据核对每遍和最终 16 KiB，参考脚本见 ref/refs.py。A2、A4、A5 每个正式方向各执行对应扩展 22,937,600 次。论文周期/字节与 MB/s 分别为 24 和 0.67、26 和 0.62。原核、IDX4、LX 分列。需要单独综合资源时，执行 python engine/common/dispatch.py --mode synth，包含 BASE、IDX、LX 三组。""",
    'B':"""# R14B　同一整核的 BF 与 IDX4 联合回归

同学二负责。先核对 4 个译码探针和 6 个完整长度的单遍诊断，再用同一套双扩展 RTL 跑 6 个正式镜像。最后自动综合四种配置，时间较长。

|任务|正式工作|用途|
|---|---|---|
|POP_B2、POP_BF|每版 8,192 字 × 1,200 遍|原指令程序与融合计数，M7−M6=M8。两者都在双扩展配置执行|
|F_B1、F_B3|加解密各 16 KiB × 120 遍|普通展开与 IDX4，分别 E4−E3、E8−E7。E0 为单独初始化|
|POP_BF_NEW、F_B3_NEW|与对应程序同规模|种子 0x14B01225，验证第二输入。独立于原输入列示|

BF 为 0x2B 的 funct7=0、funct3=0，IDX4 为 funct7=1、funct3=0 到 3。四个 DECODE 任务在 BASE、单 BF、单 IDX4、双扩展配置各执行 1,024 种组合及连续依赖、x0、跳转冲刷和加载相关。探针只判断功能。普通程序扩展计数必须为零，融合计数程序应出现 9,830,400 次 BF，F_B3 两方向合计 31,457,280 次 IDX4。检查每次扩展结果、完整输入和 LUT8 计数对照、已知向量、最终全部密文和还原明文。参考库生成脚本见 ref/refs.py。

Bitcount 参考 7 周期/字与 2.29 M字/s。Blowfish 加密为 40 周期/字节和 0.40 MB/s，解密为 42 和 0.38。只比较同一次正式运行内的两方向。

综合为独立 OOC 对照，默认器件 xc7z020clg400-1、顶层 tinyriscv、10 ns 同约束。需要换器件时统一设 R14_PART 并记录。报告见 work/synthesis。只报告综合资源及估算时序。综合失败仍自动收集仿真证据并标记 SIM_DONE_SYNTH_INCOMPLETE，修好后用 03_RECOVER。单独复核资源也可用 python engine/common/dispatch.py --mode synth。""",
    'C':"""# R14C　字符串检索双语料和留出输入

本机 Gemini 负责。全部使用同一原核。每项每轮 32,768 字节，32 字节模式，含末尾空格。诊断一轮，正式 250 轮，共 8,192,000 字节。共 10 个正式任务。

|输入|版本|核对|
|---|---|---|
|T2 作者 939 字节短文拼接截取|S3、S13、S14、S15|主对照，每轮 35 处，首处偏移 161|
|T1 原 R8C 语料|以上四版|0x13572468，16 个位置|
|T3 独立种子|S13、S14|0x14C01225，保持相同插入规则。只检验更换随机背景|

S3 是旧汇编扫描改为相同逐轮接口的 S3-R。S13 四次展开，S14 八次展开，S15 提前读取同组四个掩码。每轮计时覆盖实际检索、需要的掩码表重建及所有位置写回，排除语料生成和校验。RAM 0x2000D000 起每轮两字起止，M3 为全部差值之和，M10 和 M11 记录外层时间。0x20008000 起每个 32 位字保存两个偏移，奇数位置补 0xFFFF。主机复核全文、模式、全部命中、摘要及每一轮时间。因统一外层观测和程序版本变化，本轮重新测 S13，历史整批 S3 保留为对照。

论文参考 10 周期/字节、1.60 MB/s。主候选 S14_T2，S15_T2 为独立对照。固定输入重复结果用于验证稳定性。请保留随机语料、重复语料和全部超差版本。"""}[g]
    first=f"""# {pkg}　先读我

**正式执行只需 01_START，结束后把 RETURN 目录中本次最新的 RETURN_{pkg}_*.zip 原样发回。** 失败也发这个 ZIP。不要把下发包或整个 work 目录发回。

1. 解压至短英文目录，例如 D:/sim/{pkg} 或 /data/sim/{pkg}。避免空格、中文和同步盘。使用 64 位 Python 3.9+、可用的 Vivado Simulator，至少留 2 GiB 工作空间，建议 8 GiB。预编译 ROM 已随包附带。无需外接板卡、联网、第三方 Python 包或编译固件。B 包还需要 Vivado 综合工具和目标器件支持。
2. Windows 双击 01_START.cmd。若找不到工具，在同一命令提示符执行 call D:\\Xilinx\\Vivado\\2022.2\\settings64.bat 后运行 01_START.cmd。Linux 先 source 安装目录/settings64.sh，再 bash 01_START.sh。也可设 VIVADO_BIN 指向 bin。默认最多两路，内存紧张时设 CY63300_MAX_WORKERS=1。运行期间保持终端打开。
3. 自动检查文件、工具、空间和互斥锁，完成诊断后直接开始全量。无固定墙钟超时，保留仿真周期上限用于识别跑飞。05_STATUS 查看进度。02_SMOKE 仅作诊断。03_RECOVER 依据原始输出校验后跳过已通过项，中断镜像从首轮重跑。先确认原进程退出。04_COLLECT 对现有结果单独打包。Windows 用 cmd，Linux 用 bash 和同名 sh。
4. 出现 FAILED 或 INCOMPLETE 也请回传。若 Python 本身无法启动，先发终端报错。日志及短测不替代正式数据。正式循环上限、输入和纸面参考值已冻结。整包完成只表示功能和任务齐备。metrics.csv 的 formal 行中 both_in5=YES 才表示周期及 16 MHz 折算速率的未舍入偏差均在 ±5% 内。每字节或每字周期等于计时差除以实际工作量，折算速率为 16 除以单位周期。硬件扩展仅作独立仿真结果。
5. 复核人员在原下发目录执行 python -B review.py 回传ZIP路径。若专门复核诊断包，在命令末尾加 --smoke。需要重建时设置 RISCV_PREFIX 为 xPack GCC 8.3.0-2.3 的 riscv-none-embed- 完整前缀并运行 python -B rebuild.py。反汇编、源码和资源大小在 engine/table08/sources，参数见 build.json。config/iss_function.json 仅作离线功能检查。

"""+intro
    write(d/'00_先读我.md',first+'\n')
    matrix='\n'.join('|'+t['id']+'|'+','.join(t['defs'])+'|'+str(t['smoke']['rounds'])+'|'+str(t.get('formal',{}).get('rounds','仅译码'))+'|' for t in tasks)
    manual=f"""# 零基础手动 Vivado 仿真 · {pkg}

在 Windows 开始菜单打开 Vivado Tcl Shell 对应安装的命令提示符，或打开 cmd 后 call 安装目录的 settings64.bat。Linux 打开 Terminal，source 对应 settings64.sh。后续在操作系统命令行逐行运行。Linux 把 python 换成 python3。先进入本包根目录。执行 xvlog -version 和 python --version 确认工具。

## 逐项正式仿真

执行 python -B engine/common/dispatch.py --mode manual --task {example} --stage formal。该入口只运行选中镜像，自动核对功能。替换任务名重复操作。所有诊断任务用 --stage smoke。两种方式都能运行正式规模。01_START 或 03_RECOVER 会核对并补齐未完成任务。

## 逐条执行 Vivado XSim 命令

以下用空白工作目录举例。已用上面的单项入口完成同一任务时无需重复。

1. 在根目录运行 python -B engine/common/dispatch.py --mode prepare --task {example} --stage formal。只生成文件。打开输出的绝对目录，在此处启动命令行。
2. 查看 x.f 中的 RTL 及宏，顶层是 d3。e.f 指定快照 SNAP，go.f 指向本目录中正式 ROM 以及停驻地址。依次执行以下三条命令。Windows 请用 cmd，重定向保留原始文本日志。
~~~
xvlog -f x.f > compile.txt 2>&1
xelab -f e.f > elab.txt 2>&1
xsim -f go.f > run.txt 2>&1
~~~
3. 每条结束后检查日志。xvlog 编译 RTL，xelab 展开顶层，xsim 用 -runall 跑到停驻。默认 GUI 的 1000 ns 无法完成这项工作。需要波形时另复制该目录，用相同编译和展开命令，在复制目录将 go.f 末尾 -runall 换成 -gui，执行 xsim -f go.f，在 Scope 选择 d3/dut，添加时钟、PC、指令及写回信号，点击 Run All。调试波形单独保留，正式回包使用前面三条命令的原始日志。
4. run.txt 应有 BENCH_END 和 M、E 邮箱，旁边有 ram.txt。返回根目录执行 python -B engine/common/dispatch.py --mode import --task {example} --stage formal。导入只接收尚未占用的正式目录。失败时保留现场，执行 04_COLLECT。
5. 完成各项后运行 03_RECOVER，补齐缺项并自动打包。只想打包当前状态可运行 04_COLLECT。只回传 RETURN 下本次 ZIP。

|任务名|宏|诊断遍数|正式遍数|
|---|---|---:|---:|
{matrix}
"""
    write(d/'零基础手动Vivado仿真.md',manual)
