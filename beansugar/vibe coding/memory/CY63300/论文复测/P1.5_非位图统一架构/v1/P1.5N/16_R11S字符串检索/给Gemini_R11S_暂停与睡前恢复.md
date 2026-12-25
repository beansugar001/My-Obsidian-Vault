# R11S 今晚暂停与续跑

这两段分开发给正在管理 R11S 的 Gemini。第一段适用于电脑保持开机且当前用户持续登录的情况。挂起期间仍会占用内存，保留原有终端和仿真窗口。

## 现在发给 Gemini

请立即暂停本机 R11S 字符串检索仿真，等我明确发出恢复指令。优先在内存中挂起当前仿真，保留已执行的周期。完成暂停并报告后结束本轮操作。不要提前恢复。

1. 只读检查 D:\sim\R11S\work\R11S\formal\state.json、D:\sim\R11S_run_*.log 最新文件及 formal\runs 下各版本 run.txt。若已全部完成，直接核对回包和归档。20:35 时 S4～S9 已通过，S10、S11 在跑，实际以当前状态为准。
2. 用 PowerShell 的 Get-Process xsimk -ErrorAction SilentlyContinue | Select-Object Id,Path,StartTime,CPU 核对身份。仅允许操作路径精确符合 D:\sim\R11S\work\R11S\formal\runs\S编号\xsim.dir\SNAP\xsimk.exe 且确属本次活动任务的进程。记录每个版本的 PID、完整路径、启动时间、CPU 累计秒数、最新 N8_CYC 和暂停时间，保存在 D:\sim\R11S_pause_时间戳.txt。操作前再次核对进程身份。已挂起的不要重复挂起。
3. 使用 Windows 资源监视器 resmon 的 CPU 页，按映像名和 PID 找到对应 xsimk.exe，逐个右键选择“挂起进程”并确认。只操作上述仿真内核。保持 Python 调度器、外层 xsim、终端、其他工程和系统进程正常运行。若无法操作界面或无法唯一确认身份，保留现状并告诉我如何手动完成。禁止结束进程、关闭终端、修改 state.json、清理工作目录或启动第二份任务。
4. 检查是否有切换到下一版本的新内核。核对挂起状态，间隔 10 秒复查 CPU 累计时间和进程身份。若只挂起部分，请逐一说明。告知我已通过、已挂起、仍在运行的版本及暂停记录路径。原日志数分钟才刷新一次，单靠日志不动不足以判断挂起成功。暂停期间不要自动恢复或重新调度。

## 睡前发给 Gemini

现在恢复 R11S，持续跟踪直到全量结束、验证并归档。保留所有历史结果，只用原来的 D:\sim\R11S 工作目录。

1. 读取 D:\sim\R11S_pause_*.txt 最新记录、最新运行日志、正式 state.json 和 RETURN。若已有完整 FULL_DONE，直接复核并确认 Obsidian 归档。检查 D 盘空闲至少 2 GiB，C 盘空间较少，临时文件放 D 盘。保持交流电供电和电脑唤醒。
2. 若原调度器仍在，核对 PID、启动时间、路径和挂起状态。仅对暂停记录中身份一致且仍挂起的 R11S xsimk.exe，在资源监视器里逐个右键“恢复进程”。确认 CPU 累计时间继续增长，随后观察 N8_CYC 或 BENCH_END。已运行的直接监控。保持原调度窗口，原脚本将自动跑完剩余版本并归档。不要再执行 START 或 RECOVER。若有孤立内核、身份不符或状态不明，先报告现场，避免重复启动。
3. 仅在原调度器、相关编译与仿真进程均已退出，且正式实验确实未完成时，执行下面这条 PowerShell 命令一次。它会检查并跳过已有有效 PASS 的版本，中断版本会从该版本第一轮重跑。

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\16_R11S字符串检索\03_制包与复核脚本\start_and_archive.ps1" -Recover
~~~

4. 工作目录保持原样。等待超时先检查进程与日志，避免停止正常运行的仿真。确认正式 S4～S13 共 10/10 通过，检查 RETURN 下 FULL_DONE ZIP、原始日志、校验和 Obsidian 的 05_正式回传 归档。若仅归档出错，使用同目录 archive.py 和现有回包、运行日志复核。保留失败结果，报告最终状态、各版本实测周期及折算性能、双指标 ±5% 判定和文件地址。S4、S5 只报告首命中，S6～S13 才比较全文吞吐。