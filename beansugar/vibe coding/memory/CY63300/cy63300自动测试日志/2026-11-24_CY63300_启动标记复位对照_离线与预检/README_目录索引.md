# 2026-11-24 CY63300 启动标记复位对照 —— 离线与预检目录索引

当前状态：离线仿真 4/4 通过，实物只读预检通过，等待确认 H2-3 的外部接线。未擦写样片 Flash。

| 文件或目录 | 内容 |
| --- | --- |
| [镜像清单](offline_build/manifest.json) | 368 字节诊断程序、512 字节候选页 SHA-256、执行锚点和仿真状态 |
| [仿真日志](offline_build/simulation.log) | 冷启动、暂停和继续、外部复位、参考核调试复位仿真 |
| [反汇编](offline_build/board.disasm.log) | 两个 CPU 执行地址锚点、开漏 GPIO 标记和终点循环 |
| [当前 V2C 读回](board_preflight/preflight_flash/result.json) | 独立读回完整 64 KiB，与获验 V2C 基线一致 |
| [V2C 运行基线](board_preflight/preflight_baseline.json) | 正常调用与返回检查 |
| [STM32 采集输入预检](board_preflight/stm32_pb8_preflight.log) | PB8 高阻输入，物理接线仍需现场确认 |
| scripts | 诊断程序和本轮代码留档 |

后续实物步骤：H2-3 接 STM32 PB8，H2-1 接 PA0，两板通过 H2-2 共地。只在 H2-3 无其他外部驱动时写候选页。以冷启动脉冲为正对照，连接和关闭 OpenOCD 为无复位对照，再比较保持供电下的 SW1 和 SRST。完成后恢复 V2C 并独立校验 64 KiB。
