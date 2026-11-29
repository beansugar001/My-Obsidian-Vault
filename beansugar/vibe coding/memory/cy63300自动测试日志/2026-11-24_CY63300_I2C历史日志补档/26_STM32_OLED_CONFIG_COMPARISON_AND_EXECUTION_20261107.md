# STM32 OLED 配置对照与 CY63300 执行结果

日期：2026-11-07  
审查对象：`D:\project\stm32\4-1oled` 与 CY63300 V90 GPIO/I²C 阶段  
目标：找出 STM32 示例和 CY 当前配置的差异，执行无需手持探头的低风险判别步骤，继续推进 OLED `Hello`。

## 结论摘要

STM32 工程用的是**GPIO 开漏模拟 I²C**，不是 STM32 的硬件 I²C 外设。CY 当前做的 GPIO 路线在信号模式、Pad 对应和内部上拉上，与 ARM/CY 参考 GPIO 初始化基本一致。CY 已按源码发送 STM32 初始化帧，但地址字节 `0x78` 的 ACK 采样为高/NACK；测试脚本继续发送了剩余字节，因此“完整字节流已由主机尝试发送”，不等于 OLED 收到。STM32 示例**完全不读取 ACK**，不能提供 ACK 对照证据。

本轮已执行两项无仪器 GPIO 偏置检查。逐根施加内部弱下拉时，SCL、SDA 都分别跟随自身的内部偏置；恢复后 GPIOB_DIR=`0xC`、PUPD=`0x300`、Pad8/9 输入位均为高。它证明芯片侧 GPIO 方向、偏置和输入采样能响应，不证明 OLED 接头处的模拟电压或设备收到了地址。

## 1. STM32 工程实际做法

| 项目 | STM32 工程证据 | 说明 |
|---|---|---|
| MCU/工程 | `Project.uvprojx:17` 为 STM32F103C8；工具链为 ARMCC 5.06 update 5 | 这是 Cortex-M3 软件工程，不是 CY63300 可直接运行的固件。 |
| GPIO 时钟与引脚 | `Hardware/OLED.c:9–23` 开 GPIOB APB2 时钟；PB8/PB9 配 `GPIO_Mode_Out_OD`，GPIO speed 50 MHz，初始化写高释放 | `50 MHz` 是 GPIO 输出速度档，不是 I²C SCL 频率。 |
| 总线实现 | `OLED.c:30–48,55–66` 直接改 GPIO 产生 START、STOP、8 位 MSB-first 和第 9 个时钟 | 工程没有调用 STM32 I²C 外设 API；`Library/stm32f10x_i2c.*` 虽在工程目录，不等于 OLED 驱动使用它。 |
| 地址与控制字 | `OLED.c:73–94` 命令发送 `0x78, 0x00, command`；显示数据发送 `0x78, 0x40, data` | `0x78` 是 8 位总线地址字节，对应 7 位地址 `0x3C`；不同绑带时 `0x7A` 对应 `0x3D`。 |
| ACK 处理 | `OLED.c:55–66` 明确不处理 ACK；发完 8 位后只多打一拍，且没有先释放 SDA 再读取 ACK | 示例能运行/显示不构成 ACK 被正确检测的证据。与 CY 的“读 ACK，高即 NACK 并停止”策略不同。 |
| 初始化 | `OLED.c:271–320` 先延时、端口初始化，再发 `AE; D5 80; A8 3F; D3 00; 40; A1; C8; DA 12; 81 CF; D9 F1; DB 30; A4; A6; 8D 14; AF`，最后清屏 | 其中 `8D 14` 开电荷泵、`AF` 开显示。STM32 示例每条命令/数据都单独 START/STOP。 |
| 显示 Hello | `main.c:7–13` 调 `OLED_Init()`，随后显示 `A`、`HelloWorld!`、数字等 | `OLED_ShowString` 的字模来自 `OLED_Font.h`，每字符按 8×16 点阵写两页。 |
| 系统时钟 | `system_stm32f10x.c:83–100` 为非 Value Line 构建定义 72 MHz；`SystemInit()` 调 `SetSysClock()`；`Project.uvprojx:21` 的 `CLOCK(12000000)` 是 Keil target 元数据 | 这是工程字段与启动源代码不同的地方。OLED 总线是 GPIO 位模拟，没有硬件 I²C baud divider；它可能影响软件循环延时/边沿速度，不会把 7 位地址从 `0x3C` 变成别的值。实际运行频率仍取决于 STM32 板晶振和编译构建。 |

## 2. 与当前 CY63300 状态对照

| 配置/行为 | STM32 示例 | CY63300 已有证据 | 差异与判断 |
|---|---|---|---|
| GPIO 位模拟 | PB8/PB9，开漏输出，写 1 释放 | Pad8/PB2=SCL、Pad9/PB3=SDA；AFR0/1=`0`（GPIO 模式）、OSOD=`0xC`、ODR=`0xC`、DIR=`0xC` | 核心 GPIO 开漏模式一致。GPIO 位模拟时 AF0 正确；不要为了 GPIO 模拟误切到硬件 I²C AF3。 |
| 上拉 | STM32 源码不显式设置内部上拉；依赖总线上拉/板级电气实现 | ARM GPIO 驱动把 B2/B3 的 pull-down 清零、pull-up 字段置位；CY PUPD=`0x300` | CY 当前内部上拉配置与 CY ARM GPIO 示例吻合。模块原理图说明有 4.7 kΩ 电阻网络，但本轮无仪器结果不能判定它在实物中是否接通/供电。 |
| 时钟/复位 | 不用 I²C 外设时钟/复位 | 实测 CLKEN=`0x21`、RST=`0`，硬件 I²C 模块保持禁用 `MODULE=0x2`、FIFO=`0x5` | GPIO 模拟不依赖 I²C 控制器使能；这一点与 STM32的软件位模拟一致。 |
| 地址 | 代码固定发 `0x78` | V90 独立地址探测中 `0x78` 与 `0x7A` 均 NACK；V91 初始化帧首字节 `0x78` 也 NACK | 两种常用 7 位地址对应形式都未获 ACK；这仍不能判定 OLED 损坏。 |
| ACK | 不采样，继续发 | V90/V91 通过 IDR 采样；V91 的 26 个 ACK 槽全为高/NACK | 软件观测支持“芯片输入读到高”，但缺少 OLED 接口焊盘波形，无法区分无应答和波形/采样路径问题。 |
| 主机执行方式 | CPU 连续执行寄存器写 GPIO，边沿时序由 MCU 指令周期决定 | V90 经 OpenOCD/SBA 在 hart halted 状态下逐笔改 GPIO 寄存器、读 IDR | CY 测试是调试器主导的慢速/非连续时序，不等同于 STM32 活跃 CPU 的时序；每个边沿均有软件访问开销。 |
| 显示命令/数据 | 已完成全套初始化、清屏和文本输出 | V91 主机侧已发送初始化字节与 `0xA5`，但地址 NACK，未证明从机接收；未发送 Hello 字模 | 现在的首要缺口是地址阶段没有 ACK；在解决前继续发送更多 OLED 命令没有判别价值。 |

## 3. 本轮已执行的纯软件检查

### 恢复之前失败阶段造成的 DIR 改动

- 阶段：`BBX_V90_GPIO_EXTERNAL_PULL_RESTORE_01`
- 观测到写前 DIR=`0`、PUPD=`0x300`、IDR mask=`0xC`。
- 单次写 GPIOB_DIR `0x40000104 <- 0xC` 后独立读回 DIR=`0xC`、IDR=`0x2C`，SBCS=`0x20040404`。
- 阶段状态：`PASS_DIR_RESTORED_OPEN_DRAIN_RELEASED`；综合日志 SHA256：`BCB479D6EB03DCE086ED1E566D464B2F0A73D1144EA3C1D43F18C455BBAB6DF0`。

### 同时弱下拉签名

- 阶段：`BBX_V90_GPIO_EXTERNAL_PULL_SIGNATURE_02`。
- 弱下拉值 `PUPD=0x00C` 时 `IDR=0x20`，Pad8/9 mask=`0`；恢复 `PUPD=0x300`、`DIR=0xC` 后 `IDR=0x2C`。
- 结论只限芯片内部 GPIO 偏置和输入采样会改变；不把低电平结果解释成线路断开。
- 综合日志 SHA256：`A4A878D0412D422ED8B72B4677C7C92EF54198F45780C15205D3BF0AE34D1F93`。

### 逐根弱下拉签名

- 阶段：`BBX_V90_GPIO_EXTERNAL_PULL_SIGNATURE_03`。
- SCL 下拉、SDA 上拉：`IDR=0x28`，有效位 mask=`0x8`（SCL低、SDA高）。
- SCL 上拉、SDA 下拉：`IDR=0x24`，有效位 mask=`0x4`（SCL高、SDA低）。
- 恢复后 `PUPD=0x300`、`DIR=0xC`、最终 IDR mask=`0xC`；SBCS=`0x20040404`。
- 阶段状态：`BOTH_LINES_FOLLOW_WEAK_PULLDOWN`；目标 GPIO MMIO 写次数 5；综合日志 SHA256：`A3F3C7D5B52A4ADCB1AED56465A0B68A3EBE22B93BCCCFFF9ABB92A5B55263D9`。
- 解释：每个输入位都跟随自己的 pull-up/pull-down 设定，未见 SCL/SDA 互相短接造成输入同态。该数字结果**不能测出**连接器电压、外部电阻值，也不能证明模块端网络是否实际接到芯片 Pad。

## 4. 与“配置问题”相关的结论

1. **CY GPIO 配置核心项目前没有明显偏离 STM32/CY ARM GPIO 示例。** 开漏、释放高、GPIO 模式和内部上拉都已读回；CY ARM 驱动明确采用 PUPD 低位下拉、`+6` 位上拉编码，`0x300` 对应 GPIOB2/3 上拉。
2. **硬件 I²C 模块配置不是当前 GPIO 地址失败的直接解释。** GPIO 位模拟时 `I2C_EN` 保持关闭，`MODULE=0x2`；这是刻意绕开此前 FIFO 卡住的硬件控制器。
3. **STM32 初始化字节已由 CY 主机尝试发送，但未证明 OLED 接收。** V91 第一个地址字节就 NACK；因此控制字与初始化字节在未选中从机的情况下不能视为有效命令，Hello 字模也尚未发送。
4. **STM32 源码没有 ACK 检查。** 它不能为“地址 ACK 被采成 NACK”提供对照证据；但显示例程实际调用 `OLED_Init`、清屏和文本输出，若当前 OLED 仍可由 STM32 点亮，说明需要让 CY 端走完可见端到端流程，不能只停留在地址样本。
5. **内部弱下拉试验不是电压测量。** 结果可能受外部上拉强弱和芯片内部下拉强度共同影响；不能仅凭 `IDR=0` 断言无外部上拉或接线有错。

## 5. 分阶段计划与本轮执行

| 阶段 | 内容 | 成功判据 | 失败时 | 本轮状态 |
|---|---|---|---|---|
| P0 源码基线 | 审查 `OLED.c`、`OLED.h`、`main.c`、`system_stm32f10x.c`、工程器件配置 | 还原引脚、开漏、帧格式、ACK策略、初始化及 Hello 调用 | 不把工程时钟元数据当 I²C baud 配置 | 完成 |
| P1 GPIO 配置复核 | 读取 CLKEN/RST、AFR、OSOD、PUPD、ODR/DIR/IDR、模块/FIFO状态 | GPIO模式/偏置读回符合预期，SCL/SDA 空闲高 | 状态不符即停并保持硬件 I²C 禁用 | 完成；阶段 03 最终 mask=`0xC` |
| P2 无仪器线路特征 | 单独切换 SCL、SDA 内部 PU/PD 并读输入 | 每个输入能独立跟随偏置，最终恢复 | 若两线同态/不能恢复，停止后复核 pin map | 完成；两线输入可独立控制 |
| P3 STM32 兼容 I²C 端到端 | 新阶段以 GPIO 位模拟发送 STM32 初始化命令序列，再用 SSD1306 GDDRAM 写 `Hello` | OLED 视觉显示 `Hello`；帧日志完整、最终总线空闲 | 地址未 ACK 时不把后续字节认作有效；保留日志并恢复 GPIO 空闲 | 部分执行；26字节发送，但26/26 NACK，未进入 Hello；另阶段已恢复两线高 |
| P4 硬件 I²C 对照 | GPIO 显示通过后，才使用硬件控制器发送同一短帧 | 捕获 START/ACK/STOP，FIFO消费且回 idle | 回退到 GPIO 已知正常路径，定位控制器差异 | 未开始 |

### 下一项具体执行

不要重发完整初始化流。下一项应先判断为什么首地址 `0x78` 没有 ACK。可先离线审查目标 CPU SRAM 执行路径，确认能否安全地让 CPU 连续运行 GPIO 位模拟代码、把阶段/IDR 结果写入已审计的 SRAM 邮箱，再由调试器暂停并读回。若执行入口无法证明可靠，退回一笔最小地址探测，并明确软件输入采样不能证明模块端波形。硬件 I²C FIFO/EN、分频、复位和 NVM 仍不在本阶段。

## 7. V91 实际执行与恢复（2026-11-07）

### STM32 兼容初始化帧

- 阶段：`BBX_V91_STM32_COMPAT_INIT_A5_01`；JTAG IDCODE=`0x1E200A6F`，DAPLink 序列号=`07000001006700343500000a4e57354aa5a5a5a597969908`，JTAG 100 kHz；hart 经一次 halt 后 DMSTATUS=`0x00430382`。
- 前置寄存器快照：CLKEN=`0x21`、RST=`0`、MODULE=`2`、FIFO=`5`、STA/RAW=`0`；GPIO AFR0/1=`0`、ODR=`9`、DIR=`0xC`、OSOD=`0xC`、PUPD=`0x300`、IDR=`0x28`。GPIO I²C 帧只使用 ODR/IDR；硬件 I²C 控制器没有使能。
- 完整帧发送字节 26 个，ACK 采样均为高（26/26 NACK），目标 GPIO 写 712 次；阶段状态 `FAIL_OR_UNKNOWN`，综合日志 SHA256=`FFE0A95CE3973CA1980E8827D4722AC0421E8CAE7169BF8ED11730EABFB946AB`。第一字节地址 `0x78` 的 NACK 是关键观察；由于地址未 ACK，后续控制/初始化字节并非被从机接收的有效事务，不能拿它们判断 OLED 命令集。
- 这次已把 STM32 初始化命令序列（含最后的 `0xA5` 全显示命令）从主机侧送出，但无任何字节得到从机 ACK，且没有屏幕变化证据。因此不宣称屏幕初始化或 Hello 成功。日志中的 ACK 采样是 MCU 输入寄存器读数，未用仪器观察模块焊盘波形，不能单独区分线路电气问题与采样/路由问题。
- 末尾清理曾读到 ODR=`9`、DIR=`0xC`、IDR=`0x28`（SDA 高、SCL 低），说明清理值没有及时反映为空闲；未自动重试 OLED 帧。

### 单次 GPIO 空闲恢复

- 新阶段 `BBX_V91_GPIO_IDLE_RESTORE_01` 先核对预期故障态，再只写一次 `GPIOB_ODR`：`0x40000100 <- 0x0000000C`；随后等待 20 ms，用独立 SBA 读事务验证。
- 读回 ODR=`0xC`、DIR=`0xC`、IDR=`0x2C`（Pad8/SCL、Pad9/SDA 都为高），最终 SBCS=`0x20040404`，状态 `PASS_BOTH_LINES_RELEASED_IDLE`；目标 GPIO 写入 1 次，无 I²C 字节发送、无复位、无 resume、无重试。
- 综合日志 SHA256=`EEDAA2F65204ECCEE2E1528436EBD66391CC7ACE234BE9592FE94F08C3AD3224`。原始日志、JSON、命令、marker 均保存在 `runs/BBX_V91_GPIO_IDLE_RESTORE_01_20261107_131517_084899/` 及 `markers/BBX_V91_GPIO_IDLE_RESTORE_01.attempted.json`。

### 更新后的差距与决策

1. STM32 和 CY 在“开漏释放、GPIO 位模拟、地址字节 0x78、控制字节 0x00、SSD1306 初始化序列”上已完成源码对照；CY 端也实际发送了一遍初始化序列，但第一地址字节没有得到 ACK。
2. 因此当前首要缺口不是缺少 OLED 初始化命令，而是没有证明 Pad8/Pad9 上真实电气波形能到达 OLED、OLED 的 ACK 能被 Pad9 采到。优先调查首次地址帧的线路/采样路径；不能继续发送完整命令流来“碰运气”。
3. 没有示波器/逻辑分析仪也可继续纯软件排查，但要承认结果边界：一条短、单地址、单帧探测最多确认芯片内部 IDR 是否采到 ACK；无法证明模块端实际波形。更有价值的软件差分，是把同一 GPIO 序列改为目标 CPU 在 SRAM 中连续执行、结果写邮箱，再由调试器读取；执行能力和安全入口需先做单独可行性审查，不应把 halt 状态下的 SBA 边沿模拟当作 STM32 CPU 位模拟的等价实现。
4. 视觉 Hello 必须等 `0x78` 首字节可确认 ACK 后再进行；之后先单独发 `0x00/0xAE` 与 `0xA5` 等最小命令验证显示响应，再发完整初始化和 Hello 字模。

## 6. 来源与 SHA256

| 文件 | SHA256 |
|---|---|
| `D:\project\stm32\4-1oled\Hardware\OLED.c` | `93F0BE70BB5A76EC658E61A7490DB9FD7AB91FB14C44EF393B3BB0595AEC92B9` |
| `D:\project\stm32\4-1oled\Hardware\OLED.h` | `6A54200954374538660F0777FD31C1BECAAA5176CAE2DC942598ECDE2EC17514` |
| `D:\project\stm32\4-1oled\Hardware\OLED_Font.h` | `EB0B76B2DD439421B628908F1F368389AB15951462D9ADD89F450B934ECE38A0` |
| `D:\project\stm32\4-1oled\User\main.c` | `49E0A8E496424FA83ACC93B6BF65A874A9A1AE8A3E062EAF59C8C8D31B604BD1` |
| `D:\project\stm32\4-1oled\Start\system_stm32f10x.c` | `45F52950F5FC6509920FB26D1362E8457907C2D62FA455CBE3C6CE6DAA974A76` |
| `D:\project\stm32\4-1oled\Project.uvprojx` | `4C137637914671F0C5121865DDC0C9F3677D366653DA69BD3AFD9FA2D9A25453` |
| `D:\project\stm32\4-1oled\Objects\Project.axf` | `567A8F8AD288365685808C632AC1FDEE586BE7EC5640AFA6AF79CA3AF610F6A0` |

CY 寄存器证据与原始执行目录见 `runs/BBX_V90_GPIO_EXTERNAL_PULL_RESTORE_01_*`、`runs/BBX_V90_GPIO_EXTERNAL_PULL_SIGNATURE_02_*`、`runs/BBX_V90_GPIO_EXTERNAL_PULL_SIGNATURE_03_*`及`runs/BBX_V91_*`。V91后离线回归：34/34 通过。
