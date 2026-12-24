# 请直接运行 Table VIII 第 8 项 R11S，完成验收后再回复

本机只跑 R11S。不得重复启动 R8C、R10A、R10B 或已完成的 R10C。先读 D:\sim\R11S\00_先读我.md。已从最终 ZIP 全新解压，不要覆盖或另建副本。不要改镜像、测试量或计时，不上板、不综合、不做布局布线。所有日志和临时文件用 D 盘。确保 D 盘剩余至少 2 GiB，空间不足先报告，不要删历史数据。

先查看进程和工作目录。若已有同包任务，运行 D:\sim\R11S\05_STATUS.cmd 查看，不得重复启动。若已完成，核验已有结果。首次执行请在 PowerShell 运行下列命令一次。它会调用 01_START.cmd，先诊断再自动全量，结束后把结果复制到 Obsidian 并自动复算。

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\16_R11S字符串检索\03_制包与复核脚本\start_and_archive.ps1"
~~~

请等待实际结束，工具等待窗口到期时先查运行状态，不得杀掉 XSim。最多两路并行，XSim 无墙钟限时。进程确已中断时保留原现场，在上面命令末加空格和 -Recover，调用 03_RECOVER 复核已完成镜像并续跑。任务停止且没有回传包时，先用 04_COLLECT.cmd 手动补收。若仅归档失败，勿重跑仿真，用同目录 archive.py 参数依次传入实际完整回包路径和 D:\sim\R11S_run_时间戳.log。失败包和错误同样保留。

核验 FULL_DONE，10 组诊断 PASS 和 10 组正式 PASS，metrics.csv 有 10 条 FULL。S4 为作者原文 20 词 × 200 轮，S5 为单次首命中 × 250 轮，只报每次搜索周期，留空两组吞吐、百分比及论文判定。S6 至 S13 各搜索 32,768 字节 × 250 轮，每轮 35 个匹配。全部列出起止差累计周期、周期/字节、16 MHz 折算 MB/s、两项有符号偏差和是否同时在 ±5% 内。不得以诊断或指令模拟结果替代正式周期，不得剔除过快、过慢或失败的版本。说明算法、输入与计时范围的不同，保留所有方案，暂不更新 Word。

交付时报告运行时间、版本、正式结果、异常、ZIP 路径和 SHA-256。自动归档位置为

D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\16_R11S字符串检索\05_正式回传
