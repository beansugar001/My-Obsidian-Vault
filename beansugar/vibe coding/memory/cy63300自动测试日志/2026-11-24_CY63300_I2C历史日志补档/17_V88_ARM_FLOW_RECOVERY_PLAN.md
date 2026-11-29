# V8.8：按 ARM 参考流程定位 I²C 控制器停滞

日期：2026-11-05（Asia/Shanghai）  
范围：在用户重新插拔目标板后，依据手册、ARM 软件流程和参考 RTL 规划下一步。本文只做资料分析，不授权或执行目标操作。

## 当前结论

可以按 ARM 流程做对照，但 **V8.7 并没有完整复现 ARM 轮询样例**，所以不能说“ARM 流程也失败”。V8.7 停在 OLED 第一个控制字节 `0x00`：FIFO 仍有 1 字，`I2CM_WORK=1`、`I2CM_DATA=0`、RAW=0；没有发送命令 `0xAE`，没有完成 OLED 帧，也没有引脚波形证据。用户刚重新插拔，但重插后的空闲状态尚未由新日志确认。

## 资料给出的使用流程

### RISC-V 数字设计手册（目标寄存器依据）

- `PERI_CLKEN=0x4002180C`：GPIO bit0、I²C bit5；`PERI_RST=0x40021810`：RISC-V I²C 复位状态看 bit5。ARM RCC 头文件的 I²C reset bit 与此冲突，不能照抄。
- I²C 基址 `0x40002800`，APB5；TX FIFO `+0x08`、FIFO_STA `+0x0C`、DIV0/1 `+0x10/+0x14`、MODE `+0x20`、ADDR `+0x24`、MCTR `+0x28`、HOLD `+0x38`、STA `+0x3C`。
- Master 7-bit 用 `MCTR[0]=0`。`MCTR[1]=0` 时，TX FIFO 空则保持 SCL 低；置 1 后，FIFO 空时终止事务并发 STOP。STA 的 WORK/DATA 位是控制器内部状态，不等价于引脚波形或 ACK。
- 手册公式 `FSCL=FPCLK/(DIV0+DIV1+2)`。ARM 测试输入 H/L=1000，经驱动的 `value-1` 写法变为 `0x3E7/0x3E7`；若 PCLK=16 MHz，估算 SCL 约 8 kHz。实际 PCLK 尚未确认。目录列出 I²C Feedback Delay，但书签未定义；当前可读正文没有给出具体反馈延迟/START 时序。

### ARM 轮询主机样例 `IIC_Master.c`

| 步骤 | 参考样例 | 对 RISC-V 的处理 |
|---|---|---|
| GPIO | Pad8/PB2、Pad9/PB3，开漏、AF3、上拉 | pad 选择吻合；寄存器地址/位按 RISC-V 手册核对 |
| 初始化 | DIV 输入 1000/1000、HOLD=5、关闭 GCALL/SBYTE/HS、STOP_MODE=SCL_L、7-bit | raw DIV 为 `0x3E7/0x3E7`；先确认目标 PCLK，再作为慢速对照 |
| 控制器顺序 | MasterInit（clock、DIV、MCTR、HOLD、FIFO、MODE）→ 写地址 → I2C_EN → 清旧 flags | 采用软件顺序，RISC-V clock/reset 位采用 RISC-V 手册定义 |
| 发送完成 | TX FIFO 写一字节；CPU 紧密轮询 WORK、DATA、FIFO；观察到 DATA 且 TX_NUM=0 后才 STOP，并等到 idle | PC/SBA 毫秒级轮询不等价；建议在芯片端运行小型 RISC-V 轮询程序并把过程记录到 RAM mailbox |
| 测试字节 | 地址 `0x50`，发送 `0xA5`、`0x5A`，分帧 STOP | 这是通用主机诊断，不是 OLED 显示命令，不能直接照搬给 OLED |

另一个 ARM library demo 在 `cj32l01xx_i2c.c` 中使用不同分频值 `0x10/0x24`，且设 10-bit 地址；它不是 `IIC_Master.c` 的 7-bit 测试流程。SSD1306 则要求命令控制字节 `0x00`+命令、数据控制字节 `0x40`+数据，均在同一 START/STOP 帧中；`0x78` 线上地址字节对应 7-bit 地址 `0x3C`。

## V8.7 与 ARM 参考的实质差异

1. **分频不同：**V8.7 保留了 `DIV0=0x20, DIV1=0x30`；ARM 轮询样例编程为 `0x3E7/0x3E7`。慢速值可作为时序差异判别变量，但不能未经检查直接认定它是根因。
2. **状态轮询不同：**ARM CPU 紧密轮询且记录是否见过 DATA；V8.7 由 PC 通过 SBA 间隔采样，可能错过 DATA 瞬态。
3. **协议帧不完整：**V8.7 只尝试 `0x00`，超时即停；没有发送 `0xAE`，也没有完成 OLED 命令帧。
4. **无物理层证据：**寄存器显示 FIFO/WORK 状态，不能判断 Pad8/9 上有没有 START、SCL 时钟、地址 ACK。

## 下一步路线与风险门

### A. 新阶段只读确认重插效果

先检查唯一 TAP/IDCODE、CPU halted、DMSTATUS、SBCS，读取 `PERI_CLKEN` 和 `PERI_RST`。若 I²C 时钟关闭，跳过所有 I²C 内部寄存器读取。若时钟开且复位释放，才读取 MODULE/FIFO/STA/RAW/MCTR/DIV/MODE/ADDR/HOLD，确认 TX_NUM=0、WORK=0、没有错误。任何 JTAG/SBA 异常或非空闲状态都停止；不发 FIFO、不写 STOP、不软件复位。

### B. 仅在空闲基线通过后，准备 ARM 参数对照

新阶段逐项读改写并读回：RISC-V 定义的 GPIO/I²C clock 与 reset 状态；Pad8/9 开漏、AF3、释放；DIV0/DIV1=`0x3E7`、HOLD=5、MCTR=0、MODE=Master、TX/RX FIFO enable；写目标地址 `0x3C`，最后 I2C_EN。逐项核对、发生异常立即停。配置阶段不应主动启动总线，但需确认 FIFO 仍空、WORK=0。

这是中等风险的可逆寄存器配置；实际 FIFO 写入属于独立的总线事务风险，不能与初始化批量执行。

### C. 先确认控制器状态机，再点亮 OLED

最佳的软件观测方式是把 ARM 轮询逻辑移植为 RISC-V 小程序：发送后由 CPU 快速记录是否经历 WORK/DATA、TX_NUM 变化、RAW flags、STOP 和最终 idle，并写入 RAM mailbox。不要依赖未经验证的 Debug Program Buffer postexec，也不写 Flash/NVR。先确认现有的 RAM 执行和 mailbox 路径是否安全可靠；若未证明，则这一步先离线编译/仿真，不运行实物代码。

OLED 测试用 SSD1306 合法帧 `[0x00, command]`，控制字节和命令须属于同一事务。单帧能完成且 STOP/idle 通过后，才做初始化、设页列，再发 `[0x40, 0x01]` 的单像素数据。不要把 ARM 的 `0xA5/0x5A` 当作 OLED 命令。

当前手册对 START/FIFO 装帧/feedback delay 不完整，流片版 I²C RTL 不可用。若芯片端 mailbox 路径不能验证，先向原厂索取对应芯片版本的主机事务/FIFO/START/feedback-delay 说明，或使用不会把探头带到电脑主板附近的隔离夹具/逻辑分析仪。用户已明确不愿冒探头短接主板的风险，本路线不要求手持探针靠近电脑主板。

## 结果判读

| 芯片端观测 | 说明与动作 |
|---|---|
| DATA 曾置位、TX_NUM 清零、STOP/WORK 回到 idle | 控制器推进得到软件证据；仍需从机 ACK/显示或线级证据确认物理通信 |
| WORK=1、DATA=0、TX_NUM 不减 | 停在数据阶段前；候选包括 START/地址/feedback/pad/clock 条件。停止，不再塞 FIFO |
| FIFO 消耗、RAW_NACK 置位 | 控制器推进到 NACK 相关路径；再核地址/物理上拉/波形，不自动换地址或重试 |
| SBCS busy/error、JTAG/SBA读值矛盾 | 调试证据不可信，立即停止，不继续写或恢复 |

## 执行状态

- 本轮只读了已有资料、V8.7 脚本/结果和参考 mock RTL；没有连接硬件，没有目标寄存器读写、复位、resume、Flash/NVR 或示波器操作。
- 用户已重新插拔；新上电后的芯片状态尚未测量。下一步应先做阶段 A 的独立只读快照。

## 主要来源

- [RISC-V 数字设计说明](</D:/project/RISCV-63300/数字设计文档.pdf>)：PDF pp.117–120；摘录 `manual_extracts.md`。
- [ARM 轮询主机样例](</D:/project/63300/CY63300_测试样例/IIC_Master.c>)。
- ARM library: `D:\project\63300\63300材料\cod\CY63300_SecureFw_cs_common_chip\DRIVER_LIB\src\cj32l01xx_i2c.c`。
- [V8.7 硅片结果](</C:/Users/24796/Documents/组/CY63300_I2C_BLACKBOX/16_V87_ONE_PIXEL_FAILFAST_RESULT.md>)。
- [行为级模型](</D:/project/RISCV-63300/恢复jtag后/cy63300_v31_i2c/rtl/i2c_behavioral_mmio.v>)（非流片 I²C RTL）。
