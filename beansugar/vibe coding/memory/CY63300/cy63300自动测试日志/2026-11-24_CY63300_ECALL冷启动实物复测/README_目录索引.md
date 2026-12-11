# 2026-11-24 CY63300 ECALL 冷启动实物复测 —— 目录索引

正常 ECALL 三轮冷启动 3/3 通过，CPU 记录的运行偏移均为 0x00080000。历史 SRST 那轮为 0x00100000。V2C 已恢复，64 KiB 全量回读与备份逐字节一致，两次正常调用返回基线通过。

| 文件或目录 | 内容 |
| --- | --- |
| [第7项_ECALL冷启动实物复测_报告_20261124.md](第7项_ECALL冷启动实物复测_报告_20261124.md) | 结论、三轮掉电数据、运行地址和恢复验证 |
| [result_table_20261124.json](result_table_20261124.json) | 三轮机器可读结果、原始采样路径和恢复状态 |
| preflight_flash、preflight_baseline | V2C 全量备份、探针检查和运行基线 |
| immediate_page_check、erased、programmed、diagnostic_image | 首 512 字节启动页擦写及独立全量核对 |
| cold_1、cold_2、cold_3 | CY63300 OpenOCD 原始日志、两份邮箱和启动页快照 |
| stm32_rail_153627_600、stm32_rail_153943_013、stm32_rail_154211_504 | 三轮 STM32 ADC 原始电源采样 |
| stm32_rail_01 | STM32 采集首次连接的诊断记录 |
| before_restore_flash、restore | 恢复前检查、V2C 恢复、独立全量读回和两次运行复核 |
| [历史 SRST 对照](srst_reference_20261124_150335_898413/ECALL实物结果.md) | 对照轮原始数据、初判、修正判定、反汇编和参考仿真 |
| scripts | 本轮用到的源码和脚本存档，项目依赖仍位于原工作区 |

原始采集文件按轮次保留。部分原始命令和记录包含执行时的工作区绝对路径，可通过本索引查找归档副本。
