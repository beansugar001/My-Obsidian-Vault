# CY63300 · 表 XIV 双人离线复测

两人各自解压全包，在含 run.py 的目录里打开终端。只运行自己的角色。两组互不等待。请勿接板、烧录或调用硬件工具。本包只在内部协作使用。

| 角色 | 目标 | 组数 | 交回 |
|---|---|---:|---|
| A | 测不同访问顺序下的命中、淘汰与模块周期 | 336 | return_A_full.zip |
| B | 用完整 CPU 验证访问地址、停顿及净周期 | 84 | return_B_full.zip |

## 准备

Windows 或 Linux，建议短英文路径。Python 3.10（本机 3.10.7，纯标准库），Icarus Verilog 12.0，命令行须能找到 iverilog 和 vvp。无需 Vivado、板子、交叉编译器或原始仓库。预留约 1 GB 工作空间。Linux 若 python 指向旧版，请用 python3。禁用 Python 优化模式。先运行以下命令确认版本。

    python --version
    iverilog -V
    vvp -V

## A 同事执行

    python run.py A smoke 2
    python run.py A full 2

## B 同事执行

    python run.py B smoke 2
    python run.py B full 2

最后的 2 是并行进程数，服务器可改 4。先检查 smoke 最后一行 passed 为 4、failures 为 0，再开始 full。正式轮会包含试跑的四组，不重复计入统计。每组超时 600 秒。请勿在同一目录同时运行同一角色两次。重跑前把原回传包移到另一目录保留。

## 如何交回

正常只回传自己的 full.zip（完整文件名见上表）。不需手改 CSV。失败也请原样返回生成的 ZIP，注明运行命令和控制台最后一屏。没有 ZIP 时交回报错文本。不要修改 RTL、随机种子、次数、断言或论文数字。首次失败时先核对解压完整性、PATH 和版本。镜像短于 ROM 可能报告 Not enough words，需同时通过事件和计数检查。不得隐去其他异常。

可附一句反馈「角色 __，系统 __，并行数 __，通过 __ / __，出现的问题 __」。共享前检查工具版本日志是否含不宜公开的本机路径。不要回传服务器其他文件。

实验定义、来源、结果字段见 METHOD.md。merge.py 由负责人收到两份回传后运行。

## 第二项任务 · 表 VIII 上板前软件校验

另需本机 GCC（命令 gcc，或将 CC 环境变量设为编译器可执行文件路径）。在同一根目录运行。仅编译并执行自带的 PC 版 C 程序，不生成上板固件。若暂时没有 GCC，可先回传 RTL 包。

- A 运行 python prep/host.py A，另交 return_A_host.json。负责 qsort、basicmath、Dijkstra、Patricia，含三个扩展规模。共 28 组。
- B 运行 python prep/host.py B，另交 return_B_host.json。负责 FFT、IFFT、GSM 编码、GSM 解码。共 16 组。

每位最终交两个文件，正式 RTL ZIP 和 host JSON。若任意优化等级结果不同，请保留原始 JSON 并标出编译器和程序编号，不要把一次 PASS 复制到其他行。详见 prep/SCOPE.md。若你使用的是与本机相同的编译器，这属于异机重复性检查，不能算独立算法验证。
