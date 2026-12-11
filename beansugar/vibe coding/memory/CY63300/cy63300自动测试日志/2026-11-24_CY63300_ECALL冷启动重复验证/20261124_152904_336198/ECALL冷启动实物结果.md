# CY63300 正常 ECALL 三轮冷启动实物结果

2026-11-24。正常异常入口、原因记录和返回 **3/3 通过**。烧录的是已验收的 464 B 诊断程序所在的 512 B 启动页。启动前独立读回 64 KiB，页内和候选相同，页外和 V2C 备份逐字节相同。

| 轮次 | STM32 记录到供电接近 0 V 的时段 | 低位样本 | CPU 执行偏移 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | 15:38:44.362–15:38:51.403，7.041 s | 66，最低 ADC 码 0 | `0x00080000` | [通过](cold_1/result.json) |
| 2 | 15:41:17.014–15:41:24.263，7.249 s | 68，最低 ADC 码 0 | `0x00080000` | [通过](cold_2/result.json) |
| 3 | 15:42:39.181–15:42:50.947，11.766 s | 110，最低 ADC 码 0 | `0x00080000` | [通过](cold_3/result.json) |

VDD_IO 由 STM32 PA0/ADC1 独立采集。低位区间使用连续原始码 ≤63/4095，约小于 0.05 V，电压为估算。每轮目标在 DAPLink USB 断开的情况下重新上电，操作人先让目标自主运行再接回 DAPLink。STM32 采样结束恢复其原先的外设配置，未改 STM32 Flash。

三轮 CPU 均记录 ECALL `0x000800A4`、入口及 `mtvec` `0x000800D0`、`mcause=0xB`、两次 `mepc=0x000800A4`，`mret` 前和返回后地址均为 `0x000800A8`。普通 SRAM 对照为 `0x11223344`，完成字为 `0x45434131`。六份 64 B 邮箱内容一致，SHA-256 为 `126CD131E2B35551F6F6E88796366A29B6C852D5C85174C296EEA55AD7A4F480`，全部在各自会话退出前采集。

同一候选页在历史 SRST 试验的 CPU 执行偏移为 `0x00100000`。冷启动和该历史试验的运行偏移不同，具体地址映射机制待查。验收范围为正常 ECALL，启动和异常向量完整性保护仍待测。

## 原始证据

| 轮次 | 电源原始采样 | CY63300 OpenOCD | 原始邮箱 |
| --- | --- | --- | --- |
| 1 | [STM32 日志](stm32_rail_153627_600/openocd.log) | [OpenOCD 日志](cold_1/capture/openocd.log) | [A](cold_1/capture/mailbox_a.bin) / [B](cold_1/capture/mailbox_b.bin) |
| 2 | [STM32 日志](stm32_rail_153943_013/openocd.log) | [OpenOCD 日志](cold_2/capture/openocd.log) | [A](cold_2/capture/mailbox_a.bin) / [B](cold_2/capture/mailbox_b.bin) |
| 3 | [STM32 日志](stm32_rail_154211_504/openocd.log) | [OpenOCD 日志](cold_3/capture/openocd.log) | [A](cold_3/capture/mailbox_a.bin) / [B](cold_3/capture/mailbox_b.bin) |

## V2C 恢复

首个 512 B 页恢复完毕。独立读回的 65,536 B 与本轮备份逐字节一致，SHA-256 为 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A`。两次运行基线均为 `ra_matches=1`、`leaf_calls=1`、`saved_ra=0xE8`。恢复待处理记录已转为完成记录。[恢复结果](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-24_CY63300_ECALL冷启动重复验证/20261124_152904_336198/restore/result.json) · [全量读回日志](restore/restored_image/openocd.log)
