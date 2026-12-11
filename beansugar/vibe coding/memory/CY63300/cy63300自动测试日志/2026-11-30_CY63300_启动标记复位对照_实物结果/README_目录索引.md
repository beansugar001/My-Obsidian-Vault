# 2026-11-30 CY63300 启动标记复位对照 —— 目录索引

候选页烧录及 64 KiB 独立核验通过。cold 组未在采集窗口内取得完整双脉冲，后三组依止损规则跳过。V2C 已恢复，全量逐字节匹配，运行基线两次通过。

| 文件或目录 | 内容 |
| --- | --- |
| [实物报告](第7项_启动标记复位对照_实物报告_20261130.md) | 四组结果、波形与邮箱采样时间、运行偏移结论、恢复状态 |
| [结果表](result_table_20261130.json) | 机器可读数据，包括跳过状态 |
| [执行证据](execution_20261130_141451_941) | STM32 原始采样、trace_result、止损和恢复核验 |
| [供电/GPIO 原始轨迹](execution_20261130_141451_941/trace_cold/openocd.log) | 4074 个带时间戳样本 |
| [轨迹判定](execution_20261130_141451_941/trace_cold/trace_result.json) | 最终低，无完整低脉冲，MARKER_NOT_CONFIRMED |
| [CPU 邮箱](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_实物结果/cold/result.json) | 稍后双读一致，entry=0、secondary_anchor=0x114、完成字匹配 |
| [完整镜像验证](diagnostic_image/result.json) | 独立 65,536 B 核验 |
| [V2C 恢复](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_实物结果/restore/result.json) | 完整镜像匹配和运行基线 2/2 |
| [待恢复记录关闭](beansugar/vibe%20coding/memory/CY63300/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_实物结果/restore_completed.json) | 本轮恢复完成 |
| [阶段规划](scripts/task_plan.md) | 各阶段按执行结果关闭，cold 失败和后续跳过显式记录 |
| scripts | 实际源码、测试台、采集器与规划副本 |
| offline_build | 已验收候选构建及仿真日志 |
| SHA256校验清单.json | 整个归档中原始文件和报告的校验值 |

停止规则在第一个组生效，阶段收尾不代表四组通过。CPU 邮箱读取晚于 GPIO 记录，不能以不同时间的结果断定同时冲突。
