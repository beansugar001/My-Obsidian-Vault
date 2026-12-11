# 第3轮启动标记复位对照目录

本轮cold完整波形与CPU双邮箱PASS。无复位组在CY连接前的观察窗口已出现低电平，按止损跳过SW1/SRST。V2C完整恢复与2/2基线PASS。没有本轮SW1/SRST波形或邮箱。

- [中文实物报告](第7项_启动标记复位对照_第3轮短延时实物报告_20261130.md)
- [机器可读结果](result_table_round3_20261130.json)
- [cold波形](execution_round3/trace_cold/openocd.log)与[CPU双邮箱判定](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_RTL仿真交接/board_evidence_round3/cold/result.json)
- [无复位前置波形](execution_round3/trace_no_reset_control/openocd.log)与[止损记录](execution_round3/stage3_stop.json)
- [V2C与STM32最终核验](execution_round3/phase4_final_state.json)
- offline_build为零改动复用的固定构建。scripts是源码与规划快照，不是搬移后可直接启动板测的入口。
- 所有实际命令/工作目录在对应command.json或执行日志。SHA256校验清单.json给出逐文件来源、大小、指纹。
- 归档核验结果.json记录复制核验。两个核验元数据文件不自包含其哈希。
