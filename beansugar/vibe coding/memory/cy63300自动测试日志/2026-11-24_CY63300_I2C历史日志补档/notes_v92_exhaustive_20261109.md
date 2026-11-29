# V92 后续穷举调查笔记

## 已有实物事实
- V92B/D/E/F 目标写入都只尝试 `0x4002180C <- 0x20`；每阶段一次，均未读回 `0x20`。
- V92E/V92F 同一 OpenOCD 会话内延时读回仍为0；V92F 复现 `SBADDRESS0` 后直接写 `SBDATA0`。
- V92C 阶段检测到 CPU running，目标写入0次。
- 最近阶段日志/marker保留在 `runs/BBX_V92*` 与 `markers/BBX_V92*`。

## 旧成功流程已知细节
- V4.4 `clock_on`：关闭时读取 `PERI_RST`、`PERI_CLKEN` 与 `MODULE_CTRL`；配置 SBCS write mode；地址后紧接数据；sleep 100 ms；在同会话读 `PERI_CLKEN` 两次、`PERI_RST` 与 `MODULE_CTRL`。结果 0x20。
- V7.8：关闭时读 `PERI_RST`、`PERI_CLKEN` 两次，并额外读 gated `MODULE_CTRL`；地址后紧接数据；同会话独立读回两次。结果 0x20。
- V92F：读取 `PERI_RST/CLKEN` 各三次，没读 `MODULE_CTRL`；其余写请求顺序与 V7.8 对齐；同会话读回仍0。
- V44/V78 的 `MODULE_CTRL` clock-off 读是可见流程差异，但设计说明不保证 clock-off 下读数有效，也没有证据说明它是时钟 gate 写入的前置条件。
- 探针 serial 和 TAP IDCODE相同不能证明历史和当前是同一物理芯片。misa历史值：V44=`0x4C80480A`，V78=`0xCC80680A`，V92=`0x4C80680A`，该差异尚未解释。

## 资料锚点
- RISC-V 数字设计说明：SYSCTRL AHB3、I²C APB5；`PERI_CLKEN[5]` 为 I²C clock enable。
- ARM `I2C_MasterInit()` 通过 CPU 调 `PeriCLK_Cmd(I2C_PCLK, ENABLE)` 后配置分频/MCTR/HOLD/FIFO/MODE；源代码流程不解释 halted-hart SBA 下 SYSCTRL 写入失败。
- V5.2 参考 RTL是模型快照，不是流片版；SBCS/DMI clean 不代表 ASIC AHB 接受了写。

## 实验取舍
- 值得评估的最小流程差异：旧流程会在 clock-off 读 `MODULE_CTRL`。此读不应作为配置依赖；只有评估副作用、限制时间/停止条件后，才决定是否复现。
- 更高价值的非穷举数据：样片物理身份/NVR只读信息、厂家对 SBA→AHB3 的流片实现说明、已验证的芯片侧 CPU-store 路径。
- 不再追加任意 CLK_DIV/FIFO/I2C_EN 地址写入；时钟 gate 未读回成功前它们不能定位当前失败层。

## V92G 实测更新（14:52）
- 单变量复现旧成功流程：在确认 `PERI_CLKEN=0`、`PERI_RST=0` 后，先读取一次 clock-off `MODULE_CTRL (0x40002800)`，原始值为 `0x00000000`（只记录，不作有效控制状态依据），再执行单次 `0x4002180C <- 0x20`。
- 同会话延时读回 `PERI_CLKEN=0x20`、`PERI_RST=0`、`SBCS=0x20040404`；阶段 `BBX_V92G_MODULE_CLOCKOFF_READ_GATE_01`，唯一目标 MMIO 写入 1 次。
- 日志：`runs/BBX_V92G_MODULE_CLOCKOFF_READ_GATE_01_20261109_145249_706766/combined.log`，SHA256 `2FAB5BAEA5833181CB90002D91D04D49EA78EC86B19E78E151AFFF77F01B473A`。
- 这使“当前 SYSCTRL 时钟写完全不可用”不再成立。旧流程多出来的 clock-off APB 读取或其引入的时序/总线效应是候选解释；单次成功并不足以证明因果，也可能有状态/间歇性影响。

## V92H 实测更新（14:54）
- 新会话只读确认：IDCODE/探针匹配、CPU 一次 halt 后 DMSTATUS=`0x00430382`、SBCS clean；CLKEN=`0x20`、RST=`0`。
- I²C 只读基线：MODULE_CTRL=`0x02`（I2C_EN=0）；FIFO_STA=`0x05`（空）；CLK_DIV0=`0x20`、DIV1=`0x30`；MODE=`1`、ADDR=`0x133`、I2CM_CTRL/MCTR=`0`、HOLD=`5`、STA=`0`、RAW=`0`。目标写入计数0。
- 日志：`runs/BBX_V92H_I2C_ENABLED_CLOCK_BASELINE_READ_01_20261109_145446_934676/combined.log`，SHA256 `97F68E5C2ADF6F66AAA62175F89F642303D587773B46A141922D6DC55EE39796`。
- 结果表明控制器处于关闭、无 FIFO 数据、无活动事务的干净基线，可安全继续 GPIO 时钟和 Pad8/9 配置。

## V92I/J/K 与 V93 实测更新（15:02–15:12）

- V92I：`PERI_CLKEN=0x21`，GPIO 时钟开启；写入1次，未动 I²C 控制寄存器。
- V92J：Pad8/PB2、Pad9/PB3 配成 AF3 开漏/上拉/释放；GPIOB IDR=`0x2C`，SCL/SDA 均读高；限定写入5次，状态通过。
- V92K：按 ARM MasterInit 先设 DIV0/DIV1=`0x3E7`、TX/RX FIFO enable、7-bit OLED 地址=`0x3C`，I2C_EN 最后置位。最终 MODULE_CTRL=`0x0F`、FIFO=`0x05`（空）、STA/RAW=`0`，未写 TX FIFO、未发 START。日志 SHA256 `B040A71ABC5FB112A5BD1A4624A4A882D33A82C18157458014AB84E1B4C8CD1F`。
- V93 RAM canary：36 字节 `load_image` 与 `verify_image` 成功；但 OpenOCD `resume 0x20008000` 报 `Written PC ... does not match read back ...`，邮箱未变化。结论：CPU 从 SRAM 执行未确认；这与此前 CPU-store/Program Buffer 未确认相互印证，当前必须先解决 DPC/PC 写入路径。
- V93.03 覆盖前快照的 code 区9个 word、mailbox 2个 word均逐字恢复。MMIO 写0、Flash/NVR写0。V93.01/02 因解析/运行态门槛在 RAM 变更前中止，均保留日志与独立 marker。
- V93.03 完整报告：`32_V93_RAM_EXEC_CANARY_RESULT_20261109.md`。

## V94 实测更新（15:18）

- 一次 halt 后 DMSTATUS=`0x00430382`；DPC 两次读均为 `0x2C006DD2`，DCSR 两次均为 `0xC0`。
- V93 resume 错误中的 PC readback 与独立 DPC 读数完全吻合，确认 OpenOCD 写 PC 后目标仍保持旧 DPC。
- I²C 仍为 CLKEN=`0x21`、RST=0、MODULE=`0x0F`、FIFO=`0x05`、DIV0/1=`0x3E7`、ADDR=`0x3C`、STA/RAW=0；IDR=`0x2C`，SCL/SDA 高。
- V94 只读，目标 MMIO 写0、Flash/NVR写0；日志 SHA256 `B4182D987AE0F3566FFBC7EEBB6D1D0DB85D1C538FF4E58D7ED89FC0FB5DD05A`。
- 结果报告：`33_V94_POST_RESUME_READONLY_RESULT_20261109.md`。下一步新阶段用抽象 CSR 写临时改 DPC 后恢复原值；成功前不做 CPU resume。

## 更新判断

当前已越过 I²C 时钟、Pad、控制器配置三个阶段；下一阻塞点不是初始化顺序，而是 OpenOCD/芯片的 PC(DPC) 设置与 hart 执行。禁止继续直接 `resume address`。下一步先单独只读读取 DPC/DCSR/DMSTATUS 与 I²C 空闲状态；再单独验证 DPC 抽象写入和恢复，验证通过后才准备 RAM CPU 轮询的第二次执行尝试。

## V95–V97B 新增实测（2026-11-09 15:20–15:31）
- V95 DPC 候选写 `0x20008000` 后读回仍为 `0x2C006DD2`；写回原 DPC 后读回一致，ABSTRACTCS clean。当前不能依靠 DPC 路径从 SRAM 执行。
- 参考 `D:\project\tools\tinyriscv-master\rtl\debug\jtag_dm.v`（SHA256 `F918FD2BF8BD700DC001894951048CFC2D1D2549B5B010D0AD953229E4A3F543`）对 DPC 写命令置 `dm_reset_req`、清 halt 请求、更新 running 状态，而不是写 PC。该 RTL 不是已确认流片实现。
- V96 独立只读：CPU 一次 halt 成功，DPC/DCSR 稳定；控制器/MCTR=0、FIFO 空、WORK=0、Pad8/9 配置与高电平正确。
- V97-01 Tcl 解析错误，无目标写入；失败 marker/log 保留。
- V97B 执行 ARM 样例的超时退出关键步骤：写 TX FIFO `0x00` 一次，40 轮 `TX_NUM=1/STA=1/RAW=0/DATA_seen=0`；写 STOP `MCTR=2` 一次并读回，后续 40 轮仍无变化。SBCS=`0x20040404`，DMSTATUS=`0x00430382`，目标写入2次。SHA256 `1BB5B6BCE03443ABFCC4C902B8E4142EC976515510AB25E21228D1272C6A5671`。
- 当前控制器停在 FIFO 非空/WORK=1，MCTR STOP 位=1；不再写 FIFO/STOP/复位。待完整断电重插后只读确认空闲，再以安全探头连接测 Pad8/SCL 与 Pad9/SDA 的输出波形。
- 详见 `34_V95_V97B_DPC_AND_FIFO_STOP_RESULT_20261109.md`。
