# 下一步计划：ARM 同类 I²C 发送卡点复现与分层定位

日期：2026-11-09（Asia/Shanghai）
状态：计划稿；本轮未连接目标、未执行 MMIO 写入或 CPU resume。

## 当前工作假设

按用户指示，ARM 与 RISC-V 现场先归为同一类“Master 发送流程无法推进/FIFO 发送卡住”问题。这里的“同类”用于确定调查路线，不表示两次卡在完全相同的内部状态：ARM 报告记录的是 TX_NUM=0、SR=0x03 后未及时发 STOP；CY V8.8I-02 记录的是 TX_NUM=1、STA=0x01。后续必须用连续采样确认它们是否为同一子状态。

## 目标

复现 ARM 应用层“写一个字节—连续观察状态—FIFO 出队后及时 STOP—等待 WORK 清零”的过程，区分：

1. FIFO 字节是否被控制器取走；
2. DATA/WORK 是否经历了 ARM 报告中的阶段；
3. STOP 是否使控制器回到 idle；
4. 地址/数据是否得到 OLED 从机 ACK。

最终 OLED `Hello` 仍是总目标；本阶段不初始化屏幕、不写显示 RAM。

## 阶段 A：重插后的独立只读快照

**操作：**新建只读阶段和新日志目录，不沿用旧 marker。读 JTAG IDCODE、CPU 状态、DMSTATUS/SBCS、CLKEN、RST，以及时钟有效时的 MODULE_CTRL、FIFO_STA、I2C_STA、RAW_INTR、MCTR、MODE、ADDR、DIV0/1、HOLD、Pad8/9 配置和 IDR。至少连续采样三次，记录时间戳。

**准入条件：**目标与探针身份匹配；SBA idle/error-free；CPU 状态可控；CLKEN/RST 正常；TX FIFO 为空、WORK=0；Pad8/9 保持 I²C AF、开漏和上拉；阶段日志/marker 独立且未消费。

**分支：**
- 若 FIFO 非空、WORK 非零、SBA 错误或读数不一致：停止，不写寄存器、不发 STOP、不复位；保存现场，先评估恢复。
- 若空闲基线通过：进入阶段 B 的离线准备。只读快照通过本身不代表 I²C 通过。

**风险：**低；仅读目标状态。不得把 11 月 5 日重插前的读数当作当前状态。

## 阶段 B：离线准备 ARM 风格的 CPU 轮询程序

先审计已存在的 V77 SRAM/CPU-store、链接 map、RAM 固件加载和启动路径，确认能否在不写 Flash/NVR 的情况下执行短程序，并确认代码区、栈、邮箱地址互不重叠。若不能证明 SRAM 区域和启动方式安全，停止在准备阶段，不猜地址。

程序只实现一个受限事务：

1. 保持或核验 V8.8H 已验证的初始化值，不对初始化寄存器作多组穷举；
2. 目标 I²C 主机向 OLED 7-bit 地址 0x3C 发送最小、有限长度的单字节负载（优先用 OLED 合法的控制字节 `0x00`，不发送初始化序列）；
3. 在目标 CPU 上紧密轮询 FIFO_STA、I2C_STA、RAW_INTR，使用有上限的循环并记录每次状态变化；记录 DATA 是否曾置位、TX_NUM、WORK、NACK/STOP 标志；
4. 当 `DATA_seen=1 && TX_NUM=0` 时立即置 STOP，再轮询 WORK 清零并记录完成状态；
5. 任何硬超时或意外状态均写入 RAM 邮箱后停止事务，不自动重试、不复位、不继续发送；
6. 程序将结果写入经过 map 证明安全的 RAM 邮箱，完成后停在已知结束循环，OpenOCD 只负责读取邮箱和停机取证。

此负载只验证一次地址+控制字节传输，不会让屏幕显示内容。OLED ACK 与控制器 FIFO 推进分别判定，不能互相替代。

**离线交付：**源码、链接 map、固件 SHA256、寄存器只读/写白名单、状态机分支审查、编译日志；不把编译成功视为实物成功。

## 阶段 C：一次受控的 CPU 运行态实物探测

只有 A 通过、B 的 SRAM/启动审计通过后才考虑执行。使用新阶段编号、一次性 marker 和日志。CPU 运行期间由固件完成单次事务与连续采样；主机不在 CPU 运行时并发改写 I²C 寄存器。完成后 halt 并读邮箱，保存 JTAG/SBA 状态、邮箱和全部日志。目标代码不得写 Flash/NVR、改复位寄存器或执行第二次事务。

### 状态判读

| 邮箱观察 | 解释 | 下一步 |
|---|---|---|
| TX_NUM 从 1 变 0，DATA 曾置位，STOP 后 WORK 清零，收到 ACK | 主机发送状态机与从机握手基本成立 | 再分阶段测试 OLED 初始化；不要直接一次发完整 Hello |
| TX_NUM 从 1 变 0，DATA 曾置位，STOP 后 WORK 清零，但 NACK | 控制器能推进，优先检查 OLED 地址/接线/电气与 ACK 采样 | 停止，不改硬件 I²C 参数；核对 OLED 地址和线路 |
| TX_NUM=0、DATA=1、WORK=1 | 命中 ARM 报告中的 FIFO 空后等待 STOP 状态 | 确认程序已立即发 STOP；若仍不清 WORK，保存状态并停止 |
| TX_NUM 始终为 1、DATA 从未出现、WORK=1 | 与旧 RISC-V FIFO 滞留状态一致；单靠 ARM 的 FIFO 空后 STOP 逻辑不能解释 | 停止；检查硬件 START/发送启动条件及真实 SCL/SDA 活动，不再试写参数 |
| 超时、SBA 失联、邮箱无完成标志、异常 RAW | 状态未知 | 立即停止，不重试、不自动恢复；保留全部现场 |

## 风险与边界

- 本文件只批准和描述调查方案，不是目标写入授权；现阶段不写 MMIO、不恢复旧卡住状态、不执行 reset/resume/Flash/NVR。
- 阶段 A 为只读。阶段 C 会让 CPU 执行 RAM 代码并产生一次 I²C 总线事务，需单独核准具体程序、RAM 地址、寄存器写白名单和执行入口后再运行。
- 新插拔只说明用户重新连接过设备，不证明 FIFO/控制器当前为空；先做 A。
- 不自动恢复 CLK_DIV、MODULE_CTRL、FIFO 或 I2C_EN；异常时不尝试补 STOP，除非采样已证实到达 `TX_NUM=0 && DATA_seen` 这一条件。
- 需要物理波形时不把示波器探头靠近电脑主板；本方案先用 CPU 连续采样和 OLED ACK 状态邮箱。波形作为后续可选证据，不是本阶段准入条件。

## 依据

- ARM `IIC_Master.c`：连续轮询、DATA_seen、TX_NUM 清零后立即 STOP、等待 WORK 清零。
- ARM `cj32l01xx_i2c.c`：`I2C_WrByte()` 只写 TX FIFO，`I2C_GenerateStop()` 只置 STOP，关键握手在应用状态机。
- ARM 测试报告：记载 `STOP_MODE=SCL_L` 下 FIFO 空后 DATA 可能仍置位。
- CY `20_V88G_I_ARM_INIT_AND_OLED_FRAME_RESULT.md`：V8.8I-02 记录 FIFO=0x104、STA=0x1、RAW=0，40 轮 TX_NUM=1。
- 对照报告：`27_ARM_CY63300_FIFO_STALL_COMPARISON_20261109.md`。

## 本轮状态

- 完成：把 ARM 与 RISC-V 暂按同一类发送卡点处理，并确定下一步的判别流程。
- 未完成：重插后的当前硬件快照、RAM 执行安全审计、CPU 轮询程序准备和实物事务。
- 本轮目标 MMIO 写入数：0；CPU resume 数：0；Flash/NVR 操作数：0。
