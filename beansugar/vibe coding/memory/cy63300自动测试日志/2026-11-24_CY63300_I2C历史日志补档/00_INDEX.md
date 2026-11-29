# CY63300 I²C 黑盒恢复项目

**最新实物诊断：用户已断电重上电。V106/V107 确认 GPIO 复位默认 DIR/ODR/OSOD/PUPD/AFR=0；GPIO 时钟开启后 IDR 三次仍读 PB2/Pad8=0、PB3/Pad9=0。用户确认 V105 期间 GPIOB2 配为开漏输出低时，示波器没有看到 Pad8 电压下降；重上电后 Pad8 一直高。GPIO 输入与输出两方向都未体现对 Pad8 的控制，优先核对流片 Pad mux/bonding 与手册映射差异；没有真实流片 GPIO/Pad RTL，不能判定 IP 损坏。当前 PERI_CLKEN=1（仅 GPIO 时钟），I²C 时钟关闭。见 [V105](42_V105_PAD8_OD_PULSE_RESULT_20261109.md) 与 [V106/V107](43_V106_107_POST_REPLUG_GPIO_RESULT_20261109.md)。**

**规划中的下一项：V108 用 Pad9/GPIOB3 作同端口对照，开漏拉低再释放，最多 4 次、仅改 OSOD/DIR bit3，不发 I²C 地址或数据；若 DIR 恢复失败，保持开漏并要求断电重上电。详见 [V108 测试计划](44_V108_PAD9_GPIOB3_COMPARISON_TEST_PLAN_20261109.md)。**

**最新阶段：V102 重插后重新配置并再次复现单字节 FIFO/WORK 卡死。** TX_NUM=1、STA=1、DATA_seen=0；一次 STOP 后仍未 idle。等待用户提供示波器捕获，软件日志无法判断 Single 是否冻结。见 [V102 单字节示波器探测结果](38_V102_SCOPE_ONE_BYTE_RESULT_20261109.md)。

## 目标

在 CY63300 实物上找到可重复的 I²C 主机初始化与读写流程。使用数字设计说明定义寄存器边界，使用 ARM 源码还原参考操作次序，使用参考 RTL 识别验证盲点，再用单变量实物实验确认。

## 目录

- `01_SOURCES.md`：资料位置、版本、哈希与证据等级。
- `02_REGISTER_FLOW.md`：手册、ARM 参考实现及 RISC-V 差异的逐步对照。
- `03_HYPOTHESES.md`：根因假设、支持与反证。
- `04_RISK_AND_EXPERIMENTS.md`：由低到高的分阶段测试、成功门槛、停止条件与回退方式。
- `05_BLACKBOX_RESULTS.md`：历史 V7.6/V7.7 写路径判别结果及 V7.8–V8.4C 后续实物进展。
- `06_PROGRESS_20261105.md`：V7.8–V8.4C 汇总、当前实物状态、ARM/手册约束和下一个事务的准入门槛。
- `07_SINGLE_READ_TEST_GATE.md`：单次只读身份寄存器事务的硬件前置条件、ARM FIFO 序列、失败停止与风险边界。
- `08_I2C_POWER_UP_SEQUENCE.md`：板级供电、外设时钟、Pad 配置、FIFO、地址设置和 I2C_EN 的分步上电说明，并区分手册/ARM/实物证据。
- `09_OLED_SLAVE_PROFILE.md`：当前接入的 4 针 SSD1306 OLED 资料、地址换算、STM32 示例代码审查及安全的首次 I²C 写事务建议。
- `10_V85_OLED_FIRST_FRAME_RESULT.md`：V8.5 OLED 首帧真实测试结果、未完成事务的芯片状态和停止点。
- `11_OLED_HELLO_DEMO_PLAN.md`：审查 STM32 OLED 驱动并规划恢复当前控制器后让 CY63300 显示 “Hello” 的阶段方案。
- `12_V86_I2C_RESET_RECOVERY_RESULT.md`：V8.6 卡住 FIFO 恢复结果；复位断言有效，但解除复位写未生效，当前 I²C 停在复位状态。
- `13_V86F_OLED_COMMAND_RESULT.md`：V8.6B–E 掉电后重建时钟、Pad 和控制器状态；V8.6F 因 JTAG 初始化 scan chain 全零而在任何目标 MMIO 写入前停止。
- `14_V86G_K_POST_REPLUG_OLED_RETRY.md`：V8.6G 只读确认 JTAG 恢复；V8.6H–J 重建时钟、Pad 与控制器；V8.6K 再试 OLED 帧，但 TX FIFO 停在 1 字节、WORK=1、未确认 ACK/STOP。
- `15_V86L_CONTROLLER_STALL_ANALYSIS.md`：根据 V8.6K 实物日志和 V8.6L STOP 后独立只读快照定位挂起状态，并评估安全恢复方式。
- V8.6M/N：用户重新插拔后的独立预检与时钟开启后只读状态快照；确认断电清除了上次 FIFO/WORK 挂起态，当前控制器回到上电默认空闲态。
- `16_V87_ONE_PIXEL_FAILFAST_RESULT.md`：按 STM32 OLED 初始化流程逐字节发送的单像素尝试；首个 `0x00` 控制字仍卡在 FIFO，未发送命令或像素数据。
- `17_V88_ARM_FLOW_RECOVERY_PLAN.md`：ARM 轮询样例、RISC-V 手册和行为 RTL 对照，提出先恢复/核验时钟门控，再芯片端轮询，最后按 SSD1306 帧格式验证。
- `18_V88A_C_POST_REPLUG_WRITE_RESULT.md`：重插后只读基线及 PERI_CLKEN=0x20/0x21 两个独立单写阶段；两值均未读回可见，I²C 内部寄存器因此未访问。
- `notes_20261105_arm_flow.md`：ARM 参考流程与 V8.7 差异证据笔记。
- `task_plan.md`：持续更新的项目计划。
- `runs/`：本项目新阶段的原始记录；每阶段使用唯一名称，不覆盖旧记录。
- `markers/`：本项目阶段尝试标记，只新增、不删除、不复用。

## 当前事实快照（2026-11-05 更新）

**最新进度覆盖此前“复位位仍为1”的历史状态：** 用户重新插拔后，V8.6B 只读确认 `PERI_CLKEN=0`、`PERI_RST=0`；V8.6C 开启 GPIO/I²C 时钟到 `0x21`；V8.6D 配置 Pad8/9 为 GPIOB AF3、开漏、上拉并读高；V8.6E 按 ARM 次序启用 FIFO、设置地址 `0x3C`、使能控制器，最终 `MODULE_CTRL=0x0F`、FIFO 空、STA/RAW 为0。随后 V8.6F 新会话 JTAG 扫描全零，故 0 次 OLED 数据写入，当前硬件寄存器状态未知。详情见 `13_V86F_OLED_COMMAND_RESULT.md`。

**最新进展见 `15_V86L_CONTROLLER_STALL_ANALYSIS.md`：** V8.6K 事务后 V8.6L 确认 FIFO=0x104、STA=1、MCTR=2、RAW=0。用户重新插拔后，V8.6M 只读确认 CLKEN/RST=0；V8.6N 只写一次 CLKEN=0x21 后读取到 MODULE=0x02、FIFO=0x05（空）、STA=0、RAW=0、MCTR=0。挂起状态已随断电清除；本次没有复现总线事务，所以原始卡点根因仍未知。GPIO Pad 配置亦已回到默认值。下一次若继续，应重新配置 Pad/控制器，再按 ARM 轮询样例对 OLED 做单字节有限事务；卡住立即停，不批量补 FIFO，也不重复 STOP。

**V8.7 新结果见 `16_V87_ONE_PIXEL_FAILFAST_RESULT.md`：** 重插后重新配置 Pad 与控制器，单独写首个 OLED 控制字 `0x00`，40 轮仍为 FIFO=`0x104`、STA=`1`、RAW=`0`；立即停止，没有发送 `0xAE` 或像素数据。V8.7D 只读确认挂起仍在。该结果排除了“必须是两字节批量入 FIFO才会卡住”作为充分解释。当前禁止补字节、写 STOP或软件复位；下一步需要确认流片版 START/ADDR/feedback 语义或采用安全隔离波形采集。

**V8.8A–C 新进展：** 用户再次插拔后，V8.8A 只读确认 IDCODE 正确、CPU halted、DMSTATUS/SBCS 正常，但 CLKEN=0、RST=0，因此未读 I²C 内部状态。V8.8B 对 `PERI_CLKEN=0x20` 只写一次，V8.8C 新阶段对 `PERI_CLKEN=0x21` 只写一次；两次写请求均返回、SBCS无错误，但独立读回仍为0。两阶段均未触及 I²C 寄存器。与当天早些时候 V7.8 同一探针/工具/连续 SBA 顺序写 `0x20` 成功的记录形成对照；当前写可见性存在阶段性差异，不能归因到 OLED/I²C 协议。详见 `18_V88A_C_POST_REPLUG_WRITE_RESULT.md`。**目前先停在 SYSCTRL 时钟门控；不要继续写 I²C 或重复同值时钟写。**

- V4.4 实物曾在一个 OpenOCD 会话中将 `PERI_CLKEN` 从 `0` 写为 `0x20`，延时后两次独立读取均为 `0x20`；IDCODE 为 `0x1E200A6F`，CPU 当时 halted。
- V4.4 同一历史阶段曾将 `CLK_DIV0` 从 `0x20` 改为 `0x21` 并独立恢复至 `0x20`（见历史报告与原日志；需要在正式引用时逐条按原始日志核验）。
- V5.7 对 `CLK_DIV0=0x21` 的独立写读回失败，结果与 V4.4 不一致；其脚本在写后立即做一次 SBCS 检查，再显式等待 100 ms 才读目标。
- V7.5 的两次写阶段都在 CPU 状态为 running 时停止，目标 MMIO 写次数均为 0。V7.5 只读 halt 阶段曾观察到 running→halted。
- V6.1 历史只读结果为 `PERI_CLKEN=0`、`PERI_RST=0`（各三次）；它不是当前实时状态。
- 当前 `jtagserver` 进程存在；进程快照没有发现 OpenOCD。Quartus JTAGServer 的存在本身不表示 CMSIS-DAP 被占用。实际 USB 接口冲突仍以序列号匹配和 OpenOCD 连接结果判定。
- 目录中没有找到真实流片 I²C IP RTL；能找到的是行为级 MMIO 模型和 JTAG/SBA 参考实现。RTL 仅作机制假设来源，不可冒充实物证据。
- 历史V7.6实测：同一探针/芯片会话下，SYSCTRL时钟门控写与RAM图样SBA写未对独立读回可见；V7.7 Program Buffer postexec返回无抽象错误，但既未改变x7也未让CPU `sw` 图样写入RAM。后续 V7.8 按 V4.4 SBA 顺序写外设成功；不要把这段历史结果当作当前所有 SBA 写入都失效。
- V7.8 已按 V4.4 连续 SBA 顺序成功写开 `PERI_CLKEN[5]`，V7.8B 成功将 `CLK_DIV0` 从 `0x20` 改为 `0x21`，V7.8C 恢复 `0x20`；这推翻“当前任何 SBA 目标写都不生效”的概括。
- V8.0B 发现真实 Pad8/PB2、Pad9/PB3 原先是 AF0、非开漏、无 pull-up；随后 V8.0C–V8.0G 逐步完成 ODR 释放、开漏、内部上拉、输出方向和 AF3，并读回两条线高。
- V8.3 已启用 TX/RX FIFO；V8.4B 曾单独启用 I2C_EN 并读回成功，随后 V8.4C 在空闲且 FIFO 空时将 I2C_EN 关闭，恢复为 `MODULE_CTRL=0x0E`，以遵循 ARM 样例“设地址后再使能”的顺序。
- V8.5 已尝试 SSD1306 命令帧，但 TX_FIFO 两字节未被消费，I2CM_WORK 保持 1；没有证明 OLED 收到 START/ACK。V8.6 断言 `PERI_RST[5]` 后读回 `0x20`；写 0 未清除此位，I²C 配置寄存器读成 0，表明模块仍在复位。V4.9 也记录过同样的释放失败。详见 `10_V85_OLED_FIRST_FRAME_RESULT.md` 与 `12_V86_I2C_RESET_RECOVERY_RESULT.md`。
- V8.4 因错误地把 `I2C_STA` 指向 `+0x2C` 而在写入前停止，目标写次数为0。正确地址是 `I2C_STA +0x3C`；原阶段 marker 和错误日志均保留，V8.4B 为新阶段。
- 写入路径现有成功证据不替代 CPU Program Buffer 问题结论：V7.7 的 `postexec`/CPU store 仍未验证。当前只通过 DMI/SBA 操作外设寄存器。

## 测试纪律

1. 不做随机/全值盲写。按文档语义定义有限候选，逐一单变量验证。
2. 每个目标阶段单独编号、记录写入预算；失败立即停，不自动重试。
3. 任何寄存器写入都保存原值、唯一目标值、回读证据与恢复计划。配置更改优先采用单一值的可逆试验。
4. 外部总线事务前必须确认 SCL/SDA 空闲高、合适上拉、SCL 为 Pad8、SDA 为 Pad9、外部从机身份及地址已知。
5. 不执行 Flash/NVR 擦写、整片擦除或固件烧录。本项目根目录 `AGENTS.md` 明确禁止把 Flash 擦除当普通调试步骤；任何复位或掉电操作都要有独立风险评估和阶段记录。
6. 串口不是结果通道的先决条件。先使用安全的寄存器只读快照和示波器确认波形；需要程序运行时再选 SRAM 邮箱方案并另做地址安全审计。

## 当前执行阻断

当前 I²C 时钟、Pad8/9 和 ARM 顺序的控制器初始化均已在真实芯片读回通过；最新阻断是 **CPU 从 SRAM 执行尚未打通**。V93 发现 OpenOCD 设置 PC 时读回不匹配，RAM 邮箱未改变。不要将 V92K “controller ready”误报为 I²C 总线已通信或 OLED 已点亮。

## 2026-11-09：V99 重插后示波器单字节探测
- V99A/B 恢复 CLKEN=`0x21`；V99C Pad8/9 AF3、开漏、上拉和静态高电平通过；V99D ARM 顺序控制器配置完成。
- V99E 只入队一个 `0x00` 并发一次 STOP；TX_NUM=1、WORK=1、DATA_seen=0 持续不变。无寄存器错误，但没有从本机取得示波器画面。
- **当前挂起状态：不得再次写 FIFO/STOP。先保存示波器捕获，再断电重插并只读确认 FIFO/WORK 清空。** 详见 `35_V99_SCOPE_ONE_BYTE_RESULT_20261109.md`。

## 2026-11-09：SYSCTRL I²C 时钟门控根因更新

- 最新结论见 [`31_V92_ROOT_CAUSE_ANALYSIS_20261109.md`](31_V92_ROOT_CAUSE_ANALYSIS_20261109.md)。V92B/V92D/V92E/V92F 的 `PERI_CLKEN=0x20` 写均未读回生效；V92E/V92F 已在同一 halted OpenOCD 会话中等待后读回，仍为0。
- V92F 复制了 V4.4/V7.8 的关键 DMI 顺序：`SBADDRESS0` 后紧接 `SBDATA0`，没有中间 SBCS 访问；仍失败。因此“写后轮询过早”与“地址/数据之间插入状态轮询”都不足以解释当前问题。
- 失败位置是 SYSCTRL/AHB3，不是 I²C/APB5 初始化。历史样片身份/NVR状态尚未与当前 die 绑定；SBCS clean 不证明目标写提交。
- 原始日志、marker 和运行入口保存在 `runs/BBX_V92C...` 至 `runs/BBX_V92F...`、`markers/BBX_V92C...` 至 `markers/BBX_V92F...`。V92E 结果 JSON 已按 CRLF 原始日志修正写计数，未修改日志。
- 下一步优先向旗捷核对芯片版本/批次/NVR和流片版 SBA→AHB3 写接受/错误反馈；暂不再盲写 I²C 控制器寄存器。

## 结果解释

寄存器读回只能说明该值对当前读路径可见；SBCS 无错误只能说明 Debug/SBA 状态寄存器未报告错误；只有 SDA/SCL 上的 START、地址、ACK/NACK、数据和 STOP 波形才能证明真实 I²C 事务。行为 RTL 的 PASS 不能替代实物通过。

- 19_V88D_F_ARM_CLOCK_PAD_RECOVERY_RESULT.md：V8.8D 按 V7.8/V4.4 SBA 顺序成功打开 I²C 时钟，V8.8E 加开 GPIO 时钟，V8.8F 按 ARM 样例配置 Pad8/9；记录原始日志哈希和下一步。

**最新状态：V8.8D–F 已按 V4.4 SBA 顺序成功写入 CLKEN 0x20，再写为 0x21，并完成 Pad8/9 AF3 开漏上拉配置；当前还没配置分频/启用 I²C 控制器，也没发 OLED 字节。见 `19_V88D_F_ARM_CLOCK_PAD_RECOVERY_RESULT.md`。
- `20_V88G_I_ARM_INIT_AND_OLED_FRAME_RESULT.md`：V8.8G 快照、V8.8H 按 ARM 慢速参数完成控制器初始化；V8.8I 仅首个 OLED 控制字节入 FIFO，WORK=1、TX_NUM=1 持续不变，失败停止。

- 22_V90_NEXT_TEST_PLAN_20261107.md：结合V90 GPIO实测修正后的后续路线；先新会话只读确认/释放总线，再测0x3C ACK，之后最小命令、SSD1306初始化、全亮、单像素和Hello；最后才做硬件I²C差分。

**最新 OLED 对照状态（2026-11-07）：** STM32 源码已逐项比对，V91 已实际发送对应初始化序列，但 26 个 ACK 槽全部为 NACK（含地址 `0x78`），因此尚无 OLED 接收或点亮证据。清理后的独立 GPIO 恢复阶段已验证 Pad8/SCL 与 Pad9/SDA 输入均高。详见[`26_STM32_OLED_CONFIG_COMPARISON_AND_EXECUTION_20261107.md`](26_STM32_OLED_CONFIG_COMPARISON_AND_EXECUTION_20261107.md)及`runs/BBX_V91_*`原始日志。

**ARM FIFO 卡顿对照（2026-11-09）：** ARM 资料记录的 `STOP_MODE=SCL_L` 卡点是 `TX_NUM=0/SR=0x03` 时未及时 STOP；CY V8.8I 实测为 `TX_NUM=1/STA=0x01`，并非同一状态。ARM 初始化值大体与 CY V8.8H 一致，最大差异在运行态轮询/STOP处理方式；见[`27_ARM_CY63300_FIFO_STALL_COMPARISON_20261109.md`](27_ARM_CY63300_FIFO_STALL_COMPARISON_20261109.md)。

## 2026-11-09：ARM 同类 FIFO 发送卡点下一步计划
- 计划：[[28_NEXT_STEP_ARM_STYLE_FIFO_STALL_PLAN_20261109]]
- 工作假设：先按同类发送卡点调查，但保留 TX_NUM=1 与 TX_NUM=0/DATA=1 两个可观测子状态；重插后必须新做只读快照。
- 下一步：空闲基线通过后，审计安全 RAM 执行路径，准备目标 CPU 连续采样、单次最小事务和 RAM 邮箱；不写 Flash/NVR，不自动重试/复位。
- 本轮未连接硬件、未写寄存器、未 resume CPU。

## 2026-11-09：V92G/H 打开 I²C 时钟并确认基线
- 结果：[[32_V92G_H_CLOCK_AND_BASELINE_RESULT_20261109]]
- V92G 对照旧成功流程，clock-off 时读取 `MODULE_CTRL` 一次后，单次写 `PERI_CLKEN=0x20`，同会话读回成功；日志 SHA256 `2FAB5BAEA5833181CB90002D91D04D49EA78EC86B19E78E151AFFF77F01B473A`。
- V92H 独立只读快照确认 CLKEN=`0x20`、RST=0、MODULE=`0x02`（I2C_EN=0）、FIFO=`0x05`（空）、DIV0/1=`0x20/0x30`、STA/RAW=0；无目标写入。
- V92G 的额外 clock-off 模块读是强流程线索，但因果未证实。后续 V92I/J/K 已完成 GPIO、Pad8/9 和 ARM 顺序控制器初始化。

## 2026-11-09：V92I/J/K 配置总线与 V93 CPU 执行验证
- 结果：[[32_V93_RAM_EXEC_CANARY_RESULT_20261109]]
- V92I：GPIO 时钟开启，PERI_CLKEN=`0x21`。
- V92J：Pad8/PB2 与 Pad9/PB3 配成 AF3 开漏并释放，IDR=`0x2C`，两线空闲读高。
- V92K：DIV0/1=`0x3E7`、MODULE_CTRL=`0x0F`、ADDR=`0x3C`，FIFO 空、STA/RAW=0；尚无 FIFO 发送/START/ACK 证据。
- V93：RAM 镜像装载/verify 通过；`resume 0x20008000` 的 PC 写回读不一致，邮箱未变；11 个 SRAM word 已恢复。MMIO 写0、Flash/NVR写0。
- 当前下一步：只读确认 PC/DPC/DMSTATUS/I²C 状态，再独立验证 DPC 写读与恢复；不重复直接 resume address。

## 2026-11-09：V94 只读核实 V93 的 PC/DPC 不匹配
- 结果：[[33_V94_POST_RESUME_READONLY_RESULT_20261109]]
- DPC=`0x2C006DD2`、DCSR=`0xC0` 两次稳定；该 DPC 与 V93 resume 错误中的 PC readback 一致。
- I²C 状态保持 CLKEN=`0x21`、MODULE=`0x0F`、FIFO empty、STA/RAW=0，Pad8/9 高。
- 下一步是单独可逆 DPC 写读及恢复验证；在此之前不再从 SRAM resume。


## 2026-11-09：V92A 重插后只读快照
- 结果：[[29_V92A_RESULT_AND_NEXT_GATE_20261109]]
- DAPLink/JTAG 通过，CPU 初始 running 后一次 halt 成功；DMSTATUS=0x00430382、SBCS=0x20040404。
- PERI_CLKEN=0 三次一致、PERI_RST=0 三次一致；状态 BLOCKED_I2C_CLOCK_OFF，依计划未读 I²C 内部寄存器，目标 MMIO 写入 0。
- CPU 当前 halted；下一阶段需另行评估受控开启 PERI_CLKEN[5]，V92A 不授权该写入。


## 2026-11-09：V92B 单次 I²C 时钟门控写入
- 结果：[[30_V92B_CLOCK_ENABLE_RESULT_20261109]]
- 唯一一次 0x4002180C <- 0x20；SBCS无busy/error，但独立读回PERI_CLKEN仍为0，判定FAIL_OR_UNKNOWN。
- 立即停止；未继续读取I²C内部寄存器，没有恢复/重试/reset/resume/断电；CPU当前halted。
- 下一步先离线对比V4.4/V92B SBA顺序和既有SRAM/CPU-store证据，不重复本次写入。


## 最新阶段记录（2026-11-09）
- 34_V95_V97B_DPC_AND_FIFO_STOP_RESULT_20261109.md：DPC 写不可见；ARM 超时 STOP 对 TX_NUM=1/WORK=1 的挂起无效。当前 FIFO 非空，必须先掉电重插并只读确认空闲，再做安全的 SCL/SDA 示波器观测。



## 2026-11-09 ARM 源码对照补充

ARM 源码复核和新一轮测试顺序见 [39_ARM_CONFIG_AUDIT_AND_TEST_PLAN_20261109.md](39_ARM_CONFIG_AUDIT_AND_TEST_PLAN_20261109.md)，详细源码核对见 [arm_audit_notes_20261109.md](arm_audit_notes_20261109.md)。重点发现：ARM RCC 同版头文件有 I²C 时钟 bit2/bit5 冲突；随附 Keil 构建默认产物是 Slave 而非 Master；V102 与 ARM 最大流程差别是目标 CPU 实时轮询尚未复现。本轮未进行硬件操作。

## 2026-11-09：V108 Pad9/GPIOB3 实测停止

- CH1=SCL、CH2=SDA；用户确认 SDA 空闲约 3.3 V。
- V108 通过 JTAG/DM/SBA 前置条件，但 Pad9 GPIOB3 的 DIR 恢复输入写入未生效：DIR 读回仍为 `0x8`。本轮目标写入共 3 次（OSOD bit3置位、DIR bit3置位、DIR清零尝试），无第4次 OSOD 恢复。
- 当前目标最后已知 ODR=0、DIR=8、OSOD=8，Pad9 可能仍被开漏拉低。Tcl 收尾 `elseif` 语法错误导致结果标记缺失；原始日志和 marker 保留，不能重跑 V108。
- **立即断开目标板 Type-C 与 DAPLink 对目标板的供电约5秒后重新上电；在此之前不执行任何调试器访问。** 后续先开新阶段只读检查 GPIO 默认态。详见 `45_V108_PAD9_GPIOB3_COMPARISON_TEST_RESULT_20261109.md`。

## 测试归档位置（2026-11-09）

历史运行输出、日志和结果报告已迁移至：`D:\Obsidian\notes\笔记\beansugar\vibe coding\memory\cy63300自动测试日志`。迁移清单 `migration_manifest_20261109_193021.json` 记录每个源文件、归档路径、大小和 SHA256；共 929 个文件，10,499,278 字节，复制后逐个校验哈希。C 盘原报告路径保留了轻量归档指针，完整内容在 D 盘。

既有 `runs`/`logs` 路径已建立目录联接，未来这些测试入口写入的日志会落到 D 盘 `live` 子目录。之后新建的 Markdown 测试报告统一写入 D 盘 `reports_current` 子目录。阶段 marker 与脚本仍留在 C 盘项目目录。

## 2026-11-10：V119B SRAM 执行路径

- 实测报告：`reports_current/V119B_SRAM_DPC_GATED_START_RESULT_20261110.md`。
- SRAM canary 写入并校验通过；一次 DPC 写后读数为 `0x64`、hart 进入 running，邮箱未变化；代码区与邮箱原值均已恢复并校验。
- 参考 `jtag_dm.v` 的 DPC 写分支会触发 `dm_reset_req` 并解除 halt，与实测现象相符；流片 RTL 是否相同、`0x64` 是否复位入口仍待确认。
- 不再用 DPC 写或 `resume <address>` 启动 SRAM；先核对真实 boot/reset 路径。

## 2026-11-10：V119C/D DPC 后现场与 I²C 只读状态
- 结果：[V119C_D_POST_DPC_I2C_SNAPSHOT_20261110.md](reports_current/V119C_D_POST_DPC_I2C_SNAPSHOT_20261110.md)。
- V119C 新会话发现 hart running，按门控停止；V119D 一次 halt 后只读快照：CLKEN=0x21、RST=0、MODULE_CTRL=0x0F、STA=WORK、FIFO_STA=0xA04（TX_NUM=10、TX_EMPTY=0、RX_EMPTY=1）。
- 这表明控制器仍忙且 TX FIFO 非空，但不能证明 CPU 执行过 SRAM 或从机收到了数据。V119B 的 DPC 写顺序已是 DATA0→COMMAND；DPC 读回0x64、hart running，不支持简单归咎于请求顺序。
- 暂停 DPC/地址 resume 和 FIFO 操作；先离线核对 reset vector、V118 入口及参考/流片 DPC 语义。


## 2026-11-10：V119E 离线启动路径核查
- 结果：[V119E_OFFLINE_BOOT_PATH_AUDIT_20261110.md](reports_current/V119E_OFFLINE_BOOT_PATH_AUDIT_20261110.md)。
- 实际 ELF entry= x0；V118 反汇编中指令从0x62跨到0x66，0x64在32-bit指令内部，不能作为启动入口。参考 RTL reset address=0，DPC写触发 dm_reset_req 的分支可解释 CPU running，但非流片证明。
- V119D FIFO_STA=0xA04报告TX_NUM=10，不符合V118正常两次写TXFIFO的路径；来源未知。
- 停止新的DPC/resume/reset/Flash/FIFO实物操作，先向供应方确认流片版DPC、PC设置及复位入口规范。

