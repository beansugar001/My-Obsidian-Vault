# 本机只执行 R9C 的五组正式 Vivado XSim 实验

请读 D:\sim\R9C\00_先读我.md。目录已从最终 ZIP 解压并逐字核验。不要重复解压，不启动其他包，不改镜像、源码、工作量、计时或判定。不连板，不综合，不布局布线。请先查看当前目录和进程，已有同包任务时只查 05_STATUS.cmd，已完成时直接验收。中断后按原目录执行 03_RECOVER.cmd。工作盘至少留 2 GiB，所有临时文件和日志放 D 盘。空间不足时报告，禁止清理历史工程。

首次运行时在 PowerShell 执行以下命令，等待实际退出。不要因终端等待超时结束 XSim。

~~~powershell
Set-Location -LiteralPath 'D:\sim\R9C'
$env:R6_BATCH='1'
$env:VIVADO_BIN='D:\Xilinx\Vivado\2022.2\bin'
$env:PYTHONUTF8='1'
$log='D:\sim\R9C_run_'+(Get-Date -Format 'yyyyMMdd_HHmmss')+'.log'
& .\01_START.cmd 2>&1 | Tee-Object -FilePath $log
$LASTEXITCODE
~~~

检查 SEND THIS ZIP 指向的文件。核对内部 SHA256SUMS.txt、summary.json、metrics.csv 和各版 run.txt、ram.txt。应有 5 组诊断及 5 组正式 PASS。P0 为 3200 次，P1 至 P4 各 50000 次。P0 和纯查询 P3 单列。P1、P2、P4 均计入建树，独立列出各版的单位周期及每秒千次，速率用 16 MHz 折算。以原始总周期和次数判断两项是否都在 ±5%，不得补等、选数或把诊断当作正式。失败保留原始包，必要时在进程停止后用 04_COLLECT.cmd 补收。

将完整回传 ZIP 和控制台日志复制到以下目录的独立时间戳子文件夹，核对复制前后 SHA-256，报告文件路径、每版输入量、功能状态及误差。保留一切失败记录，不覆盖历史。

D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\14_R9三机优化复测\05_正式回传\R9C
