# V92 后续穷举根因定位计划

## 目标
找出历史 `PERI_CLKEN[5]` 写入成功、当前写入读回为0的可重复差异，并以最低风险证据定位到执行流程、芯片状态或 SBA/AHB 写提交路径。

## 阶段
- [x] 汇总 V4.4/V7.8 与 V92B–V92F 实物证据，排除立即 SBCS 轮询、跨会话读回、SBADDRESS/SBDATA 间隙作为充分解释。
- [x] 对照旧流程并评估 clock-off `MODULE_CTRL` 读的风险；用新阶段复现实验，V92G 单次写入读回成功。
- [x] 新会话只读确认时钟门控与 I²C 寄存器基线，V92H 通过且目标写入为 0。
- [x] 按 GPIO/I²C 安全条件推进：GPIO 时钟、Pad8/9 AF3/开漏/上拉和空闲电平已逐阶段读回。
- [x] 打开 GPIO 时钟、配置 Pad8/9 并确认空闲高电平；按 ARM 顺序设置分频、FIFO、地址与 I2C_EN，当前控制器已 ready、FIFO 空。
- [x] 验证 Debug CSR 的 DPC 写入和恢复可逆性：原值恢复通过，但候选 DPC 写不可见；因此 SRAM CPU 执行仍阻塞。
- [ ] 建立 CPU 轮询发送路径，再运行最小 OLED ACK/字节测试，最后实现 Hello。

## 关键问题
1. V4.4/V7.8 相比 V92F 还剩哪些真实流程差异？
2. 是否存在已验证的芯片侧/CPU store 路径，能与 SBA 做有效对照？
3. 当前芯片是否可能与历史成功样片不同，或者存在 NVR/保护状态差异？

## 决策
- 只改变一个流程变量，不试写其他地址或数值。
- SYSCTRL/AHB3 的门控写未验证前，不写 I²C/APB5/FIFO/I2C_EN。
- 目标写入每个新阶段最多一次；不自动重试、恢复、复位、resume、Flash/NVR或断电。
- 读数和命令返回不能代替目标寄存器提交证据；引用流片 RTL 之前核实来源。

## 错误与更正
- V92E 的首版结果解析未正确处理 OpenOCD 输出的 CRLF，导致 `result.json` 漏记实际写请求。已从未修改的原始日志重新解析，修正结果 JSON；日志本体未修改。

## 状态
**当前状态（V97B）：**V92G 时钟开启、V92J Pad8/9 配置、V92K 控制器配置均曾读回成功。V93 RAM 执行因 DPC/PC 设值不生效而未运行；V95 可逆 DPC 写读测试也未见候选值，原值恢复通过。V96 确认空闲基线后，V97B 入队一个控制字节并按 ARM 超时路径写一次 STOP，FIFO 仍为 1、WORK 仍为 1、DATA 未见。当前控制器有挂起字节，禁止追加 I²C 写入；需整板断电重插后先做只读恢复确认，再连接示波器看 Pad8/SCL、Pad9/SDA 波形。详见 `34_V95_V97B_DPC_AND_FIFO_STOP_RESULT_20261109.md`。

## V95–V97B 状态更新（2026-11-09）
- [x] V95 可逆 DPC 写/恢复：DPC 候选值不可见，原值恢复读回通过；CPU SRAM 执行路径仍阻塞。
- [x] V96 DPC 与 I²C 状态独立只读确认。
- [x] V97B 按 ARM 发送等待/超时 STOP 处理做单字节有限测试：FIFO未出队，DATA未出现，STOP 后 WORK 仍为1。
- [ ] 当前禁止继续 I²C 写入。需完整断电重插后用只读阶段确认 FIFO/WORK 清空；后续最有判别力的测试是安全连接示波器，观察 Pad8/SCL、Pad9/SDA 是否输出 START/时钟/ACK。
- [ ] 不再尝试 DPC/PC SRAM resume，除非芯片厂家确认真实 Debug Module 写PC/复位语义或提供可验证替代执行方式。

**当前硬件状态（V97B 后）：** CLKEN=`0x21`、RST=0、MODULE=`0x0F`；TX FIFO 中残留一个 `0x00`，`FIFO_STA=0x104`、`I2C_STA=1`、`RAW=0`、`MCTR=2`。阶段日志 SHA256 `1BB5B6BCE03443ABFCC4C902B8E4142EC976515510AB25E21228D1272C6A5671`。没有 OLED ACK、波形或 Hello 的证据。

## V99 实测更新（2026-11-09）
- 重插后按 V92G/I/J/K 已验证序列重建 CLKEN=`0x21`、Pad8/9 与 ARM 顺序控制器状态，所有配置阶段通过。
- V99E 单字节 `0x00` + 一次 STOP 再次停在 TX_NUM=1/WORK=1/DATA_seen=0；原始报告见 `35_V99_SCOPE_ONE_BYTE_RESULT_20261109.md`。
- 当前需先保存示波器画面，再断电重插并做只读清状态确认；无新的 I²C 写入，直到捕获结果和基线状态被核对。



