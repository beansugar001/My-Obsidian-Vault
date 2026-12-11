# V8.6K/L 控制器停在传输中的定位与恢复判断

日期：2026-11-05（Asia/Shanghai）  
范围：解释 V8.6K OLED 命令帧后 `I2CM_WORK=1`、TX FIFO 非空的状态；V8.6L 只读复核 STOP 请求后的状态。本文不执行恢复写入。

## 结论

**已定位到“控制器内部事务状态未结束”，但仅凭当前日志无法把根因进一步唯一归到 START 生成、地址阶段、SCL/SDA 反馈或硅片控制器状态机。** 最直接的观测是：写入 FIFO 后 TX 计数从空变为非空并减少一字；控制器报告 WORK=1、DATA=0；60 次有限轮询未变化。只发一次 STOP 后，独立只读快照仍为 FIFO 计数 1、WORK=1、DATA=0、RAW=0，且 MCTR 的 STOP 请求位仍为 1。没有示波器/逻辑分析仪波形，所以不能说地址或数据字节已经实际出现在引脚上。

**建议的状态恢复方式：对目标板做一次完整断电再上电；不要再写 FIFO、重复 STOP 或尝试软件复位。** 这是清除当前挂起控制器状态的低复杂度路径。此前 V8.6 软件复位断言后解除复位未成功，故不建议把同一复位序列当作恢复手段。断电重上电只能恢复干净状态，不能修复/证明事务根因；上电后先做只读基线，必须看到 FIFO 空、WORK=0、RST=0，再决定后续事务。不要在基线不干净时重发 OLED 数据。

## 硅片直接观测

### V8.6K：一次 OLED `Display OFF` 帧

- 前置读回：`PERI_CLKEN=0x21`、`PERI_RST=0`、`MODULE_CTRL=0x0F`、初始 `FIFO_STA=0x05`（空）、`DIV0=0x20`、`DIV1=0x30`、`MODE=1`、`MCTR=0`、`HOLD=5`、`ADDR=0x3C`、`STA=0`、`RAW=0`。Pad8/9 为 AF3、开漏、内部上拉、释放；GPIO 输入读数为高。
- 事务写入：FIFO `0x00`（控制字）、FIFO `0xAE`（Display OFF）、MCTR `0x02`（请求 STOP），共 **3 次目标 MMIO 写**。无 reset/resume/Flash/NVR 操作。
- 日志：`FIFO_STA=0x104`、`I2C_STA=0x01`、`RAW_INTR_STA=0` 在 60 次状态轮询中保持不变。`FIFO_STA[11:8]=1` 表示仍有 1 字待发；`I2CM_STA[0]=1` 表示 master active，`[1]=0` 表示手册定义的数据收发阶段标志为 0。无 NACK、仲裁、地址错误或 STOP 原始状态位被观察到。
- 这只能说明控制器接受了 MMIO FIFO 写，并在状态计数上留下一个字节；计数减少可能表示控制器从 TX FIFO 取走一个字节，但**不证明** START、地址、ACK 或数据在物理引脚上发生。
- 原始日志：[`openocd.combined.log`](runs/BBX_V86K_OLED_DISPLAY_OFF_01_20261105_191522_588550/openocd.combined.log)，SHA256 `D1C30671F162C8E391424B134C4768BB3781DAB5992439753629CADF9CA43349`。

### V8.6L：STOP 后独立只读快照

- JTAG/IDCODE 正常：`0x1E200A6F`；Hart halted；DMSTATUS `0x00430382`；SBCS `0x20040404`。仅发送一次 halt 请求；**目标 MMIO 写 0 次**。
- 读回：CLKEN=`0x21`、RST=`0`、MODULE=`0x0F`、FIFO=`0x104`、DIV0/1=`0x20/0x30`、MODE=`1`、ADDR=`0x3C`、MCTR=`0x02`、HOLD=`5`、STA=`0x01`、RAW=`0`、GPIOB_IDR=`0x2C`。
- 因此 STOP 请求没有让控制器进入可确认的 idle：FIFO 仍有 1 字、WORK 仍置位、STOP 状态事件未出现；I²C 引脚输入采样仍为高。GPIO 数字采样为高不能证明总线上从未有过脉冲。
- 原始日志：[`openocd.combined.log`](runs/BBX_V86L_POST_V86K_STOP_READONLY_01_20261105_192314_474839/openocd.combined.log)，SHA256 `1801188F0693394C6B580B42CF126655EC0E9F4B2D9EC4AD3A67957650B06E29`。

## 与参考资料交叉核对

| 证据 | 发现 | 对定位的意义 |
|---|---|---|
| 数字设计说明 `manual_extracts.md` §4.19.4、§4.19.9、§4.19.14 | FIFO_STA 的 TX_NUM 是 FIFO 中字数；MCTR.STOP=0 时 FIFO 空会保持 SCL 低，STOP=1 时 FIFO 空后结束传输并生成 STOP；I2CM_DATA=1 才表示正在发送/接收数据，I2CM_WORK=1 表示 master active。 | 当前 `WORK=1/DATA=0` 指向“活动但未处在数据收发状态”；STOP 的定义依赖 FIFO 变空，所以 FIFO 仍有一字时仅设置 STOP 不保证它能被排空。手册没有足够细节说明 START 如何触发、SCL/SDA feedback delay 如何配置。 |
| ARM 驱动 `D:\project\63300\CY63300_测试样例\Device_lib\src\cj32l01xx_i2c.c`，SHA256 `CC40138708B32C56F161005912AD198D7A3C567255C3FC61FB215EC845FFA803` | `I2C_MasterInit()` 205–223 行设置 DIV、MCTR、HOLD、FIFO enable、MODE；`I2C_WrData()` 337–344 行可连续写多个 FIFO 字；`I2C_GenerateStop()` 397–404 行仅置 STOP 位，等待 STOP 的代码被注释。 | 两字节 FIFO 写法不是明显违反 ARM 参考流程；ARM 代码也没有证明流片版硬件一定相同。STOP 后继续等待/清标志的参考代码并不完整。 |
| ARM 轮询样例 `D:\project\63300\CY63300_测试样例\IIC_Master.c`，SHA256 `50704B5EBF0D9573F8EED23566AE5235B500EFB195C0C19D72E7813F165BD4E7` | `I2C_Master_Init()` 200–273 行先 GPIO、MasterInit、ADDR、I2C_Cmd(ENABLE)；`I2C_Master_SendByte()` 298 行起清 STOP/中断、单字节入 FIFO、轮询状态、再请求 STOP。 | 建议的最小事务应按单字节轮询样例验证状态迁移；但当前不能在挂起状态继续写。ARM 参考只能帮助设计下一次事务，不能解释真实芯片内部停在哪根线。 |
| 可用 RTL | 项目中只有行为级 I²C/SBA 模型，没有真实流片 I²C IP RTL。 | 不能用模型解释或归因本次硅片故障。 |

## 根因排序（推断，不是定论）

1. **最高优先：事务启动/反馈路径没有按控制器预期推进。** 控制器 active，但 DATA 位未进入数据阶段且 FIFO 未清空；GPIO 采样为空闲高。没有物理波形，无法区分 START 根本未发、只发出部分边沿、反馈采样/时序配置不匹配。
2. **次优先：流片 I²C IP 的 START、地址装载或 HOLD/STOP 语义与现有手册/ARM 驱动理解有差异。** 手册对 START 和反馈延迟细节不充分；MCTR 初值 `0` 来自 ARM 示例，含义是 FIFO 空时保持 SCL 低。当前没有证据证明 `ADDR=0x3C` 被硬件以预期格式采纳。
3. **较低但未排除：外部上拉/电气负载或 Pad 到 OLED 的物理通路问题。** AF/ODR/IDR 寄存器与数字空闲采样符合预期，用户已确认接线和 OLED 可用；但这不等于有带宽的边沿或主从 ACK 证据。
4. **较低：通用 SBA 写入链路失败。** 本阶段 FIFO 计数、MCTR 和前序配置都可读回，与完全未提交不同；SBCS clean 本身仍不是目标事务完成证明。

## 安全恢复决定

1. **现在停止对 I²C MMIO 的所有写入。** 不再补 TX 字节、不再写 STOP、不尝试清 FIFO，也不重复软件复位。当前 STOP 已请求且状态非 idle。
2. **要清除挂起状态，建议完整断电/重上电一次。** 只对目标开发板断电；若目标板通过多个来源供电，应先确认并同时隔离所有目标供电/反向供电路径。不要为了测波形把示波器探头靠近电脑主板，用户已明确认为这种操作容易短接。
3. 重上电后以新的唯一阶段做只读检查：JTAG/IDCODE、CPU halt 状态、SBCS、CLKEN/RST；时钟有效后再读 FIFO/STA/RAW/MCTR。合格基线至少要求 `PERI_RST[5]=0`、FIFO TX_NUM=0、`I2CM_WORK=0`、RAW 状态有记录且无未处理错误。否则停止，不发事务。
4. **恢复状态不等于解决根因。** 在再次尝试 OLED 前，应先取得原厂流片版主机事务/START/地址/STOP/feedback-delay 的明确说明，或采用不需要手持探针靠近电脑的隔离式逻辑分析/安全测试夹具。下一笔仅建议单字节、明确可观察的事务，并需独立风险评估与阶段记录；不在本报告中预先放行写入。

## 当前结论

- “停在传输中”的状态已被独立只读确认：**FIFO 未空、master WORK 未清、DATA 未置位、STOP 未完成、RAW 无报告事件**。
- 能定位到 I²C 控制器事务引擎/物理 pad 交界之后的推进问题；**不能据此确证 OLED NACK、芯片 I²C IP 损坏、具体哪一位配置错误，或线上是否实际出现过 START。**
- 建议先做一次目标板完整断电恢复状态，然后只读验证 idle。不要立即重复 V8.6K 帧。

## 重插后的恢复验证：V8.6M/N

用户完成重新插拔后，V8.6M 只读预检确认 JTAG 正常（IDCODE=`0x1E200A6F`、DMSTATUS=`0x00430382`、SBCS=`0x20040404`），`PERI_CLKEN=0`、`PERI_RST=0`。时钟关闭时脚本按规则跳过 I²C 内部寄存器读取；目标 MMIO 写入 0 次。日志 SHA256：`BB9D43589A501D2F31FBB199E7F4C097D114D56DBCF364BE1D65A2BF356BF224`。

为检查挂起状态是否随掉电清除，V8.6N 在独立新阶段只写一次 `PERI_CLKEN: 0→0x21`（打开 GPIO/I²C 外设时钟），未写 I²C 控制器、FIFO、复位或数据寄存器。之后读回 `PERI_CLKEN=0x21`、`PERI_RST=0`、`MODULE_CTRL=0x02`、`FIFO_STA=0x05`（TX/RX FIFO 空）、`I2C_STA=0`、`RAW_INTR_STA=0`、`MCTR=0`。因此**断电重上电已清除上次挂起的 FIFO/WORK 状态**。V8.6N 结果 `PASS_CLOCKS_ON_I2C_RESET_IDLE`，目标 MMIO 写入 1 次。日志 SHA256：`8E8320D352F62664E59238B9D3A4FE9AF0257357477D3027DEBF6CA5D975F395`。

这证明挂起状态可通过完整掉电清除，但不解释 V8.6K 为什么卡住，也没有证明 I²C 事务恢复正常。当前 Pad 配置也已回到 GPIO 默认态（AFR1=0、OSOD=0、PUPD=0），控制器与 FIFO 未使能；下一步若继续，先按已验证值重新配置 Pad/控制器，再采用 ARM 轮询样例的**单字节逐步观察**方式，而不是重放 V8.6K 的双字节批量帧。发生 FIFO 不排空或 WORK 不清，立即停止；不要追加 FIFO 数据或重复 STOP。该单字节试验仍需独立阶段记录，不能由本次恢复验证自动执行。

- V8.6M 原始日志：`runs/BBX_V86M_POST_POWER_CYCLE_IDLE_READONLY_01_20261105_193417_511189/openocd.combined.log`
- V8.6N 原始日志：`runs/BBX_V86N_POST_POWER_CYCLE_ENABLE_CLOCKS_READ_STATUS_01_20261105_193830_764513/openocd.combined.log`
