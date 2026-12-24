请在这台 Windows 电脑上只运行 Table VIII 的 R8B GSM 包。已验收的完整包在 D:\sim\R8B，先读 00_先读我.md。不要重复解压，不要启动旧 R7B 或其他人的 R8A、R8C。不要修改输入、RTL、镜像或计时，不上板，不综合，不布局布线。

先确认同目录没有正在运行的任务，D 盘空闲至少 2 GiB。C 盘紧张，临时文件和日志均放 D 盘。PowerShell 进入 D:\sim\R8B 后执行以下命令。日志文件名按时间区分。

Set-Location -LiteralPath 'D:\sim\R8B'
$env:R6_BATCH='1'
$env:VIVADO_BIN='D:\Xilinx\Vivado\2022.2\bin'
$env:PYTHONUTF8='1'
$log='D:\sim\R8B_run_'+(Get-Date -Format 'yyyyMMdd_HHmmss')+'.log'
& .\01_START.cmd 2>&1 | Tee-Object -FilePath $log
$LASTEXITCODE

保持电脑唤醒，不设执行器墙钟超时。01_START 会自动在完整诊断通过后执行 G6、G7、G8 正式实验。另开窗口用 05_STATUS.cmd 看进度。误关后先确认原任务已停止，保留原目录运行 03_RECOVER.cmd。失败时先保留失败包，确认没有活动仿真再用 04_COLLECT.cmd 补收。输入校验失败需停止并报告，禁止改清单绕过。不要因偏差超标删除或重跑。

收尾检查 RETURN 中最新 ZIP 的 CRC 和 SHA256SUMS.txt，summary.json 应为 FULL_DONE，正式 3 组均 PASS，metrics.csv 应有 6 行 FULL。每方向每版 400 帧，核对 per_call.csv 及原始周期。按 16 MHz 折算，分别对照 260,000 周期/帧、61.5 帧/s 和 220,000 周期/帧、72.7 帧/s，按未舍入值判定双指标 ±5%。优先核查 G7 同一镜像的编解码，所有版本原样保留，禁止跨版本拼接。将完整 ZIP 和控制台日志留在 D:\sim 并复制到以下目录下新建的时间戳子目录，回报路径、耗时、每组结果和异常。禁止覆盖已有记录。
D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\13_R8三机优化复测\05_正式回传\R8B
