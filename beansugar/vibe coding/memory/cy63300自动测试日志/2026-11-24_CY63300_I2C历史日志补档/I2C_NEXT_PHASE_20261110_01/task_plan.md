# Task Plan: CY63300 I²C / OLED minimal transaction

## Goal
依据 ARM 样例、测试人员记录、设计手册、可用 RTL 和 OLED 资料，建立证据化流程，在安全门控下尝试最小 I²C 事务并推进 OLED 显示。

## Phases
- [ ] 1. 资料审计：ARM I2CTest、ARM FIFO 卡点记录、数字设计手册、可用 RTL、OLED 模块资料及 STM32 源码。
- [ ] 2. 重建最小初始化与发送序列，区分规范、ARM 实际流程、RTL 行为模型、实物证据。
- [ ] 3. 离线自动化/仿真：验证序列、状态机、异常停止条件；记录现有 RTL 无法覆盖的真实 IP 部分。
- [ ] 4. 重插后独立只读实物快照：探针/TAP、hart、安全总线状态、时钟复位、I²C/FIFO/GPIO。
- [ ] 5. 依据干净基线执行最小、分阶段实物事务；每笔写入前后核验并在异常时停止。
- [ ] 6. 汇总日志、状态、证据边界、OLED 是否点亮和下一步。

## Safety boundaries
- 不做 Flash/NVR、软件复位、自动断电或 CPU 启动入口猜测。
- 先确认新插拔后 CPU 状态及 FIFO。若 FIFO 非空或 WORK 仍置位，不追加事务，转入停止/恢复方案评估。
- 单阶段只执行 allowlist 内操作；异常、超时、读回不一致立即停止，不自动重试。
- 每次目标寄存器写入都记录前值、唯一地址/值、提交状态和独立读回；读回不等于总线 ACK。
- 只有示波器/从机状态证据才能证明 START/地址/ACK/DATA/STOP；寄存器和 RTL 不能代替实物通信证据。

## Key questions
1. ARM I2CTest 的寄存器顺序与数据编码是什么？测试人员记录的 FIFO 卡点发生在哪个状态？
2. 当前可用 RTL 是否包含真实 I²C IP，还是只有行为模型？
3. SSD1306 模块的供电、地址、总线频率及初始化字节是什么？
4. 新插拔后 FIFO/WORK 是否清零，当前 CPU 是否 halted？
5. 能否以调试器 MMIO 写直接触发一次事务，且结果可无歧义观测？

## Status
**Phase 1 pending** — 已获得本轮重插许可；先查资料与离线流程，再做硬件只读门槛检查。

## V120 update (2026-11-10)
- OLED command probe stalled with TX_NUM=1 / WORK=1 / DATA=0; MCTR STOP did not clear it.
- V120 sent one I2C soft reset pulse (PERI_RST[5]); 0x20 was visible after assert and remained 0x20 after the single release write.
- No V120 FIFO payload or further configuration was issued. Stage stopped; next action requires user power-cycle and a fresh read-only idle gate.
- ARM single-byte test remains pending; its byte write budget was not consumed.
