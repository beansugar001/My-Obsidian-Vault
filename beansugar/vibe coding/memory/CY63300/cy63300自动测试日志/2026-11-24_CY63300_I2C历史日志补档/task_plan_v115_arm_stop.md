# Task Plan: V115 ARM 卡点对照与下一步测试

## Goal
利用 ARM 联调记录与受控实测，区分 STOP 等待死锁、I2C_EN/ADDR 配置顺序和当前 RISC-V TX FIFO 未消费问题。

## Phases
- [x] 核对 ARM 项目记忆文档中的 I²C 现象、修正和成功证据。
- [x] 对照 V113/V114 最近实物记录，界定当前已知状态与未知项。
- [x] 形成单字节测试的前置条件、观测项和结果分支。
- [x] 重插后新阶段只读基线：CLKEN=0、RST=0，IDCODE/DMSTATUS/SBCS 正常。
- [x] 恢复 GPIOB/I2C 时钟并确认 Pad8/Pad9 开漏 AF3、释放采样高。
- [x] 对比 ARM 地址先写与 I2C_EN 后开顺序；发现 ADDR=0x3C 先于 I2C_EN 时 bit0 未置位。
- [x] 用 enable-before-address 顺序置位 I2C_EN，再写 OLED 地址并验证保持空闲。
- [x] 只写一个 TX FIFO 字节并记录状态；FIFO 仍有 1 字、WORK=1、DATA=0、RAW=0。
- [ ] 评估并实现可信 CPU-store 对照；先离线确认编译器、链接地址、Flash 备份及非全片擦除编程路径。
- [ ] CPU-store 对照后，根据邮箱状态决定是否进入下一笔 OLED 事务；保持单次写和失败停止。

## Decisions
- ARM 记录的关键修正仅在 TX_NUM=0 且曾观察到 I2CM_DATA=1 后触发 STOP。
- RISC-V 最近快照为 TX_NUM=1, WORK=1, DATA=0，不能把 ARM 的 STOP 等待死锁直接当作当前根因。
- 已证实 ARM `ADDR -> I2C_EN` 顺序在本次实物上未置起 bit0；`临时 ADDR -> I2C_EN -> OLED ADDR` 顺序能使 bit0 置起。
- 顺序修正后 FIFO 仍未消费，故不能把 I2C_EN 顺序当作完整根因。
- 不做无依据的地址、分频或控制位随机穷举；每轮单变量，保留原始日志。

## Status
V115A–V115F 已执行并归档。当前芯片停在 I2C_EN=1、ADDR=0x3C、TX_NUM=1、WORK=1、DATA=0、RAW=0；未发 STOP。本轮没有 Flash、复位、resume 或示波器测量。报告：`reports_current/V115_REPLUG_ARM_ORDER_FINDINGS_20261110.md`。下一步优先准备 CPU-store 对照，避免再把 SBA 写入当作 CPU 运行的等价替代。
