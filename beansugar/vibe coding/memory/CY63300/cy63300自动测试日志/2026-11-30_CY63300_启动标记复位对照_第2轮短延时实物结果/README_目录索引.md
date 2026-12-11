# 第 2 轮短延时实物结果目录

本轮状态 STOP_AFTER_INVALID_COLD_CAPTURE_RESTORED。cold 采集失效，后三组跳过，V2C 已恢复。目录没有后三组波形或本轮 boot_marker 双邮箱，因为这些操作没有执行。

- [中文实物报告](第7项_启动标记复位对照_第2轮短延时实物报告_20261130.md)
- [机器可读总表](result_table_round2_20261130.json)
- [cold 原始采样日志](execution_round2_151218_003/trace_cold/openocd.log)
- [cold INVALID_CAPTURE 判定](execution_round2_151218_003/trace_cold/trace_result.json)
- [部分样本及供电区间](execution_round2_151218_003/cold_partial_samples.json)
- [用户确认采集设备曾断电](execution_round2_151218_003/operator_capture_power_event.json)
- [阶段 2 页内/页外独立核验](execution_round2_151218_003/phase2_verification.json)
- [V2C 恢复结果](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果/restore/result.json)
- [V2C 与 STM32 最终状态](execution_round2_151218_003/phase4_final_state.json)
- [STM32 临时配置恢复日志](execution_round2_151218_003/stm32_cleanup.log)
- [STM32 恢复前只读检查](execution_round2_151218_003/stm32_post_abort_readonly.log)
- [原始失败及止损记录](execution_round2_151218_003/stage3_stop.json)
- 归档新增 offline_build 为固定构建产物，offline_gate1 为门禁原始证据，scripts 为源码和规划快照，preflight_invocation_evidence 为本轮启动前证据。
- 逐文件来源/大小/SHA-256 在 SHA256校验清单.json，校验结果在归档核验结果.json。两个校验元数据文件不自包含其哈希。
- scripts 仅为审计快照。不要从归档直接启动板测，原始命令及工作目录见各 command.json。
