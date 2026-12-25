执行 Table VIII 的 R14C 原核字符串检索正式任务。仅运行这一份，保留其他工程和全部历史记录。不要上板。

包路径 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\19_R14三机实验规划\01_下发任务包\R14C_Search.zip
SHA-256 e78cc53fed3721c176cf632779744c201d63fad1569fb437464208fb92b97ca1
目标目录 D:/sim/R14C，Python 用 D:/python/python.exe，Vivado 用 D:/Xilinx/Vivado/2022.2/bin。优先使用 D 盘临时目录，先核查磁盘和现有进程。读取包内 00_先读我.md。

若目标目录未使用，按 ZIP 内根目录解压至 D:/sim。Windows cmd 中进入 D:/sim/R14C，设置 R6_BATCH=1，执行 01_START.cmd，保留控制台日志。若原目录已存在，确认本版清单与运行状态，禁止覆盖或启动重复进程。只有同版且先前任务确已退出时，才用 03_RECOVER.cmd 续跑。其他版本另选空白短英文路径。

执行全部 10 项诊断及 10 项正式任务，每个正式任务 250 轮。用 05_STATUS.cmd 查进度，不加固定小时限制。禁止改变程序、语料、计时和轮数。结束回传 RETURN 目录里本次 ZIP。失败也保留，必要时用 04_COLLECT.cmd 补收。

FULL_DONE 后从原下发目录执行 python -B review.py 回传ZIP路径。将 ZIP、运行及复核日志复制到 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\19_R14三机实验规划\04_正式回传\R14C 的本次独立时间戳目录。汇报各正式行的周期、16 MHz 折算速率及偏差，保留全部超差，不混入短测。若失败，报告具体任务、原始错误和回包位置。
