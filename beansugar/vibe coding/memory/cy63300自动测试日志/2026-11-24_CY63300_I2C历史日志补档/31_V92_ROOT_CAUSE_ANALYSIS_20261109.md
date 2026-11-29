# CY63300 I²C 时钟写入故障：根因分析与实测更新

日期：2026-11-09（Asia/Shanghai）  
范围：对照数字设计说明、ARM 驱动、参考 RTL，以及 V4.4/V7.8/V92B–V92F 实物日志。  
目标：解释为什么当前阶段无法打开 `PERI_CLKEN[5]`，并判定是否由 SBA 时序或 I²C 初始化流程造成。

## 结论

**V92G 已在真实芯片上成功打开 I²C 外设时钟，V92H 读回确认当前基线。**在 V92B、V92D、V92E、V92F 多次读回 0 后，V92G 复现旧成功流程，在时钟关闭时额外读取一次 `MODULE_CTRL (0x40002800)`，随后单次写 `PERI_CLKEN=0x20` 并于同会话读回 0x20。V92H 独立会话确认 `PERI_CLKEN=0x20`、`PERI_RST=0`。因此当前不再阻塞于时钟门控；Pad、OLED 地址和 FIFO/START 尚未验证。

根因仍未被唯一定位。现有证据最支持两类方向：

1. **调试器显示请求完成，但 SBA→互联→SYSCTRL 的目标写入没有生效或未被目标确认。** 当前 SBCS 始终 clean，证明不了 AHB 写事务已被 SYSCTRL 接受。
2. **历史成功和当前失败未能证明发生在同一颗物理芯片、同一启动状态。** DAPLink 序列号和 JTAG IDCODE相同只标识探针/扫描链，不能识别芯片 die；历史 `misa` 读数也不一致，需要向厂家核对芯片身份/NVR与读取方法。

早期失败阶段还排除了两个较具体的解释：

- **写后立即轮询 SBCS 不是唯一原因。** V92E 在 SBDATA0 后完全静等 100 ms，再于同一 OpenOCD 会话读回，值仍为 0。
- **SBADDRESS0 与 SBDATA0 之间插入 SBCS 读取不是唯一原因。** V92F 已复制 V4.4/V7.8 的连续地址→数据 DMI 请求顺序，同会话等待后读回仍为 0。

新增的单变量证据：**V92G 在旧成功流程 clock-off `MODULE_CTRL` 读取之后成功写开时钟。**这使该读取本身、或它带来的事务/时间效应成为当前最强的流程差异线索，但不能仅凭一次 A/B 对照断言因果；也可能是跨阶段状态或间歇性。当前优先完成 OLED 路径，不为证明这条差异而盲目反复切换时钟。

## 资料对应关系

| 证据 | 内容 | 对本次故障的含义 |
|---|---|---|
| 《CY63300 数字设计文档》PDF 第 9、12 页 | SYS_CTL `0x40021800` 在 AHB3；I²C `0x40002800` 在 APB5；框图含 AHB BUS、APB bridge 和 I²C clock gate | 时钟门控写失败位于外设配置之前；APB5/I²C FIFO 尚未成为首要故障点。文档没有给出流片版 SBA 接线或 AHB/APB 桥握手细节。 |
| 同文档 PDF 第 23 页 | `PERI_CLKEN[5] I2c_pclken`：1 开、0 关；bit0 为 GPIO clock | `0x4002180C <- 0x20` 的目标位和掩码有文档依据。 |
| ARM `cj32l01xx_i2c.c` 第 205–223 行 | `I2C_MasterInit()` 调 `PeriCLK_Cmd(I2C_PCLK, ENABLE)`，再写分频、MCTR、HOLD、FIFO、MODE | ARM 流程同样先开 I²C 时钟；它没有显示必须先向 `MODULE_CTRL` 或 FIFO 写特定值才能开 SYSCTRL 时钟。 |
| ARM `IIC_Master.c` 主机流程 | CPU 运行时调用 MasterInit、设置地址、使能控制器并轮询状态 | ARM 示例通过 CPU 对外设寄存器执行正常代码访问；本项目早期是 halted hart 下由 OpenOCD/SBA 访问，写入路径不同。ARM 驱动不能证明当前 SBA 写成功。 |
| TinyRISC-V V5.2 参考 RTL / V5.9 仿真报告 | 参考 Debug Module 的 DMI SUCCESS 路径没有 ASIC 目标写提交反馈；模型能出现请求未 grant/未 commit 而上层仍成功的情况 | 提供一种可能机制；参考 RTL不是流片版 netlist/IP，不能据此宣布芯片内部缺陷。详见 `CY63300_V70_AUDIT/CY63300_V7.0_report.md` 与 `CY63300_AUTO_TEST_V60/snapshots/previous_reports/v59_sba_rib_report.md`。 |

**结论边界：**ARM 代码可以帮助恢复 I²C 控制器初始化/事务流程，但当前失败在开启 I²C 时钟的 SYSCTRL 写入，故复制 ARM 的 FIFO、START、STOP 序列现在不会修复这个前置失败。

## V4.4/V7.8 与本轮的精确差异和实验

### 实物记录

| 阶段 | 写后处理 | 结果 | 证据 |
|---|---|---|---|
| V4.4 clock_on | `SBADDRESS0` 后紧接 `SBDATA0`；等待 100 ms；同会话读 CLKEN 两次 | 两次 `0x20` | `D:\project\RISCV-63300\恢复jtag后\CY63300_V4.4_I2C_CLK_DIV0\out_v44\cy_v44_clock_on.log` |
| V7.8 | `SBADDRESS0` 后紧接 `SBDATA0`；随后独立读回两次 | 两次 `0x20` | `runs/BBX_V78_V44_ORDER_CLOCK_01_20261105_122449_840722/openocd.combined.log`，SHA256 `BB26B33AE8F2D935FE8619CD0E708AD2FC664E134AD0C3763586FBA03CE9EC79` |
| V92B | 地址后读 SBCS；SBDATA 后立即轮询 SBCS，再等 10 ms、独立读回 | `0` | `30_V92B_CLOCK_ENABLE_RESULT_20261109.md` |
| V92C | 发现 CPU running；按本阶段门槛停止 | **目标写 0 次** | `runs/BBX_V92C_CLOCK_WRITE_DELAYED_VERIFY_01_20261109_143257_483396/`；marker 保留 |
| V92D | halt；地址后读 SBCS；SBDATA 后不发 DMI 命令、静等 100 ms；关闭会话再独立读回 | 独立读回 0；新会话初始又是 running | 写会话 SHA256 `F7BF99233128118B6F4A0C209D4DECC9EEE52986BD9115DA3BDF3489E03F5095`；只读验证 SHA256 `2F885FAC1A1CE92FA1351EC769D103385DB508186BD24C8FA8A6646201A02882` |
| V92E | halt；地址后读 SBCS；SBDATA 后不发 DMI 命令、静等 100 ms；同会话读回 | `PERI_CLKEN=0`、`PERI_RST=0`、SBCS=`0x20040404` | `runs/BBX_V92E_CLOCK_WRITE_SAME_SESSION_01_20261109_143904_635368/combined.log`，SHA256 `BB34BC9B212DB55CE6D9D6AE78BB5640350472952F6877D347B667A6094C3D32` |
| V92F | 复制 V4.4/V7.8：SBDATA0 是 SBADDRESS0 后的下一条 DMI 请求；再静等 100 ms、同会话读回 | `PERI_CLKEN=0`、`PERI_RST=0`、SBCS=`0x20040404` | `runs/BBX_V92F_CLOCK_WRITE_CONTIGUOUS_01_20261109_144101_927125/combined.log`，SHA256 `B76023F4F0A963D26D7719961BE741CDC18E3CBD0EBD87F643ACC66D33446351` |
| V92G | 旧流程 clock-off 读取 `MODULE_CTRL` 后执行同一单次时钟写入 | 读回 CLKEN=`0x20`、RST=0、SBCS clean | `runs/BBX_V92G_MODULE_CLOCKOFF_READ_GATE_01_20261109_145249_706766/combined.log`，SHA256 `2FAB5BAEA5833181CB90002D91D04D49EA78EC86B19E78E151AFFF77F01B473A` |
| V92H | 独立只读会话检查 I²C 基线 | CLKEN=`0x20`、RST=0、MODULE=`0x02`、FIFO=`0x05`、DIV0=`0x20`、DIV1=`0x30`、STA/RAW=0；目标写0次 | `runs/BBX_V92H_I2C_ENABLED_CLOCK_BASELINE_READ_01_20261109_145446_934676/combined.log`，SHA256 `97F68E5C2ADF6F66AAA62175F89F642303D587773B46A141922D6DC55EE39796` |

V92D、V92E、V92F、V92G 每阶段都只尝试一次 `0x4002180C <- 0x20`；写前 CLKEN=0、RST=0，CPU halted，DMSTATUS=`0x00430382`，SBCS=`0x20040404`。无复位、resume、Flash/NVR、I²C_EN 或 FIFO 目标写。

### 当前剩余的差异

- V4.4/V7.8 与 V92F 的主要可见写流程一致但 V92F 读回0；V92G 只多出一次 clock-off `MODULE_CTRL` 读，随后读回0x20。此为强流程线索，不是已证实的规范必要条件。时钟关闭下的 I²C 内部值不能作为控制器有效状态。
- V4.4 `misa=0x4C80480A`，V7.8 `misa=0xCC80680A`，V92A/B/D/E/F 为 `0x4C80680A`。读数差异未解释；IDCODE及DAPLink序列号一致并不足以证明物理 die 一致，也不能单凭 `misa` 断定换片或硬件故障。
- V4.4/V7.8 的日志未记录可独立核验的目标芯片唯一序号/批次/NVR 快照。此前 V7.7 的 SRAM SBA 与 Program Buffer CPU-store 对照也没有得到有效写入可见性证据，不能用来确定故障只在 SYSCTRL。

## 根因排序

| 优先级 | 候选根因 | 当前证据 | 还缺什么 |
|---:|---|---|---|
| 1 | SBA 请求未在 AHB3/SYSCTRL 端形成有效写提交，或目标访问被静默拒绝 | 多次 DMI/SBCS clean，但当前目标同会话仍为0；参考 RTL存在“响应成功而未提交”的可能结构 | 流片版 SBA→互联→AHB 路径的真实 `grant/ready/error/write-enable` 或厂家写入诊断工具；安全的另一条已验证写入路径对照 |
| 2 | 当前芯片与历史成功样片/配置状态不同，包括实体 die/批次或 NVR/启动配置差异 | 历史目标未被唯一标识；misa历史值不同；用户历史上曾更换点胶芯片 | 芯片实物标识/批次绑定、全片 NVR 只读 dump 与已知良品比较、供应商确认字段语义 |
| 3 | SYSCTRL 寄存器访问权限/写保护/复位域条件与文档之外的实现差异 | 设计说明标为 RW，但真实芯片写失败；PERI_RST读为0 | 流片版寄存器说明、芯片保护状态和写响应/错误观察 |
| 4 | I²C APB5 桥或 I²C IP 配置顺序错误 | 当前失败发生在 SYSCTRL AHB3，且 CLK_DIV/FIFO/I2C_EN 未被访问 | 只有 SYSCTRL时钟门控先写成功后，才有资格验证 APB5/I²C 专属问题 |

## 下一步建议

1. **先把样片身份钉牢。** 将 V4.4/V7.8 成功日志对应的板卡/绿色载板/点胶芯片，与 V92 现用芯片逐一记录；向旗捷索取芯片版本、批次、NVR读出/校验程序和“时钟门控写被拒绝”是否存在保护条件。
2. **向芯片方要端到端诊断证据。** 最需要的是流片版 JTAG-DM/SBA 写请求到 AHB3 SYSCTRL 的接受/错误反馈，以及 SYSCTRL `PERI_CLKEN[5]` 更新使能条件。SBCS clean 不是这类证据。
3. **不要继续盲写 I²C 寄存器。** 当前最短判别路线是用芯片方认可的 CPU 执行方式，从可证明安全的 RAM 启动一段极小程序，对同一 `PERI_CLKEN` 做一次 CPU store 并把结果写入已审计的 SRAM 邮箱；但是此前 Abstract/Program Buffer 试验没有证明指令真的执行，必须先找到经过验证的 RAM 加载/运行途径。若无法确认该途径，停在这里比再试寄存器更有信息价值。
4. **时钟门控已经确认开启。** V92H 显示控制器关闭、FIFO 空、STA/RAW=0、DIV0/1 仍是文档默认值；可先打开 GPIO 时钟并读回 Pad8/9，再按 ARM 顺序核对 `CLK_DIV0/1 → MCTR/HOLD → FIFO enable → MODE → ADDR → I2C_EN → FIFO/START/STOP`。OLED ACK 和真实 I²C 事务仍未验证。

## 历史 V92H 实物状态（已被后续阶段覆盖）

- 最近阶段：`BBX_V92H_I2C_ENABLED_CLOCK_BASELINE_READ_01`，只读、目标写0次。
- 当前：CLKEN=`0x20`、RST=`0`、MODULE_CTRL=`0x02`（I2C_EN=0）、FIFO=`0x05`（空）、DIV0=`0x20`、DIV1=`0x30`、MODE=`1`、ADDR=`0x133`、I2CM_CTRL=`0`、HOLD=`5`、STA/RAW=`0`。
- V92G 唯一目标写 `0x4002180C <- 0x20`，同会话读回成功；V92G 原始日志 SHA256 `2FAB5BAEA5833181CB90002D91D04D49EA78EC86B19E78E151AFFF77F01B473A`。
- 目前未写分频/FIFO/I2C_EN，也未向 OLED 发送字节；真实 I²C 波形与 ACK 仍未验证。历史 V92B–F 日志与 marker 均保留。

## V95–V97B 后续证据更新（2026-11-09）

- V95 抽象写 DPC 候选地址 `0x20008000` 后回读仍是原值 `0x2C006DD2`；将原值写回后读回一致。DPC/PC 执行路径暂不可用，不能用 SRAM CPU 轮询程序替代 JTAG/SBA 事务。参考 RTL 的 DPC 写命令会请求 CPU reset，但这不等于真实流片实现已证实。
- V96 确认 V95 后控制器空闲：`MODULE_CTRL=0x0F`、FIFO=`0x05`、STA/RAW=0，Pad8/9 静态高。
- V97B 按 ARM `I2C_Master_SendByte` 的关键超时路径执行：TX FIFO 写入一个 `0x00`，40 次轮询仍 `TX_NUM=1/WORK=1/DATA_seen=0`；发出一次 `MCTR=0x02` STOP 并读回成功，后续 40 次仍完全相同。SBCS clean；这不是 FIFO/MCTR 目标寄存器写入完全不可见，但也未证明 START/时钟/ACK 已到引脚。
- 当前芯片因此处于 FIFO 非空/WORK=1；不要继续写 FIFO、STOP 或软件复位。整板掉电重插后只读确认状态，再用示波器判断 Pad8/SCL 是否产生时钟、Pad9/SDA 是否有 START/ACK。详情见 `34_V95_V97B_DPC_AND_FIFO_STOP_RESULT_20261109.md`。

