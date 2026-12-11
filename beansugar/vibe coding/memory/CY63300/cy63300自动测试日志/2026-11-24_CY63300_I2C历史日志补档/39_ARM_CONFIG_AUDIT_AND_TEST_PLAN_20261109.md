# ARM 配置对照与下一轮 I²C 测试流程

日期：2026-11-09（Asia/Shanghai）  
范围：复核 `D:\project\63300\63300材料`、`D:\project\63300\CY63300_测试样例`、`D:\project\63300\CY63300芯片测试文档.docx`，结合 CY RISC-V V102 结果，规划下一轮测试。**本轮未访问芯片、未写寄存器、未复位或运行 CPU。**

## 结论

配置确实仍需继续核验，但现有证据不支持“只要再猜一组初始化值就会好”。V102 的分频、HOLD、Master 模式、FIFO、地址和 Pad8/9 AF3/开漏/上拉读回与 ARM Master 核心设置大致相符；然而单字节仍留在 FIFO。最显眼的配置疑点是 ARM SDK 内部 I²C 时钟位定义冲突，以及目前没有成功执行过 ARM 式的目标 CPU 实时轮询程序。

因此下一轮顺序应是：先恢复并读清 V102 卡住状态；确认 Master 源码/配置版本和 I²C 时钟位定义；再验证 CPU 可否从安全 SRAM 运行有限程序；只有运行路径证实后，才做一笔目标 CPU 控制的 OLED 短事务。不得继续在 FIFO 非空、WORK=1 时重复写 FIFO 或 STOP。

## 重点审查结果

| 主题 | ARM 资料中的实际内容 | 与当前 RISC-V 测试的关系 |
|---|---|---|
| 引脚 | 专用 Master 使用 Pad8=PB2/SCL、Pad9=PB3/SDA，AF3、开漏、上拉；PAD0/1 AF5 是无关附加设置 | V102 Pad8/9 读回与之相符；PAD0/1 不应照抄。 |
| 时钟 | RCC 枚举 `I2C_PCLK=bit5`，`PeriCLK_Cmd()` 据此置位；同版 device header 却写 bit2 | 需要以目标版本数字设计说明为准。当前 RISC-V 手册记录 bit5；不要用冲突宏推翻手册。 |
| 初始化 | DIV H/L=1000，驱动写 `0x3E7`；HOLD=5；7-bit；SCL_L；开 FIFO、MODE=Master；写地址；最后 I2C_EN | V102 核心值基本一致。可在下一次只读基线后按逐步顺序核验，不要一口气把 0x0F 当作所有初始化步骤。 |
| 事务前状态 | 每笔发送前清 MCTR.STOP 和 ICR 中 STOP/NACK/仲裁/地址错误标志 | RISC-V 新事务方案应显式核对此条件。若状态基线本已全零，则记录即可，避免为形式重复写。 |
| 发送和停止 | ARM CPU 连续采样 `SR/RISR/FIFO_SR`，记录 DATA/WORK 曾出现；TX_NUM=0 后发 STOP，再等 WORK=0 | V102 由 halted hart + OpenOCD 离散读状态。此前 `TX_NUM=1` 时 STOP 没有清 FIFO，符合手册边界，不能据此判断 STOP 配置错。 |
| 地址/对端 | ARM 的 0x50 是配套 CY Slave 的地址；A5/5A 回环不是 OLED 测试 | OLED 地址用 0x3C（7-bit raw）；成功门槛要看 OLED 地址 ACK，不能把 0x50 回环经验当 OLED 已响应。 |
| 构建产物 | 项目默认 `IIC_Master.c` 未参与构建、`IIC_Slave.c` 参与；现存 build log/map 是 Slave 构建 | Word 中 Master 连续通信的结论没有绑定到随附 AXF/map，先核实实际 Master 构建版本。 |

旧驱动库函数 `I2C_Master_FS_Routine()` 使用 GPIOA0/1、AF2、10-bit 地址模式，却将 `0x354` 注释为 7-bit，和专用 `IIC_Master.c` 不一致。后续只能按专用 Master 应用与目标芯片设计手册对照，不能混用旧例程。

## 推荐测试流程

### 阶段 0：清除 V102 未完成事务，建立真实新基线

V102 最后状态为 `TX_NUM=1 / WORK=1 / DATA_seen=0`。先让目标板完全断电（如 DAPLink 也给目标供电，则同时断开），再重新上电。随后仅做一次新的只读快照：TAP/IDCODE、DMSTATUS、SBCS、CLKEN/RST、MODULE、FIFO、STA、RAW、DIV0/1、MODE、MCTR、ADDR、HOLD、GPIOB ODR/DIR/OSOD/PUPD/AFR1/IDR。

**准入：**SBA idle/error-free、CLKEN/RST 符合设计文档、TX FIFO 空、WORK=0、RAW 无错误、Pad8/9 空闲高。若任一不满足，停止在快照，不发 STOP、不发 FIFO、不复位。

### 阶段 1：锁定要复现的 ARM Master 版本

离线核实 Keil target 的 IncludeInBuild、实际编译日志、AXF、map 与源文件 SHA256。明确选用 `IIC_Master.c` 专用实现，而非库中旧的 `I2C_Master_FS_Routine()`。若要以 ARM 实测作黄金参考，取得实际 Master AXF/map 与对应运行记录；当前随附构建默认是 Slave，不能用它声称 Master 已复现。

同时由数字设计说明确认 SYSCTRL I²C 时钟 bit5；将头文件 bit2 与枚举 bit5 的冲突作为版本/SDK 缺陷记录。不能为消除冲突而盲目写 bit2。

### 阶段 2：只核配置，不发事务

在空闲基线下，将设计手册和专用 ARM Master 的实际配置逐字段对照：

1. GPIO 时钟和 I²C 时钟门控；复位释放。
2. Pad8/PB2、Pad9/PB3：AF3、开漏、释放态、上拉；PAD0/1 不参与。
3. DIV0/DIV1=`0x3E7`、HOLD=5、MODE=Master、STOP_MODE=SCL_L、7-bit 地址模式。
4. FIFO 使能但先保持 I2C_EN=0；确认 FIFO 空、WORK=0。
5. 设置 OLED 地址 `0x3C`；最后才打开 I2C_EN，确认仍 idle、SCL/SDA 空闲高。
6. 事务前记录/清理由手册定义的旧状态标志；只有非零且语义可确认时才做对应清除。

这阶段只证明寄存器配置可见，**不证明** START 或任何引脚波形已产生。已有读回正确的字段不为得到更多 PASS 而重复写。

### 阶段 3：先打通目标 CPU 的有限执行路径

ARM 的关键不是寄存器值，而是主循环在 CPU 运行时连续轮询。CY 先前 V93 SRAM canary 的镜像写入/校验成功，但 DPC/PC 无法切到 SRAM 入口，因此没有证据证明代码运行。先用不碰 MMIO 的 RAM canary 单独验证：安全代码区/邮箱、PC/DPC 写入与读回、实际执行完成标记、halt 后取回邮箱。任何一步失败就停；不烧 Flash/NVR、不进入 I²C FIFO 实验。

### 阶段 4：一笔、限时、CPU 侧轮询的 OLED 短事务

仅在阶段 0–3 全通过后准备新阶段。CPU 程序只运行一笔短事务：保持已核对的 I²C 配置，向 7-bit 地址 0x3C 写一个 OLED 合法控制字节（例如 `0x00`，只用于验证地址/控制字节 ACK，不用于显示）；在目标上紧密轮询并把以下状态写入已审计邮箱：`TX_NUM`、曾见 WORK/DATA、NACK/地址错误/仲裁错误、最后 FIFO/STA/RAW、是否满足停止条件。

- `TX_NUM` 从 1 到 0，之后 NACK：主机确实推进到总线阶段，先查 OLED ACK/电气/地址；记录后停。
- `TX_NUM` 从 1 到 0、DATA 曾出现、STOP 后 WORK 清零且无 NACK：短事务通过，才进入 OLED 命令初始化。
- `TX_NUM=1` 一直不变、DATA 未出现：主机没有消费 FIFO；不追加 STOP/FIFO，不把它归结为 OLED 不 ACK，转查 START 产生条件、实际时钟、Pad 复用/控制器实现。
- 若出现 `TX_NUM=0, WORK=1, DATA_seen=1`：按已确认的 SCL_L 语义发一次 STOP 并等待 WORK 清零；只有该状态才匹配 ARM 文档记录的“FIFO 空后等待 STOP”卡点。
- 超时、异常 RAW、CPU 执行/邮箱校验失败：立即停，保留日志，不重试、不自动恢复。

示波器只作为外部确认工具：探头和地夹接目标板的测试点，避免接触电脑接口/主板；若探头位置、触发和接地尚不稳，就先以安全 RAM 邮箱完成状态机测试，不用“Single 未冻结”单独判无脉冲。

### 阶段 5：OLED 初始化与 Hello

短事务确认地址/控制字节成功后，按现有 STM32 SSD1306 驱动的初始化命令逐字节发送；每步保留 ACK/状态结果。初始化完成先写单个 GDDRAM 页/像素确认显示，再写 Hello 字符数据。不得从当前 FIFO 卡死状态直接续发完整初始化序列。

## 本轮停止条件与边界

- 本轮只审阅文件并写测试流程；没有任何真实硬件操作。
- V102 失败状态需要完整掉电后由新只读快照确认清除；不能把“重插过”或较早一次空闲读数当作当前状态。
- 当前最先要补的两项证据：**可执行的 CPU 轮询路径**、**真实 Master 构建与实测记录的版本绑定**。
- 目前最支持“配置/执行模型差异”的证据是 ARM 目标 CPU 实时轮询与 RISC-V halted-SBA 观察方法不同；最具体的静态配置矛盾是 I²C 时钟 bit2/bit5 定义不一致。但这两点尚未证明就是 ASIC 故障根因。

## 来源

- [ARM Master 应用](D:/project/63300/CY63300_测试样例/IIC_Master.c)：PAD/初始化约 117–290 行；单字节状态机约 298–570 行；A5/5A 主循环 626–681 行。
- [ARM I²C 驱动](D:/project/63300/CY63300_测试样例/Device_lib/src/cj32l01xx_i2c.c)：MasterInit 205–224 行；I2C_Cmd 272–277 行；地址/FIFO 307–344 行；STOP 397–404 行。
- [ARM RCC 枚举](D:/project/63300/CY63300_测试样例/Device_lib/inc/cj32l01xx_rcc.h)：I2C_PCLK bit5；[RCC 实现](D:/project/63300/CY63300_测试样例/Device_lib/src/cj32l01xx_rcc.c)：PeriCLK_Cmd 3–6 行。
- [ARM device header](D:/project/63300/CY63300_测试样例/Device/cj32l01xx.h)：bit2 宏定义约 667–668 行。
- `D:\project\63300\CY63300_测试样例\Chip.uvprojx`、`Listings\Chip.map`、`Objects\Chip.build_log.htm`：Master 未编译、Slave 已编译的工程证据。
- [测试文档](D:/project/63300/CY63300芯片测试文档.docx)：其中对 A5/5A 实测的文字结论需要与实际 Master 构建物关联后复现。
- [V102 结果](38_V102_SCOPE_ONE_BYTE_RESULT_20261109.md)：本项目最新单字节失败状态。
- [ARM FIFO 卡住对照](27_ARM_CY63300_FIFO_STALL_COMPARISON_20261109.md)：状态差异和 CPU 轮询流程对照。
- [V93 RAM canary](32_V93_RAM_EXEC_CANARY_RESULT_20261109.md)：CPU SRAM 执行尚未证实。
