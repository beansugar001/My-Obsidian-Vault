# 2026-11-30 CY63300 启动标记复位对照 —— 阶段 1 目录索引

阶段 1 已完成并暂停。环境、离线构建、今天 CY63300 V2C 预检及接线确认后的 STM32 只读预检均通过。初次 ST-Link 连接失败的原始记录保留。后续阶段尚未开始。

| 文件或目录 | 内容 |
| --- | --- |
| [阶段 1 报告](audit/阶段1_预检与并发审查_报告_20261130.md) | 真实执行范围、PASS/BLOCKED 状态和接线确认项 |
| [互斥修改建议](audit/05_并发互斥最小修改建议.md) | 两个并行入口真实调用链、最小方案及元数据哈希问题 |
| [任务计划](audit/task_plan.md) | 阶段 1 in_progress，阶段 2–5 pending |
| [发现](audit/findings.md) · [进度](audit/progress.md) | 每步执行结果 |
| [当前 CY63300 汇总](audit/03_preflight_summary.json) | 65,536 B 全量指纹、ra_matches、leaf_calls、saved_ra |
| [CY63300 原始日志](board_preflight/preflight_flash/openocd.log) | 新的 Flash 读取会话 |
| [STM32 原始日志](audit/04_stm32_openocd.log) | 一次连接 open failed，未进入寄存器读取 |
| [当前 Windows 设备清单](audit/04_usb_connected.log) | 未找到本轮预期 ST-Link V2 |
| [今日离线仿真](offline_rebuild/simulation.log) | 4/4 PASS，候选页指纹与原构建一致 |
| [规划格式检查](audit/06_plan_validation.log) | 5 phases 格式有效 |
| [审计 SHA-256](audit/sha256_manifest.json) | 本轮审计文件校验 |

源文件没有修改，操作期间没有执行目标内存写入或 Flash/NVR 操作。用户指定的 V2C 预检包含 halt、读寄存器/内存和末尾 resume，详见报告。

最新接线后复核见 [STM32 结果](audit/stm32_after_connection_141120_035/接线确认后STM32只读复核.md) 和 [原始日志](audit/stm32_after_connection_141120_035/openocd.log)。