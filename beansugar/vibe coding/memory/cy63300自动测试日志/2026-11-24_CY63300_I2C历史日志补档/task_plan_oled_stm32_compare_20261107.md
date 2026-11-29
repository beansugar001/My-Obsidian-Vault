# Task Plan: STM32 OLED 驱动对照与 CY63300 下一步执行

## Goal
从 `D:\project\stm32\4-1oled` 还原 OLED 初始化/发送配置，对照 CY63300 现有 I²C 配置和实测证据，形成可执行计划并实施当前风险可控的下一步。

## Phases
- [x] Phase 1: 盘点 STM32 源码、工程配置、OLED 模块资料和当前 CY63300 状态。
- [x] Phase 2: 逐项对比总线、地址、时序、GPIO、初始化序列与错误处理，标注证据等级。
- [x] Phase 3: 写出风险分级测试计划和成功/失败判据。
- [x] Phase 4: 执行计划中无需仪器、低风险且可恢复的 GPIO 偏置判别；保存原始日志。
- [x] Phase 5: 更新项目索引/笔记并交付结论。
- [x] Phase 6: 实际发送 STM32 兼容 GPIO 初始化帧并记录 ACK 结果；失败后只执行一次 GPIO 空闲态恢复。

## Key Questions
1. STM32 工程实际使用的 I²C 外设、时钟、引脚、速率、地址和 OLED 命令序列是什么？
2. CY63300 当前实现与 STM32 相比缺少或尚未验证哪些条件？
3. 哪些可用纯软件检查完成，哪些必须依赖示波器/万用表或已知正常从机？

## Decisions Made
- 先审计源文件与既有日志，不重复已完成的地址探测。
- 实物操作只做能提供新判别信息、限制写入预算、并有明确定义恢复的步骤。

## Errors Encountered
- V91 兼容初始化帧 26/26 ACK 采样为 NACK，且测试结束时 GPIO 清理读回未回到总线空闲；保留原始失败日志，没有自动重发。
- 独立 V91 GPIO 空闲恢复阶段只写一次 `GPIOB_ODR=0xC`，等待 20 ms 后 ODR/DIR/IDR 均证实两线释放高；恢复日志已保存。
- 恢复脚本初次离线审计发现固定哈希未登记、离线回归仍期望 V91 阶段未消费。补齐后 34/34 回归通过，两个阶段 marker 均保留。

## Status
**Source comparison and authorized software-side execution complete.** V91 sent the STM32 initialization stream but saw NACK for all 26 ACK samples, including address `0x78`. A separate recovery stage restored both lines high and verified GPIO state. Do not repeat the initialization stream. Next gate is determining why the address phase is not ACKed; use a short discriminating test or evaluate CPU-executed SRAM bit-banging after a safety audit.
