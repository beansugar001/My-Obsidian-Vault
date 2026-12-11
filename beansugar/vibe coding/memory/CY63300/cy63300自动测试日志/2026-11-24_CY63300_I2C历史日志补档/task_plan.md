# Task Plan: OLED 点亮后续测试方案

## Goal
基于 CY63300 当前 V90 实测与 OLED/STM32资料，规划一条低风险、可判定、逐级推进到显示“Hello”的测试路线。

## Phases
- [x] Phase 1: 读取现有 V90/V88 OLED 证据与测试基线
- [x] Phase 2: 对照 STM32 OLED 示例，确认模块协议与初始化序列
- [x] Phase 3: 制定分阶段测试、成功判据、失败停止/恢复分支
- [x] Phase 4: 记录方案并更新项目索引
- [x] Phase 5: 进行 GPIO SCL/SDA 地址帧测试并保存结果
- [x] Phase 6: 根据 GPIO 电平行为修正 SCL 驱动方式并单测 0x3D

## Key Questions
1. GPIO bit-bang 的SCL/SDA已按IDR逐位完成拉低/释放读回；最终两线均空闲高。
2. GPIO 地址帧已完整发送；0x3C 与 0x3D ACK槽都读到 SDA高，现有实测为NACK。
3. OLED 为 SSD1306，默认地址0x3C；STM32例程不处理ACK，执行时需要自行验证ACK。

## Decisions Made
- 先单独确认并恢复空闲高线，再发START/地址；故障态不继续盲目协议操作。
- ODR只比较PB2/PB3有效位mask 0xC；无实现的bit8不参与等值判断。
- GPIO模拟I²C优先验证OLED物理/协议路径；成功不代表硬件I²C控制器修复。
- “Hello”最终以OLED可见画面验收，日志和寄存器状态不能代替视觉确认。

## Errors Encountered
- 早期GPIO self-test的掩码假设错误，后续stage03修正。
- 地址尝试中的完整ODR字比较把无效bit8误判为写失败；新阶段只比较有效位。
- 阶段06的ACK后下降沿期望值写错，导致状态误报；阶段07修正后独立确认0x3D NACK。0x3C与0x3D均未获ACK。

## Status
**Paused at external ACK evidence gate** - GPIO生成完整地址帧并恢复总线空闲，但OLED对0x3C/0x3D均NACK。初始化/显示数据被挡在ACK门槛之外。实测见`23_V90_GPIO_I2C_ADDRESS_PROBE_RESULT_20261107.md`；下一步需要OLED接口电压和外部波形，以区分物理链路与芯片输入采样问题。

### 2026-11-10 V112 GPIO ACK 复测

- 新上电基线通过；PERI_CLKEN/RST=`0/0`，GPIO 和 I2C 时钟最初均关闭。
- 开 GPIO 时钟后，未配置内部上拉时 IDR=`0x20`，Pad8/Pad9 两位均低；单独写 GPIOB PUPD=`0x300` 后 IDR=`0x2C`，两线转高。
- GPIO 软件产生一次 `0x3C` 写地址帧；第九拍 SDA 高，NACK。STOP 后两线恢复高。未启用硬件 I2C、FIFO、I2C_EN，也未发送 OLED 初始化/显示数据。
- 一次脚本白名单数值格式错误导致 START 后、首个地址位前停止；下一新阶段先发送 STOP 后重测，失败阶段和日志完整保留。
- 当前 GPIO 时钟保持开启，PUPD=`0x300`、OSOD=`0xC`；I2C 时钟 bit5 关闭，控制器未配置。
- 状态仍在外部 ACK 证据门槛：下一步需在 OLED 四针接口端独立观察地址帧/第九拍 ACK 电平，确认片上 GPIO 采样与模块端物理波形一致后再回到硬件控制器事务。
- 最新结果：`57_V112_GPIO_ACK_TEST_RESULT_20261110.md`。原始数据、脚本、marker 已归档到 Obsidian `reports_current/V112_GPIO_ACK_20261110_1038`。

## 2026-11-09 ARM 源码复核与下一轮流程

### Goal
核实 ARM 主机源码、Keil 实际构建和测试文档之间的版本关系，并制定从 V102 FIFO 卡住状态到 OLED “Hello”的安全测试路径。

### Phases
- [x] 指定资料目录与 V102 最新状态审阅
- [x] ARM Master/Slave 源码、RCC 定义、Keil 工程/产物对照
- [x] 标记 I2C_PCLK bit2/bit5 冲突与 ARM 轮询执行模型差异
- [x] 形成分阶段、带准入/失败分支的测试流程
- [x] 生成 ARM 复核笔记和测试计划，更新索引

### Decisions
- 采用数字设计说明中的 RISC-V `PERI_CLKEN[5]` 定义；ARM SDK 同版 bit2 宏与 bit5 枚举冲突，未解决前不凭宏改写目标值。
- 不能把默认 Slave target 的 AXF/map/build log 当作 Master 实测固件证据。
- V102 的 `TX_NUM=1/WORK=1/DATA_seen=0` 不是 ARM 文档描述的 `TX_NUM=0/DATA=1` 等 STOP 子状态；不在非空 FIFO 上继续写 STOP/FIFO。
- CPU 实际从 SRAM 执行尚未证实；先修复/验证 RAM 执行，再运行 ARM 风格轮询事务。

### Status
**完成静态审阅和计划；未执行硬件操作。**交付见 `39_ARM_CONFIG_AUDIT_AND_TEST_PLAN_20261109.md`，源码核对笔记见 `arm_audit_notes_20261109.md`。

## 2026-11-09 V103 示波器脉冲测试结果

- GPIO SCL 脉冲阶段在驱动 Pad8/9 前停止：GPIOB IDR=`0x20`，PB2/Pad8 与 PB3/Pad9 输入位均为低；本轮脉冲数为 0，没有 I²C 事务。
- 测试前 `PERI_CLKEN=0`，脚本只写一次 `0x4002180C <- 1` 打开 GPIO 时钟。独立收尾阶段只写一次恢复值 `0`，读回仍为 `1`；不重试。当前 GPIO 时钟位恢复未确认。
- 用户确认探头接线正确；示波器约 3.3 V 与 GPIO IDR 读低的矛盾转为芯片侧的 PADMUX/Pad 到 GPIO 位映射或输入采样路径问题。先离线核对数字设计说明，再决定只读诊断；暂不驱动 Pad8。
- 原始结果：`40_V103_PAD8_SCOPE_PULSE_RESULT_20261109.md`；原始日志及 marker 均保留。

## V104 GPIO 输入读数差异排查

- 离线证据：数字设计说明将 Pad8/9 映射为 GPIOB[2]/[3]，GPIOB 基址 `0x40000100`、IDR 偏移 `0x50`；ARM 驱动 `GPIO_ReadBit()` 直接读 `GPIOx->IDR & Pin`。
- V104 首次只读阶段因 CPU 为 running 而安全停止，目标 MMIO 写 0 次，未取得 GPIO 快照。
- 下一阶段 V104B 限制为一次 `halt 2000`，之后只读 CLKEN/RST 和 GPIOB 的 ODR/DIR/IDR/CS_TYPE/OSOD/PUPD/AFR1/AFR2，IDR 连读三次；不操作 I²C 控制器。
- 收尾写入未能恢复 GPIO 时钟位，当前观察到 `PERI_CLKEN=1`；V104B 将重新读取当前状态，不尝试恢复写入。
- 状态：准备执行 V104B 单次只读诊断；无需用户插拔。

### V104B/C 实测更新

- V104B halt 成功，但脚本误把 SBCS `sbreadonaddr` 控制位纳入错误掩码，读取 GPIO 前停止；无目标 MMIO 写。
- 新阶段 V104C 使用 `0x00607000` busy/error 掩码后完成：GPIOB ODR=0、DIR=0、CS_TYPE=0、OSOD/PUPD=0、AFR1/AFR2=0，IDR 连读三次均 `0x20`。
- 手册复用表确认 Pad8=GPIOB[2]、Pad9=GPIOB[3]；用户确认 Pad8 示波器电压约 3.3 V。GPIO IDR 与 Pad8 电压矛盾仍在。
- 结果见 `41_V104_GPIO_INPUT_PATH_RESULT_20261109.md`。下一项是一次安全开漏低脉冲/释放，示波器观察 Pad8；禁止驱高且不产生 I²C 事务。

### V105 实测：Pad8 开漏拉低后释放未确认

- 开漏位写 `0x04` 成功读回；DIR 从输入改为输出 `0x04` 成功读回，GPIOB[2] 拉低保持约 1 秒。
- DIR 恢复输入的原写与一次安全释放补写均读回 `0x04`，方向恢复失败；OSOD 恢复 `0` 成功。最后已知 ODR=`0`、DIR=`4`、OSOD=`0`，Pad8 可能推挽拉低。
- 目标写共 5 次；SBCS=`0x20040404`。不再重试。示波器无自动采集，用户观察结果待补。
- 已要求用户断开 Type-C 和 DAPLink 对目标板供电约 5 秒再接回。**在用户重上电前停止所有调试器连接和脚本执行。**重上电后先开新阶段做只读检查，不直接执行 GPIO/I²C 写。
- 详见 `42_V105_PAD8_OD_PULSE_RESULT_20261109.md` 及原始日志。

### V106/V107 用户重上电后的复核

- V106 只读确认 CLKEN/RST=`0/0`；GPIO/I²C 内部时钟均关闭时未读内部寄存器。
- V107 单次写 GPIO 时钟 bit0 后，GPIOB 的 DIR/ODR/OSOD/PUPD/AFR1/AFR2 全部为默认 0；IDR 三次均 `0x20`（PB2/PB3 低）。I²C 时钟 bit5 仍关闭。
- 用户报告 V105 低保持期间也没看到 Pad8 电压下降，重上电后示波器 Pad8 仍一直高；V105 的输出低状态已经被上电复位清除。
- GPIOB2 的输入采样与输出驱动两方向都未体现对 Pad8 的控制。强候选是实际流片 PADMUX/Pad 绑定与文档/ARM 参考定义有差异；真实流片 GPIO/Pad RTL 不可用，因此不能宣称 IP 损坏。
- 不重复 Pad8 写入，先核对实际 die/载板绑定与 GPIO mux 资料，再评估另一根 Pad 的对照测试；当前不需要再次插拔。

## V108 下一项测试计划

- 目标：用 Pad9/GPIOB3 比较同一 GPIOB 端口的 Pad 输入/输出路径，区分 Pad8 专有问题与 GPIOB/Pad mux 更广泛的问题。
- 测试：示波器 CH1 接 Pad9/SDA、GND 接目标板 GND；确认空闲高后，开漏低约 1 秒，再释放。最多 4 次目标 MMIO 写，只置/恢复 GPIOB3 的 OSOD、DIR 位；不主动驱高、不发送地址或数据。
- 停止条件：任意读回不符、SBA error、Pad9 非高或预检异常立即停止。DIR 恢复失败时保留开漏，不再改 OSOD，要求断电重上电并另开只读确认阶段。
- 该测试会在 SCL 高时让 SDA 形成一个 START 后 STOP（没有地址/数据）；若不接受该边沿，不做 Pad9 测试，转向向芯片方查询 Pad mux/封装绑定。
- 计划文档：`44_V108_PAD9_GPIOB3_COMPARISON_TEST_PLAN_20261109.md`。本轮没有执行 V108。
- 结果见 `43_V106_107_POST_REPLUG_GPIO_RESULT_20261109.md`。

### V108 实测：Pad9/GPIOB3 DIR 释放写失败

- 示波器连接：CH1=SCL，CH2=SDA；用户确认 SDA 空闲约 3.3 V。
- 单次阶段 `BBX_V108_PAD9_OD_LOW_RELEASE_01`：IDCODE/DMSTATUS/SBCS 正常，GPIO 时钟开、I²C 时钟关，复位释放；GPIOB 原始寄存器默认值，IDR=`0x20`（PB3 仍读低，与 SDA 示波器高电平矛盾）。
- 执行 GPIOB3 的 OSOD 置位、DIR 输出、DIR 恢复输入共 3 次目标写。前两次读回成功；DIR 清零写后独立读回仍为 `0x8`。为避免推挽输出，未清 OSOD；最后已知 ODR=0、DIR=8、OSOD=8，Pad9 可能仍被开漏拉低。
- Tcl 收尾 `elseif` 换行语法错误导致缺少完成标记；完整日志仍在，阶段 marker 保留，不得重跑。波形观察结果用户尚未反馈。
- **立即停止调试器访问，要求 Type-C 与 DAPLink 目标供电断开约 5 秒再上电。** 重上电后只读新阶段核对 GPIO 默认态；之后修复脚本，重新评估是否继续 Pad9 对照。
- 详见 `45_V108_PAD9_GPIOB3_COMPARISON_TEST_RESULT_20261109.md`，日志 SHA256 `F3E307E90F5C3334FEF105F51EB7CD150799F890FCF3938DFF42B4074E9D9781`。
