# CY63300 启动标记复位对照第 2 轮离线门禁

2026-11-30。门禁 1 通过。只有阶段 1 complete，阶段 2–5 pending。尚无第 2 轮实物试验。

| 证据 | 内容 |
| --- | --- |
| [门禁报告](gate1/第2轮_门禁1_离线报告_20261130.md) | 修改、反汇编、验证结果及适用范围 |
| [新构建清单](build/manifest.json) | 368 B 程序、512 B 页和源码哈希 |
| [RTL 仿真](build/simulation.log) | 4/4 PASS |
| [dwell 反汇编](build/dwell_excerpt.log) | 单条 lui t0,0x40，装载0x40000 |
| [离线单测最终结果](gate1/offline_tests_recheck.log) | 11/11 PASS，全部替身和合成数据 |
| [完整门禁核验](gate1/gate1_result.json) | a–f 核验和原证据保持 |
| [改动 diff](gate1/changes.diff) | 固件一常数、运行器两分支定向保护 |
| [任务计划](gate1/task_plan.md.after) | 门禁通过，停步等待新的实物授权 |
| [发现](gate1/findings.md.after) · [进度](gate1/progress.md.after) | 执行记录、初次单测格式错误与修正结果 |
| [计划格式检查](gate1/plan_validation.log) | 5 phases 格式有效 |

第 1 轮三个受保护目录155文件保持相同。约0.97秒每段只是实测比例外推，实物时序尚待新授权后验证。
