# ARM 版 CY63300 与当前 RISC-V I²C FIFO 卡顿步骤对照

日期：2026-11-09（Asia/Shanghai）  
范围：只读审查 `D:\project\63300` 中 ARM/Cortex-M0+ 的 CY63300 工程、驱动与测试文档，并与本项目 V8.8G–I、V91 实测记录比较；本次未连接目标芯片、未执行 MMIO 写入。

## 结论先行

ARM 工程资料里确实记录了 FIFO 空后、`STOP_MODE=SCL_L` 时 `I2CM_DATA` 可能仍为 1，导致软件若等待 `DATA=0` 就停在 `SR=0x03`；资料给出的修正是：观察到 DATA 曾置位且 `TX_NUM=0` 后立即发 STOP，再等待 WORK 清零。

但是，这与 CY RISC-V 端 V8.8I-02 的已记录卡点**不是同一个状态**：RISC-V 读到 `FIFO=0x104`（TX_NUM=1）、`STA=0x1`（WORK=1、DATA=0）、`RAW=0`，也就是字节仍留在 TX FIFO、尚未进入“FIFO 空但 DATA 卡住”的阶段。ARM 的 STOP 时序经验值得用于下一版状态机，但仅凭它不能解释当前 TX_NUM 为什么保持 1，也不能证明该修改会让 RISC-V 硬件开始取 FIFO。

最重要的实验差异是执行模型：ARM 的 `IIC_Master.c` 由**正在运行的 CPU**在写 FIFO 后立即连续轮询寄存器、记录瞬态状态，并按状态机发 STOP；V8.8I 则是 OpenOCD/SBA 写 FIFO，hart 保持 halted，再由调试器间隔读取状态。初始化寄存器值大体一致，事务期间的控制与观测方法不同。

## 1. 实际审阅的 ARM 文件与证据强度

| 文件 | 观察到的内容 | 证据定位 |
|---|---|---|
| `D:\project\63300\CY63300_测试样例\IIC_Master.c` | PAD8/9 配置；Master 初始化；单字节发送状态机；A5/5A 周期测试 | GPIO 初始化约 117–194 行；外设初始化约 200–290 行；发送约 298 行起；主循环在文件末尾 |
| `D:\project\63300\CY63300_测试样例\Device_lib\src\cj32l01xx_i2c.c` | MasterInit、EN、地址、FIFO 写、STOP 实现 | 205–223、272–277、307–329、397–404 行 |
| `D:\project\63300\CY63300_测试样例\Device_lib\inc\cj32l01xx_rcc.h` | I2C_PCLK 为 bit5 | 枚举约 33 行 |
| `D:\project\63300\CY63300_测试样例\Chip.uvprojx` | 当前随附工程构建设置 | 418–428 行 main 不参与；474–484 行 IIC_Slave 参与；530–540 行 IIC_Master 不参与 |
| `D:\project\63300\CY63300芯片测试文档.docx` | 汇总寄存器地址、初始化值、FIFO 状态解释、STOP 卡住现象及声称的连续 Master/Slave 实测结果 | I²C 章节 5.1–5.6、8.1–8.2，尤其 5.4 |

该 Word 文档称 Master 端连续 A5/5A、Slave 端 RX 计数增长，属于项目测试报告中的实测陈述；但当前保存的 `Chip.uvprojx`/`Chip.lnp`/build log 是 **IIC_Slave 构建**，并未链接 `iic_master.o`。所以这份随附构建产物不能独立复现或证明 Master 实测；需要 ARM 测试人员提供实际 Master 构建配置、AXF/map 和运行日志，才能把成功记录绑定到具体固件版本。

另对 `CY63300_SecureFw_cs_common_chip`、`_cs_master`、`_cs_secu_chip` 三份驱动做了哈希比较：三者 `cj32l01xx_i2c.c` SHA256 完全相同（`0CB18540...A086C379`）。测试样例的独立拷贝比它们只多一个 `#include "sys.h"`；I2C_MasterInit、I2C_WrByte、I2C_GenerateStop 等实现相同。因此以下 FIFO/STOP 流程判断不仅依赖一份样例副本。

## 2. ARM 版实际初始化和发送流程

### GPIO 与时钟

- `PeriCLK_Cmd(GPIO_PCLK, ENABLE)`；RCC 驱动实际做对 `M0_SYSCTRL->PCLK_EN` 的位操作，I2C_PCLK 是 bit5。`I2C_MasterInit()` 内部也会开启 I2C_PCLK。
- PAD8=GPIOB2=SCL、PAD9=GPIOB3=SDA；Master GPIO 配置为开漏输出、快速、高驱动，AF3，PUPD 上拉。
- 工程另将 PAD0/1 配成 AF5 浮空输入；它们不在 IIC_Master.c 声明的 PAD8/9 I²C 主线上，不能把这组额外配置误认为 SCL/SDA。

### 控制器初始化

`IIC_Master.c` 配置 `CLK_Div_H=1000`、`CLK_Div_L=1000`、`HOLD=5`、GCALL/HS/SBYTE 关闭、`STOP_MODE=SCL_L`、7-bit 地址模式。驱动将 DIV 写为输入值减 1，因此实际 DIV0/DIV1 为 `999=0x3E7`；MCTR 写入配置值；MD_CTR 先开 TX/RX FIFO、MODE 设 Master。随后 `I2C_SetAddr(0x50)`，再 `I2C_Cmd(ENABLE)`，即设置地址后才开 I2C_EN。

### 单字节事务状态机

1. 新一笔发送前清除 MCTR 的 STOP 位；清 STOP/NACK/仲裁丢失/地址错误标志。
2. 写一个字节入 TX FIFO。
3. CPU 运行循环连续采样 SR、RISR、FIFO_SR，粘住“曾见 WORK / DATA”的状态；NACK、仲裁丢失、地址错误都有独立分支。
4. 当 `DATA 曾出现 && TX_NUM==0` 时立即跳出 FIFO 等待。**不等 `DATA` 清零。**
5. 调用 `I2C_GenerateStop()`，随后轮询 `I2CM_WORK==0`；看到 STOP 后清 STOP 中断并保存 SR/FIFO_SR/RISR。
6. 超时则记录错误并保存状态，不把 TX_FIFO 写入成功当作传输成功。

驱动库的 `I2C_WrByte()` 本身只检查 TX FIFO FULL 后写 FIFO，不负责 START、等待发送完成或 STOP。`I2C_GenerateStop()` 本身只置 MCTR STOP 位，不等待 STOP 完成；完成判断由应用层负责。关键时序在应用层，不是单靠库函数调用。

## 3. ARM 与当前 CY RISC-V 步骤差异

| 项目 | ARM 资料中的 Master 流程 | CY RISC-V 已执行流程 | 判断 |
|---|---|---|---|
| CPU 是否运行 | 应用 main 正常运行；写 FIFO 后立即轮询 | OpenOCD 脚本先 halt hart，再用 SBA 操作 MMIO；V8.8I 期间 CPU halted | 这是最大的流程差异；ARM 观察瞬态，RISC-V 只看调试器离散快照。 |
| GPIO/Pad | Pad8/9、AF3、开漏、PUPD 上拉 | V8.8H/I 快照 AFR1=`0x6C0`、OSOD=`0xC`、PUPD=`0x300`、DIR/ODR=`0xC`、IDR=`0x2C` | 读回值与 ARM Master 的 Pad 配置一致；目前没有配置差异的直接证据。 |
| 外设时钟/复位 | GPIO 时钟先开；MasterInit 内开 I2C bit5；未见必须先脉冲 I2C 软复位 | CLKEN=`0x21`，RST=`0` | 前置门控/复位状态相符。 |
| 分频/HOLD | 结构体 1000/1000，驱动写 `0x3E7/0x3E7`；HOLD=5 | V8.8H/I 为 `0x3E7/0x3E7`、HOLD=5 | 数值相符。 |
| Master/地址 | 7-bit；测试例程设 ADDR=`0x50`；设置后 EN | OLED 测试设 ADDR=`0x3C`；设置后 EN | 地址不同是因为从机不同；`0x3C` 是 OLED 7-bit 地址，不能与 ARM 测试对象 `0x50` 混为一谈。两边都按 raw 7-bit 地址写寄存器。 |
| FIFO/EN 顺序 | MasterInit 开 FIFO；SetAddr；I2C_Cmd 开 EN | V8.8H：写 DIV、FIFO enable、ADDR=`0x3C`、I2C_EN 最后置位 | 逻辑顺序相符；RISC-V 通过 SBA 配置并读回。 |
| 事务前状态 | 每次发字节前显式清 STOP 和相关中断 | V8.8I 读到初始 MCTR=0、RAW=0，但没有在入 FIFO 前显式写 MCTR 清 STOP 或清中断 | 静态读值等于目标值，但缺少 ARM 那个每笔事务状态复位步骤；值得补进下一版软件测试。 |
| 出队判据 | 粘住 DATA 曾经出现，等待 TX_NUM=0 | V8.8I 用调试器观察 TX_NUM/WORK，未在 CPU 中连续采样 DATA | RISC-V 脚本无法证明 DATA 瞬态从未出现；但 TX_NUM 始终 1 表明没有观察到 FIFO 出队。 |
| STOP 时机 | TX_NUM=0 且见过 DATA 后立即写 STOP，再等 WORK=0 | V8.8I 计划在 TX_NUM=0 后才结束当前字节/帧；本次 TX_NUM=1 超时后异常退出，未发 STOP | V8.8I 未走到 ARM 的 STOP 状态点；失败后无 STOP 与 ARM 的超时/收尾状态机不同。 |
| 从机与验收 | 有匹配的 ARM 版 I²C Slave，地址 `0x50`；看 Master tx_count 与 Slave rx_count/data，报告称连续成功 | 单 CY RISC-V 主机连 OLED 地址 `0x3C`；V8.8I RAW=0、STA=1、FIFO 未出队；没有从机侧计数邮箱 | ARM 的双芯片回环证明路径更完整；RISC-V 的 `RAW=0` 不能当作 ACK，也无法把 OLED 未应答与主机未启动区分开。 |
| 总线帧 | ARM诊断函数一次发一个数据字节后 STOP | OLED 需要地址+控制字节+命令字节组成的显示命令帧；V8.8I 脚本企图连续发送控制字节和命令后再 STOP | 测试事务长度不同。ARM `0xA5/0x5A` 样例不等价于 OLED 三字节命令，但可复用首字节出队与 STOP 状态机。 |

## 4. “FIFO 卡住”是否同一个问题

ARM 文档描述的已知陷阱是：`STOP_MODE=SCL_L`、TX FIFO 已空后硬件保持 SCL 低，`I2CM_DATA` 可能仍置位；旧代码再等待 DATA 清零，会卡在 `SR=0x03`（WORK=1、DATA=1、TX_NUM=0）。这说明“控制器已经发送到 FIFO 末端，正在等软件 STOP”。

RISC-V V8.8I-02 的实际快照为 `FIFO=0x104`（TX_NUM=1）、`STA=0x1`（WORK=1、DATA=0）、`RAW=0`，说明“FIFO 中的字节尚未被控制器取走”；报告中的 40 轮都没有变化。它不是 `TX_NUM=0/SR=0x03`。因此：

- 如果会议中 ARM 人员看到的是 TX_NUM=0、SR=0x03，他们的问题与文档的 STOP 等待错误相同；按顺序发 STOP 是针对该状态的修正。
- 如果他们看到 TX_NUM 一直为 1，才与本项目 V8.8I 的字节滞留更接近。现有 ARM 报告和打包构建没有提供那次失败的逐轮原始值，暂时无法确认两者是否同因。
- 对 RISC-V 的 `TX_NUM=1`，单纯把软件改成 FIFO 空后发 STOP不能证明可修复；必须先让控制器进入真实的 DATA/出队状态，或由实物状态/波形/ARM 失败日志证明它已经到达另一种卡点。

## 5. 当前欠缺及建议测试顺序

1. **索取 ARM 失败现场的最小证据**：TX 前后的 MODULE/MCTR/MODE/ADDR/DIV/HOLD；每轮 FIFO_SR、SR、RISR；CPU 是 running 还是 halted；是否已调用 `I2C_GenerateStop()`；从机地址/是否接匹配 Slave；引脚 AF/外部上拉；复现使用的 Master AXF/map。关键先问清失败时 TX_NUM 是 1 还是 0、SR 是 `0x01` 还是 `0x03`。
2. **核实重插后的当前基线**：只读 FIFO_SR、SR、RISR、MODULE、MCTR、MODE、ADDR、DIV0/1、HOLD、Pad IDR，并确认 FIFO 是否确实回空、WORK 是否清零。不要把 11 月 5 日 V8.8I 日志当作重插后的当前状态。
3. **最小化协议差分**：避免直接重发完整 OLED 初始化。若状态基线空闲，按 ARM 单字节状态机设计一个明确的短事务，采用真实运行的目标 CPU 轮询，并将“见到 DATA、TX_NUM 清零、STOP、WORK 清零、RAW/NACK”写入 RAM 邮箱。若用 OpenOCD halted-SBA 驱动，必须标记为不同实验，不能声称复现 ARM 应用行为。
4. **不要把 `0x50` 成功直接套在 OLED 上**：最强对照是 ARM 测试中已知可用的 `0x50` Slave 环回，因为它能得到收端 RX 计数；随后才对 OLED `0x3C` 做地址 ACK 和 SSD1306 命令测试。若使用同一 CY 实物但无可连接的 `0x50` Slave，不能把 OLED 的 NACK 用来评估一般 Master FIFO 传输能力。
5. **状态分支**：`TX_NUM=1` 且 DATA 始终未见：定位事务启动/总线活动/外设请求接受条件；`TX_NUM=0, DATA=1, WORK=1`：立即 STOP，不等待 DATA 清零；`TX_NUM=0, WORK=0`：查 NACK/STOP 与接收端计数；任何 NACK、异常 RAW、无法恢复总线均停止，不追加其他寄存器试值。

## 6. 文件校验值

| 文件 | SHA256 |
|---|---|
| `D:\project\63300\CY63300_测试样例\IIC_Master.c` | `50704B5EBF0D9573F8EED23566AE5235B500EFB195C0C19D72E7813F165BD4E7` |
| `D:\project\63300\CY63300_测试样例\Device_lib\src\cj32l01xx_i2c.c` | `CC40138708B32C56F161005912AD198D7A3C567255C3FC61FB215EC845FFA803` |
| `D:\project\63300\63300材料\cod\CY63300_SecureFw_cs_common_chip\DRIVER_LIB\src\cj32l01xx_i2c.c`（master/secu 副本同哈希） | `0CB18540CFD2009A65137F86A2C06F94A26B5BE759287F8A91345223A086C379` |
| `D:\project\63300\CY63300_测试样例\Device_lib\inc\cj32l01xx_i2c.h` | `CE1C031545D7B5F3FCEFE7E996E065B488D51D8FF21FF0E15289BC478E644EF7` |
| `D:\project\63300\CY63300芯片测试文档.docx` | `D726D184F469DCB1738F30A1C18DBB1EAFD7715C490D9553A44643AA70195465` |
| `D:\project\63300\CY63300_测试样例\Chip.uvprojx` | `5485E4420679E0868B5F85BECB1D4CF8DBC3E0B20D7622B2E89E995693D40590` |

CY 侧基线来源：`20_V88G_I_ARM_INIT_AND_OLED_FRAME_RESULT.md`、`runs/BBX_V88H_I2C_CONTROLLER_READY_01_20261105_205228_650336/`、`runs/BBX_V88I_OLED_DISPLAY_OFF_COMMAND_PROBE_02_20261105_205818_795804/`。本次只读审阅，没有进行实物测试或寄存器写入。
