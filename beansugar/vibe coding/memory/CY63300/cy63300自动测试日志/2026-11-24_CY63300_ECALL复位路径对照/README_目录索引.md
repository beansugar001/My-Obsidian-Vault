# 2026-11-24 CY63300 ECALL 复位路径对照 —— 目录索引

冷启动通过。完成字清零未确认，SW1 和 OpenOCD SRST 的 ECALL 对照均未触发。V2C 已独立全量验证恢复。

| 文件或目录 | 内容 |
| --- | --- |
| [第7项_ECALL复位路径对照_报告_20261124.md](第7项_ECALL复位路径对照_报告_20261124.md) | 结果、阻断原因、原始日志链接和恢复状态 |
| preflight_flash、preflight_baseline、diagnostic_image | 测试前全量备份、基线和候选镜像校验 |
| [冷启动结果](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-24_CY63300_ECALL复位路径对照/cold/result.json) | ECALL 判定、CPU 地址和沟通记录中的供电对照 |
| [STM32 双通道预备采集](stm32_reset_155826_553/openocd.log) | PA1 悬空，无有效 RST 波形 |
| [冷启动电源采集](stm32_reset_160140_841/openocd.log) | PA0 原始 ADC 数据 |
| [常规写](prepare_manual/capture/openocd.log) · [显式 SBA](prepare_manual_sba/capture/openocd.log) | 两次清零的原始日志以及同目录清零前、清零后快照 |
| [V2C 恢复](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-24_CY63300_ECALL复位路径对照/restore/result.json) | 64 KiB 逐字节比对和两次运行基线 |
| scripts | 本轮实际使用的脚本存档 |

原始命令保留执行时的路径。归档不改变原始采集内容。
