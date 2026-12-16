# CY63300 内部复测 · 角色 B

只需接收这一份包，不依赖另一位同事、原工程盘符或外部开发板。先读 TASK.md。禁止连接板卡、烧录、操作 NVR 或把任何 PC 结果写成实物实测。可把 PROMPT.md 交给本地助手。

## 环境和顺序

建议短英文路径，如 D:/cy/CY_B 或 ~/CY_B。Windows 在已加载 Vivado settings64.bat 的命令行中运行，Linux 先加载对应 settings64.sh。需 Vivado 2022.2 含 xc7z020clg400-1 与 XSim，Icarus Verilog 12（iverilog 和 vvp）、GCC、Python 3.10，均加入 PATH。其他版本单列。Python 仅标准库，禁用 -O，Linux 可把 python 换为 python3。建议预留 10 GB 临时空间，每人同一目录只跑一个 Vivado 进程。

在本目录运行以下命令。已分配角色，脚本自动读取 ROLE。

    python team.py check
    python team.py list
    python team.py run
    python team.py power ref share
    python team.py offline

check 核对原件哈希、工具可用性、一次 MetaCache 整核试跑并生成正式综合的 Tcl 预览，不做单独 RTL 展开。run 依次运行本角色默认矩阵，每项先用 Icarus 做 CRC32、AES、HAT、MetaCache 回归，再综合、布局、布线。默认各四线程，单个外部命令超时 90 分钟。offline 自动跑表 XIV 小样、全量和表 VIII 主机测试，可在独立机器先做。单独命令见 offline/README.md，只运行角色 B。未接收对方结果时不用运行 merge.py。

若全部环境已就绪，也可用 python team.py all 替代以上步骤。它只执行自动部分并生成初包。任务书中的人工分析、候选 RTL 和结论需要另做。单项出错继续其余任务，详情见 out/batch_errors.txt。预检失败时请先检查环境。脚本默认跳过输入未变的已完成实现。若某项中断，把 out 下对应子目录移到包外留存后再重跑该项，例如 python team.py run ref。失败项要在 NOTES.md 记录，保留首轮日志。不要覆盖已跑过的不同版本。

## 验收和回传

1. 新候选只改 fpga/rtl/candidate。该目录用 init 生成。禁止改器件、时钟例外、保护功能、测试台、目标值或将失败删掉。若不具备安全等价修改的条件，回传原始实验和具体阻塞。四个回归只覆盖指定负载，新增流水级要补针对性测试。
2. 查看 out/各任务下 reg.json、timing.rpt、setup.rpt、hold.rpt、route.rpt、drc.rpt、hier.rpt 和 power.rpt。WNS 或 WHS 为负就未达标。即使显示 CHECK_REPORTS，仍需核对 TNS、THS、脉宽、布线完成度、时钟、异常约束、未约束路径及严重 DRC。时序通过仅限本 OOC 时钟范围。1000/(目标周期−WNS) 只作估算。
3. 填写 NOTES.md。执行 python team.py pack，回传最新的 RETURN_B_时间.zip。该包包括两份离线结果、源代码候选、命令、报告、日志、功耗活动、out/summary.csv 与 pending.json。pending 只核对默认任务产物，不能代替质量验收。自增测试或补充记录放到 out/extra/ 下，使用 .v、.md、.txt、.csv、.log 或 .json。日志可能含本机路径和主机名，请仅回传给负责人。原始 DCP、工作库和波形留在自己机器备查。
4. 若机器没有 Vivado 或某个工具暂不可用，其余任务可分开执行，有结果即可 pack。不要将中断记为通过。

## 数据口径
fpga 和 offline 是独立的 RTL 快照。fpga 使用重建 V7 Xilinx 整核，offline 为原表 XIV 等频访问工程。两个目录不能互换。论文和历史参照见 BASELINE.md。表 VIII 的 8 项均为软件准备，原始输入和限制在 offline/prep/SCOPE.md。


## 给执行人的交接清单

- 开始时记录 OS、Python、GCC、Icarus、Vivado 版本以及器件是否可选。Windows 在 cmd 内可先 call D:\Xilinx\Vivado\2022.2\settings64.bat，盘符按实际安装修改。Linux 示例为 source /opt/Xilinx/Vivado/2022.2/settings64.sh。不要直接在 ZIP 内运行。
- 只想按顺序执行默认任务时运行 python team.py all。每项都保存原始日志，跑完再按 TASK.md 人工分析、做候选和填写 NOTES.md。若工具不足，先运行独立命令。最少先完成 ref 和离线两项。若中断，把已跑结果先 pack 备份，排查后用 run 加具体名称续跑。
- 本地试装曾遇到 Vivado 单独 synth_design -rtl 无法读取内置 retarget_vhdl.tcl。已取消这个额外步骤。首次正式实现看 out/ref/console.log 和 job.tcl。若正式综合也失败，保留报错、版本和器件信息，切换至本机可用的完整安装。不要修改安装目录。继续做 offline。若遇到工具参数不支持，不得以默认策略的结果冒充目标策略。
- 对每个成功运行的任务将数值录入 NOTES.md，注明 ref 到新配置的绝对变化、相对变化、证据文件名及不确定性。百分比以同机 ref 为分母，论文偏差以论文值为分母。时序裕量直接报差多少 ns。候选有新增测试时把相关说明放入 out/extra/。若候选未完成，写明具体原因并先回传当前版本。
- 最后一定再次执行 python team.py pack。只传最后生成的 RETURN_ 开头的压缩包，保留失败的首轮包备查。请勿回传整个工作盘或软件安装目录。
