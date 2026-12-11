# I²C 初始化与一次主机读事务：手册、ARM 与实物边界

## 证据标签

- **[MANUAL]**《数字设计文档.pdf》，RISC-V 版本说明；对芯片寄存器定义的首要依据，但不能证明目标样片已正常实现。
- **[ARM]** `D:\project\63300\...\cj32l01xx_i2c.c` 与 `IIC_Master.c`；可复用软件顺序与协议流程，不能直接复制 ARM 专属复用编号、软复位位或分频参数。
- **[MODEL]** 当前仓库的行为级 I²C 模型 / V5.2 SBA-RIB 参考 RTL；只用于理解仿真，不等同实芯片。
- **[SILICON]** 只有真实探针日志或示波器波形。除明确列出的历史记录外，本文件不把任何阶段写成当前芯片状态。

## 基础地址与候选引脚

| 信号 | 数字手册映射 | 结论 |
|---|---|---|
| SYS_CTL | `0x40021800`，AHB3（PDF p.9、p.15） | 时钟/复位寄存器走 SYSCTRL 总线 |
| I²C | `0x40002800`，APB5（PDF p.9、p.15） | I²C 寄存器经 AHB/APB 桥访问 |
| Master SCL/SDA | Pad8=`Gpiob[2]` mux3 I2C_SCL `(io)`；Pad9=`Gpiob[3]` mux3 I2C_SDA `(io)`（PDF p.146） | 目前唯一能输出主机 SCL 的配对；板级必须确认为连到外部插座的那两脚 |
| GPIO B 控制块 | `0x40000100`，GPIO 端口每组间隔 `0x100`（PDF p.26） | Pad8/9 对应 GPIOB bit2/3 |
| GPIOB open-drain | `0x40000158`，低位 bit2/3（PDF p.26、p.30） | 置 `0x0C` 仅针对 B2/B3开漏位；先 RMW、读回 |
| GPIOB pull-up | `0x4000015C`，上拉字段 bit[11:6]；B2/B3 是 bit8/9（PDF p.26、p.30） | 片内上拉是辅助，不替代总线外部上拉验证 |
| GPIOB AFR1 | `0x40000168`，每 pin 3 bit（PDF p.26、p.31） | B2 字段[8:6]=3、B3 字段[11:9]=3，对应 I²C；目标合并位值 `0x000006C0`（读改写需保留其他 pin） |
| GPIOB 输入 | `0x40000150`（PDF p.26、p.29） | GPIO输入读数的 AF 路径行为未在手册充分描述；示波器/逻辑分析仪优先 |

上面的 GPIO 寄存器地址来自手册，但使用前要确认 GPIO 外设时钟 `PERI_CLKEN[0]` 已开。不能在其 clock-off 时把读数解释为当前 pad 配置。RISC-V pinmux 表给 Pad8/9 的 I²C 功能为 mux3；ARM 样例也写 Pad8/PB2、Pad9/PB3、AF3，二者在这对脚上吻合。

## 安全初始化顺序

| 步骤 | 地址 / 定义 | 文档/ARM 依据 | 前置与预期 | 异常处理 / 风险 |
|---|---|---|---|---|
| 0. 线路静态确认 | SCL=Pad8、SDA=Pad9、GND 共地、外部上拉至兼容电压 | [MANUAL] PDF p.146；[ARM] `IIC_Master.c` 117–193 | 两线空闲高、无短路/冲突、从机型号及地址有证据 | 任一低/浮空/上拉不明，停止；不要发 START。低风险测量 |
| 1. 打开所需时钟 | `PERI_CLKEN=0x4002180C`，bit0 GPIO、bit5 I²C | [MANUAL] clock table；[ARM] RCC `GPIO_PCLK=bit0`, `I2C_PCLK=bit5` | 用 RMW 保留其他位；写后独立读回确认 bit0/5 | 异常或不一致立刻停；时钟门控属低到中风险，可回退但需单独阶段 |
| 2. 检查复位 | `PERI_RST=0x40021810`，I²C bit5 | [MANUAL] SYSCTL reset table；ARM reset bit2 冲突，不能照搬 | 只读确认 bit5=0；本路线不主动发软复位 | bit5=1/未知即停；写复位高风险且目前不需要 |
| 3. 配 GPIO pad 电气属性 | GPIOB OSOD `+0x58`；PUPD `+0x5C` | [MANUAL] PDF p.26–30；[ARM] IIC_Master GPIO init | GPIO clock 开；先确认旧值并保持非 B2/B3 位；B2/B3 开漏；按板级上拉证据决定是否启用内部上拉 | 任何异常配置先恢复/单独授权；中风险，可能改动外部脚电平 |
| 4. 选 PADMUX | GPIOB AFR1 `+0x68`，B2/B3 mux3 | [MANUAL] PDF p.31、p.146；[ARM] 样例 AF3 | 先开漏，再将 B2/B3 选择到 I²C。读回字段正确；示波器看到两线空闲高 | 若绑定网络不是这两脚，禁止继续；中风险，AF 切换可能改变 pad 行为 |
| 5. 启用 I²C clock | `PERI_CLKEN[5]` | [MANUAL] SYSCTRL clock table；[ARM] MasterInit 208 | CLK bit确认=1后再读 I²C内寄存器 | 读回仍0则停；不进入 APB I²C寄存器 |
| 6. 读取默认状态 | `MODULE_CTRL +0`，`FIFO_STA +0x0C`，DIV0 `+0x10`，DIV1 `+0x14`，MODE `+0x20`，CTRL `+0x28`，HOLD `+0x38` | [MANUAL] PDF p.117–120 | 预期 reset 字段：MODULE writable bits=0、保留bit1读回1；FIFO `0x05`；DIV0 `0x20`、DIV1 `0x30`；MODE=1；CTRL默认0；HOLD=5 | 不符合时先记录，不盲写；读路径/时钟状态未知则标 UNKNOWN |
| 7. 分频 | DIV0/DIV1 `0x40002810/14`，raw 24-bit counts | [MANUAL] FSCL=`FPCLK/(DIV0+DIV1+2)`；[ARM] API 写 `H-1`,`L-1` | 首选验证手册默认 `0x20/0x30`，先测实物 SCL；只有确需调速才一项一项改。ARM FS 参数不能照搬为 raw | `FPCLK`未知时不要推断目标速率；单次变更可逆但要有独立恢复记录；中风险 |
| 8. 控制器预配置 | `I2CM_CTRL +0x28`：GCALL bit4、SBYTE bit3、HS bit2、STOP bit1、ADDR_MODE bit0；`HOLD +0x38` | [MANUAL] PDF p.119–120；[ARM] MasterInit 212–220 | 普通7-bit从机：ADDR_MODE=0、GCALL=0、SBYTE=0、HS=0；STOP位需遵循所选参考流程并观察总线；HOLD参考值5 | 手册仅说明 STOP 在 TX FIFO 空时的保持/终止语义，不能用未验证值掩盖 FIFO 状态；中风险 |
| 9. FIFO 与 master mode | MODULE_CTRL bit2 TX_FIFO_EN、bit3 RX_FIFO_EN；MODE bit0=1 | [MANUAL] PDF p.117、p.119；[ARM] MasterInit 221–222 | ARM 参考顺序：先两 FIFO=1（写有效位 `0x0C`），再 MODE=master；MODULE_CTRL读回保留bit1可能呈 `0x0E` | 先读当前值、确认 EN=0；写后独立读回；失败停；中高风险，不同时组合多个未知位 |
| 10. 地址与使能 | ADDR `+0x24`，7-bit raw地址；MODULE_CTRL bit0 I2C_EN | [MANUAL] PDF p.119；[ARM] IIC_Master 251–284 | 采用轮询 Master 样例顺序：设置地址→I2C_EN→清除旧状态→发送；地址 `0x50` 只是 ARM 样例，不是本板目标地址 | 地址必须由外设身份确认；避免全地址扫描；中高风险，启用控制器会影响物理脚 |
| 11. 事务与结果 | TX_FIFO `+0x08`：bit9 RESTART，bit8 R/W，bit7:0 data；RX FIFO同地址读；FIFO_STA/STA/RAW_INT/ICR | [MANUAL] PDF p.117–120；[ARM] IIC_Master 298–613 | 先用从机明确支持的只读寄存器：发寄存器指针，重复START读1字节；示波器/逻辑分析仪检查 START、地址、ACK、数据、NACK、STOP | NACK/AL/ADDR_ERR/timeout/FIFO异常立即停止；不要通过未记录的FIFO重写重复事务；高风险（外部总线有效动作） |

## ARM 流程差异与不确定项

1. `I2C_MasterInit()` 开 I²C clock 后写 DIV0、DIV1、MCTR、HOLD、RX/TX FIFO enable，最后写 MODE；它不做 reset、写后等待或逐项读回。
2. 轮询式 `IIC_Master.c` 在 MasterInit 之后设置 `ADDR=0x50`，再 `I2C_Cmd(ENABLE)`；写 FIFO 后以状态轮询方式判 NACK、事务完成与 STOP。具体 START 由控制器/FIFO行为发起，样例没有独立 START API。
3. 另一条 common FS 路径在启用控制器后才设地址，且用了 10-bit mode + `0x354`，但注释却称 7-bit。这条配置本身不一致，不用于本轮基线。
4. RISC-V 手册把 ADDR[9:0] 文字说明为“I2CS address”，与 I2CM 控制语义存在文档不清；用 ARM 7-bit示例只能作为候选，必须看实物 I²C地址波形。
5. 设计手册目录提及 I²C Feedback Delay，但正文对应内容缺失；任何额外反馈延时写入均不在当前计划中。
