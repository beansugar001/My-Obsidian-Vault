# Notes: CY63300 OLED 点亮路线

## 2026-11-10 V114 调试器执行门禁结果
- V114 DMI PROGBUF0 写 `addi x7,x7,1` 后读回仍为0，postexec计数0；脚本在执行前停止。x7/DPC读回恢复均成功，Program Buffer请求写入NOP；目标内存/MMIO写0。
- V114 DPC abstract write 后 DMSTATUS=`0x00430C82`（running）；V114B一次halt后读回DMSTATUS=`0x00430382`；新的V114C会话再次看到running，并因CPU未halted停止，I²C MMIO读0。
- 参考快照 `CY63300_AUTO_TEST_V60/snapshots/reference_rtl/debug/jtag_dm.v` 对PROGBUF DMI read返回0，COMMAND无postexec执行分支，DPC写会清halt并报告running。与实测模式一致，但该文件不是流片RTL。
- 当前I²C现场最新状态未知；V113A5仍是最后完整I²C寄存器快照。下一步必须由用户重新断电/上电再开始基线。
- 详细报告：`reports_current/V114_PROGBUF_AND_DPC_RESULT_20261110.md`。

## 已读资料
- `00_INDEX.md`：项目当前证据层级、历史结果和阶段纪律。
- `21_V90_OLED_LIGHTUP_TEST_PLAN_20261107.md`：GPIO模拟I²C、自检/ACK/命令/显示/硬件I²C差分阶段。
- `20_V88G_I_ARM_INIT_AND_OLED_FRAME_RESULT.md`：硬件I²C曾配置成功，但首个TX FIFO字节未被消费；没有START/ACK波形证据。
- `14_V86G_K_POST_REPLUG_OLED_RETRY.md`：更早一帧停在FIFO/WORK状态，停止规则和未确认项。
- `09_OLED_SLAVE_PROFILE.md`：SSD1306模块地址、接线、STM32示例协议及初始化。
- STM32 `D:\project\stm32\4-1oled\Hardware\OLED.c`：OLED_Init采用 `AE D5 80 A8 3F D3 00 40 A1 C8 DA 12 81 CF D9 F1 DB 30 A4 A6 8D 14 AF`；命令帧前缀为地址字节0x78、命令控制字0x00；显示数据控制字0x40。示例发送函数不处理ACK，故仅借其帧/初始化顺序，不把它当成ACK证据。

## V90 实测摘要（来自阶段原始日志与会话记录）
- 基础JTAG与时钟阶段通过；I²C外设保持禁用/空闲，期间没有启用硬件I2C_EN。
- GPIO Pad8/PB2=SCL、Pad9/PB3=SDA 的输入读回验证通过：两线均能分别拉低、释放并回到高电平。
- `GPIOB_ODR` 有效输出位为mask `0xC`。写入含bit8的 `0x104` 后读回`0x4`，实际PB2/PB3状态符合预期；bit8不应参与全字相等比较。
- 地址尝试01/02未能通过START阶段读回门槛，未发送地址字节。尝试03也因比较保留/未实现bit8而提前失败，不能据此认定OLED NACK。
- 失败快照显示过ODR=`0x4`、IDR有效位=`0x4`（SCL高、SDA低）；之后独立会话写ODR=`0xC`可恢复两线高。最新ACK03阶段可能再次留下SDA低状态，需新的只读快照确认，不能假设已恢复。
- 目前无GPIO地址ACK证据，无OLED命令字节发送，无屏幕点亮证据。

## 核心判断
- 当前最有信息量的路线是软件GPIO I²C：它绕过卡住的硬件控制器FIFO，且可通过GPIO输入读ACK；但它只验证GPIO引脚/连线/OLED从机，不代表硬件I²C控制器修复。
- 首要脚本修正：每次写ODR后只比较 `(readback & 0xC) == (expected & 0xC)`；PB8(bit8)属于无效/保留位，不做全字比较。
- START/STOP的每个SDA边沿应在SCL低时形成，唯有START/STOP约定边沿在SCL高时发生；所有等待必须有硬超时。
- 不需要为了软件ACK测试把示波器探头靠近电脑主板。屏幕可见结果由用户观察确认；日志中的ACK采样不能替代视觉验收。

## 2026-11-07 实测更新：GPIO地址探测（覆盖本文件上方旧结论）

- `BBX_V90_GPIO_DIR_SCL_RECOVERY_01` 通过。SCL 使用 GPIOB_DIR 切换输入/输出释放与拉低，完成 STOP，SCL/SDA输入有效位均回到高；综合日志 SHA256：`FF1CFF06B94EAF478FE8D9A36189D2C975E796CC3BEE8DAB3EF8C62998F849CA`。
- `BBX_V90_GPIO_ADDRESS_ACK_06` 发送了`0x78`。ACK槽采样`IDR=0x2C`、有效位`0xC`，该样本本身是NACK。阶段脚本随后因ACK时钟下降时错误期待SDA低而报`FAIL_OR_UNKNOWN`；安全STOP成功，最终两线回高。原始日志和marker保留。
- 修正判定后，独立`BBX_V90_GPIO_ADDRESS_ACK_07`发送`0x7A`，同样读到`IDR=0x2C`、有效位`0xC`，最终`PASS_ADDRESS_NACK_STOP_IDLE`，37次GPIO写入，SBCS=`0x20040404`。日志SHA256：`7DCF5E02A1A8F7B48C58FF9F4F04C0D2CE5891C33DD3F2C899B508F748FA6249`。
- 两个常见地址均无应答；未发送OLED命令或显示数据，因此不能进入初始化/Hello。该结果不等于OLED损坏，也不能区分OLED接口供电/连接与目标Pad到模块端波形。
- 下一项需在OLED接口处独立确认VCC并捕获地址帧，观察ACK第9拍SDA；详见[`23_V90_GPIO_I2C_ADDRESS_PROBE_RESULT_20261107.md`](23_V90_GPIO_I2C_ADDRESS_PROBE_RESULT_20261107.md)。

## 2026-11-07 软件侧无仪器配置检查

- `BBX_V90_GPIO_EXTERNAL_PULL_SIGNATURE_01` 遇到 Tcl 十六进制值与十进制 allowlist 字符串比较错误，实际只写了一次 GPIOB_DIR=`0`；阶段已消费且原始证据保留。
- `BBX_V90_GPIO_EXTERNAL_PULL_RESTORE_01` 使用独立 marker 将 GPIOB_DIR 恢复为 `0xC`，独立读回 DIR=`0xC`、IDR mask=`0xC`，SBCS=`0x20040404`。
- 修正为显式数值比较的 `BBX_V90_GPIO_EXTERNAL_PULL_SIGNATURE_02` 离线回归 31/31 通过。阶段中弱下拉时 `IDR=0x20`、Pad8/9 mask=`0`；恢复 PUPD=`0x300`、DIR=`0xC` 后 IDR=`0x2C`、mask=`0xC`。详见[`25_V90_GPIO_PULL_SIGNATURE_RESULT_20261107.md`](25_V90_GPIO_PULL_SIGNATURE_RESULT_20261107.md)。
- 当前证据更偏向外部上拉/模块供电/Pad 路由连通配置不足；GPIO 自身的拉低、释放与输入采样有响应。它不能区分模块端缺少上拉、弱上拉、模块未上电、连线/连接器路径问题，也不能用来判定 OLED 损坏。0x3C/0x3D 地址探测仍均 NACK。

## 2026-11-07 STM32 OLED 配置对照及执行结果

- 逐项源码审查见[`26_STM32_OLED_CONFIG_COMPARISON_AND_EXECUTION_20261107.md`](26_STM32_OLED_CONFIG_COMPARISON_AND_EXECUTION_20261107.md)。STM32 示例用 PB8/PB9 GPIO 开漏位模拟，地址字节 `0x78`、命令控制 `0x00`、数据控制 `0x40`，初始化后清屏并在 `main.c` 显示 HelloWorld；它不使用硬件 I²C，且不采样 ACK。
- CY GPIO 侧 Pad8/PB2、Pad9/PB3、AF0、OSOD=`0xC`、PUPD=`0x300`、ODR/DIR=`0xC` 与 GPIO 位模拟的开漏/释放思路一致。I²C 控制器保持禁用符合软件位模拟路径。
- SCL 单独弱下拉时采样 mask=`0x8`，SDA 单独弱下拉时采样 mask=`0x4`，证明两个 IDR 输入位分别跟随各自偏置；恢复后 mask=`0xC`。这不是接头电压/外部电阻测量，不能推导“外部上拉不存在”。
- 主要差异是 STM32 完整发送初始化/数据并做视觉显示，而 CY 目前在两候选地址 ACK阶段停止；其次，CY 是 hart halted 时用 SBA 逐笔驱动 GPIO，不是活跃 CPU 的自然位模拟时序。下一步应先准备新的 STM32-compatible GPIO 初始化/显示阶段脚本，再离线审计后执行，不碰硬件 I²C FIFO/EN。

## 2026-11-07 V91 STM32兼容 OLED 流程实测

- 根据 `OLED.c` 的序列，V91 在 GPIO 位模拟下发地址 `0x78`、命令控制字 `0x00`、STM32初始化命令及 `0xA5`，共26字节；ACK 输入采样 26 次全部为高/NACK，故第一地址阶段未建立从机通信，不能将后续字节算作OLED已收取的初始化命令，也未证明屏幕点亮。
- 该实现仍是 halted hart + SBA 每个GPIO边沿，不等同于 STM32 活跃CPU连续位模拟。没有逻辑分析仪时，软件读回可定位ACK采样状态，但不能独自证明Pad/模块焊盘处的实际波形。
- V91 清理阶段结束时SCL采样低；新的 `BBX_V91_GPIO_IDLE_RESTORE_01` 经独立条件检查，只写一次 GPIOB_ODR=`0xC`，等待20ms后读回 ODR=`0xC`、DIR=`0xC`、IDR=`0x2C`，两线恢复高，SBCS=`0x20040404`。综合日志 SHA256=`EEDAA2F65204ECCEE2E1528436EBD66391CC7ACE234BE9592FE94F08C3AD3224`。
- 详细源码对照、失败证据和下一阶段判据见[`26_STM32_OLED_CONFIG_COMPARISON_AND_EXECUTION_20261107.md`](26_STM32_OLED_CONFIG_COMPARISON_AND_EXECUTION_20261107.md)。下一步先查地址ACK差异或评估目标CPU在SRAM执行的可行性，不重发初始化流。

## 2026-11-09 ARM CY63300 FIFO 卡顿对照

- ARM 资料中 `IIC_Master.c` 的 Master 测试由活动 CPU 发送一个字节后连续轮询 SR/RISR/FIFO_SR；见过 DATA 且 TX_NUM=0 后立即发 STOP，再等 WORK=0。报告记录在 STOP_MODE=SCL_L 下等 DATA 清零会卡于 SR=0x03。
- CY V8.8I-02 的实测状态是 FIFO=`0x104`（TX_NUM=1）、STA=`0x1`（WORK=1/DATA=0）、RAW=0；与 ARM 报告的 TX_NUM=0/SR=0x03 卡点不同。ARM STOP 修正不能直接推导出解决本状态。
- 初始化数值和顺序大体吻合：CLK_DIV0/1=`0x3E7`、HOLD=5、7-bit地址、FIFO先使能、ADDR后置、I2C_EN最后置位；GPIO Pad8/9 AF3开漏上拉也匹配。主要差异是 CY 用 halted hart + OpenOCD/SBA 写寄存器和离散读状态，没在目标 CPU 上执行同一轮询状态机，也没有在发送前显式清 STOP/中断、超时后执行状态收尾。
- 随附 ARM 工程当前 `Chip.uvprojx` 选择 Slave 构建、排除 `IIC_Master.c`；测试文档虽声称 Master/Slave 连续通信成功，但应向测试人员取实际 Master AXF/map与失败时逐轮 FIFO/SR/RISR，确认会议中的卡点是 TX_NUM=1 还是 TX_NUM=0/SR=0x03。
- 详细对照及下一步状态分支见[`27_ARM_CY63300_FIFO_STALL_COMPARISON_20261109.md`](27_ARM_CY63300_FIFO_STALL_COMPARISON_20261109.md)。本轮只做文件审查，无实物操作。

## 2026-11-09 后续：ARM 风格 FIFO 卡点判别计划
按用户要求，先把 ARM 与 RISC-V 现象归为同一类发送卡点工作假设。计划先在重插后做独立只读快照；空闲基线通过后，审计 RAM 执行安全性，准备目标 CPU 连续轮询 FIFO/SR/RAW、DATA_seen 后 FIFO 空立即 STOP 的单次最小事务，并把状态记入 RAM 邮箱。仍区分 TX_NUM 始终为 1 与 TX_NUM 清零后 DATA/WORK 卡住两种采样结果。计划见 [28_NEXT_STEP_ARM_STYLE_FIFO_STALL_PLAN_20261109.md](28_NEXT_STEP_ARM_STYLE_FIFO_STALL_PLAN_20261109.md)。本轮没有实物访问或目标写入。


## 2026-11-09：V92A 快照结果
重插后新只读快照通过 JTAG/DM/SBA 身份和状态检查，IDCODE=0x1E200A6F、misa=0x4C80680A、DMSTATUS=0x00430382、SBCS=0x20040404。CPU 初始 running，单次 halt 后 halted。PERI_CLKEN 连续3次为0，PERI_RST连续3次为0；时钟关闭故未读I²C内部寄存器，结果 BLOCKED_I2C_CLOCK_OFF。0次目标MMIO写入，没有reset/resume/Flash/NVR或重试。CPU目前保持halted。完整结果： [29_V92A_RESULT_AND_NEXT_GATE_20261109.md](29_V92A_RESULT_AND_NEXT_GATE_20261109.md)。


## 2026-11-09：V92B 时钟门控实物写结果
新阶段确认IDCODE 0x1E200A6F、DMSTATUS 0x00430382、SBCS 0x20040404，PERI_RST=0与PERI_CLKEN=0均三次一致。恰好一次写入  x4002180C<-0x20，写后SBCS无busy/error，但独立读回PERI_CLKEN仍为0，故FAIL_OR_UNKNOWN；没有重写或读取I²C内部寄存器。CPU目前halted。下一步停硬件操作，先离线审查V4.4与本轮SBA协议差异及既有SRAM/CPU-store结果。报告：[30_V92B_CLOCK_ENABLE_RESULT_20261109.md](30_V92B_CLOCK_ENABLE_RESULT_20261109.md)。

## 2026-11-09：V92C–V92F 根因判别

- V92C 检查到 CPU running，按门槛未写；V92D 写后等待100ms再断开，后续只读仍为0，但新会话发现 CPU running，因此跨会话读回有状态混杂。独立只读阶段 halt 后读回仍为0。
- V92E 在同一 OpenOCD 会话内、写 SBDATA0 后不做 DMI 读取并等待100ms，读回 PERI_CLKEN仍为0；因此“写后立即轮询SBCS”不是充分解释。
- V92F 完全复制 V4.4/V7.8 的 `SBADDRESS0→SBDATA0` 连续DMI顺序，同会话延时读回仍为0；地址与数据之间插入SBCS读取也不是充分解释。
- 当前根因仍未唯一定位，故障在SYSCTRL/AHB3时钟门控路径或样片/配置状态；还没有证据进入I²C/APB5配置。ARM源码的初始化顺序不能解释该层写失败。请求旗捷确认流片版SBA→AHB3写提交/错误反馈，并绑定V4.4/V7.8成功样片的芯片身份/NVR。
- 详见 [`31_V92_ROOT_CAUSE_ANALYSIS_20261109.md`](31_V92_ROOT_CAUSE_ANALYSIS_20261109.md)。原始运行日志与所有阶段marker均保留。V92E结果JSON已按不可变CRLF日志校正写请求计数，日志本体未变。

# 2026-11-10 V113 配置顺序复核

- ARM 轮询样例的语义是先 `I2C_SetAddr(target)`，再 `I2C_Cmd(ENABLE)`，随后 `I2C_WrByte(payload)`；它不把 0x78 作为普通 TX FIFO payload。
- V113A3 已测试地址预置后使能并单字节写入，仍是 TX_NUM=1 / WORK=1 / DATA=0 / RAW=0，因此地址设置时机本身不是已证实根因。
- V113A2 写 MODULE_CTRL=0x0D，读回0x0F符合bit1保留RO=1；不应误判失败。
- V113A3 超时后的 MCTR 写入读回为0，且状态仍卡住；result JSON 的 stop_write_count低估，原始日志显示实际目标写尝试为TX_FIFO和MCTR两次。
- V112 GPIO地址探测第九拍NACK，OLED ACK及连接器端真实波形仍未证实。
- CPU-store到SRAM历史测试为FAIL_OR_UNKNOWN_SRAM_RESTORED，progbuf执行未确认；不应直接用该路径做I2C MMIO对照。
- 详细报告：`reports_current/V113_CONFIG_ORDER_VS_FIFO_STALL_20261110.md`。下一步需先由用户重新上电清除当前WORK=1/TX_NUM=1现场，再评估可信RAM mailbox CPU执行路径。

## 2026-11-10：V121 STOP 门禁与仿真边界
- V121E 新阶段读到 PERI_CLKEN=0x21、PERI_RST=0x20、FIFO_STA=0、I2C_STA=0、MCTR=0；因复位仍断言，STOP 写入被跳过，目标写入0次。详见 58_V121_STOP_PROBE_AND_SIM_MODEL_EXPLANATION_20261110.md。
- 前一 OLED 命令探测确有一次 MCTR STOP 请求，但 FIFO TX_NUM=1/WORK=1 未清；手册 STOP 语义是 TX FIFO 空后停止，不能当 FIFO 清除命令。
- V33 I2C 是 testbench 行为 mock，不是流片 IP：模型约定两个 FIFO 字节触发传输，BFM 主动 ACK 0x78，且理想上拉；其 PASS 只证明 mock 与测试脚本一致。
- 下一步先由用户重新上电，再做新只读基线。
