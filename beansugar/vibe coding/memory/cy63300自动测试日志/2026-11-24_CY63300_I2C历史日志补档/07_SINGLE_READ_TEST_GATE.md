# 历史方案：单次只读 I²C 身份寄存器测试

> **状态：已被当前 4 针 SSD1306 OLED 场景取代，不可直接执行。** OLED 示例路径是写命令/显示数据，当前资料未确认可安全读取的身份寄存器。当前外设画像与首笔有界写事务见 [`09_OLED_SLAVE_PROFILE.md`](09_OLED_SLAVE_PROFILE.md)。本文件保留 MPU 身份寄存器方案作为历史记录；不得把它当成当前接线或授权。

状态：**未准入执行，等待外设身份/接线确认。**

## 已具备的芯片侧条件

最后一次有日志的 V8.4C 读回：时钟开、复位释放；GPIOB Pad8/PB2 与 Pad9/PB3 为 AF3、开漏、内部上拉，ODR 释放，输入位高；I²C 主模式、DIV0/DIV1=`0x20/0x30`；两 FIFO 已启用且为空；I2C_EN=0；I2C_STA=0、RAW_INTR_STA=0。目标状态不是实时保证；下一次执行前还要在同一会话重新只读核验。

## 执行前必须知道

1. 当前实际接在 Pad8/SCL、Pad9/SDA 的从机型号和供电电压。
2. 从机与 CY63300 共地，连接位置/排线方向可复核，SCL/SDA 未交叉或短路；外部上拉电压与芯片 IO 兼容。
3. 地址由器件地址脚/模块资料确定。若是 MPU 家族，只能按 AD0 实际高低选择已确认的 7-bit 地址；不以板上丝印替代芯片型号确认。
4. 目标身份寄存器确认为只读，寄存器指针和预期值来自对应器件版本的数据手册。
5. 示波器/逻辑分析仪准备好：两通道地夹都接目标板 GND；CH1 接 Pad8/SCL，CH2 接 Pad9/SDA；触发 START 或 SCL 边沿。先看空闲高，再进行单笔事务。

任一项未知则不发 START、不做地址全扫描。内部上拉读到高不能替代外部电气确认。

## 依据的主机序列

**[MANUAL]** RISC-V 数字设计说明：I²C base `0x40002800`；ADDR `+0x24`；MODULE_CTRL `+0x00`；TX_FIFO `+0x08`；FIFO_STA `+0x0C`；MODE `+0x20`；I2CM_CTRL `+0x28`；I2C_STA `+0x3C`；RAW_INTR_STA `+0x58`。TX_FIFO 数据格式：bit9 RESTART，bit8 R/W_CONTROL（1=read、0=write），bits[7:0] data。I2CM_CTRL STOP=0 时 TX FIFO 空会保持 SCL 低；STOP=1 时结束事务并发 STOP。

**[ARM]** `IIC_Master.c` 的主机样例：MasterInit（时钟、分频、MCTR/HOLD、FIFO、MODE）→设置目标地址→使能 I²C→清旧状态→写寄存器指针→按需写 RESTART/READ 控制字→请求 STOP→有限轮询 NACK、TX FIFO、I2CM_WORK/STOP。其地址`0x50`是样例，禁止复制成当前目标地址。`cj32l01xx_i2c.c` 的 `I2CM_RdCtrl(RESTART, len)` 每个 read command 写一个控制字，RESTART 命令为`RESTART|READ`；`I2C_GenerateStop()` 设置 STOP 位。

START 如何从第一笔 TX FIFO 项触发、地址是否原样 7-bit 被硬件采纳，仍需实物波形验证；不把 ARM 代码当成流片行为保证。

## 条件满足后的单笔事务候选

若从机支持“寄存器指针 + repeated START + 单字节读”的只读身份访问，目标序列可为：

1. 确认当前控制器禁用、FIFO 空、状态无 NACK/地址错误、线路空闲高。
2. 以 raw 7-bit 写 ADDR（单独写、独立读回），再设置 MODULE_CTRL.I2C_EN；不改分频/模式/STOP/阈值。
3. TX FIFO 依次只放：目标只读寄存器指针；`0x300`（RESTART|READ）；`0x100`（READ 一个字节）。具体指针必须由设备数据手册核实，不能在通用脚本里硬编码猜测。
4. 按 ARM 流程将 STOP 置位，等待有限时间。读取 FIFO_STA、I2C_STA、RAW_INTR_STA 和单个 RX_FIFO 字；同时保存示波器采集。
5. 正常结果需同时有有效 START/地址 ACK/寄存器指针 ACK/重复 START/读字节/master NACK/STOP，I2C_STA 回 idle，RX FIFO 恰有1字节且身份值匹配。

### 失败处理

- 地址 NACK、地址错误、总线仲裁丢失、FIFO 状态不符、超时或波形异常：不重发、不换地址、不追加数据字。
- 若已进入 master active 状态，按 ARM 的 `I2C_GenerateStop()` 语义最多请求一次 STOP 释放总线；记录该清理动作和读回结果。不要 reset、断电、Flash/NVR 或恢复任何设备寄存器。
- 因 NACK/超时而没有完整证据时，结论标为失败/未知；不能由 OpenOCD DMI/SBA SUCCESS 或 SBCS clean 推断总线成功。

## 风险

该只读测试仍会向从机发送寄存器指针，属于外部总线写方向的短暂控制字，但不会向设备配置寄存器写数据。只有确认该指针寄存器只读或纯地址指针后才可执行。未知设备上“读”也可能触发副作用，所以本阶段必须先做身份/数据手册确认。

当前本机目录有 MPU6050 资料；历史模块照片丝印是“MPU-9250/6500/9255”，这不能确认板上实际芯片，也不能直接确定 WHO_AM_I 预期值。厂商资料可先给出候选：MPU-9250 的只读 `WHO_AM_I` 是寄存器 `0x75`、典型值 `0x71`；MPU-6500 的 `WHOAMI` 同在 `0x75`、默认值 `0x70`。两者 I²C 地址均可为 `0x68/0x69`，由 AD0 决定。资料：[TDK/InvenSense MPU-9250 Register Map](https://invensense.tdk.com/wp-content/uploads/2015/02/RM-MPU-9250A-00-v1.6.pdf)、[TDK/InvenSense MPU-6500 Register Map](https://invensense.tdk.com/wp-content/uploads/2015/02/MPU-6500-Register-Map2.pdf)。由于该模块也可能装 MPU-9255 或兼容替代芯片，必须先确认实际器件，不能只依据卖家模块丝印来判定 expected ID。
