# 手动运行一个 Vivado XSim 任务

1. 先解压到英文短路径。打开 Vivado 命令行，输入 xvlog -version 和 xsim -version 检查工具。在任务清单找到要复核的组和任务 ID。T09 是静态分析，直接运行 01_START.cmd --group T09。
2. 在包根目录执行 01_START.cmd --task 任务ID，Linux 用 bash 01_START.sh --task 任务ID。它会运行前置检查并为选中的正式任务生成精确参数。手动重放用于复查，首次正式数据由自动入口归档。
3. 在 work/组名/formal/runs/任务ID 中找到 x.f、e.f 和 go.f。另建干净英文目录，例如 D:\sim\manual，复制这三份文件。短测配置保存在 smoke 子目录，使用 formal 保证正式规模。
4. 用文本编辑器打开副本 go.f，将 CSV、OPCSV、MCCSV 的输出路径改到手动目录。使用正斜杠，例如 D:/sim/manual/ops.csv。保留 ROM、宏、周期、样本数及其他参数。原包目录要留在原处供绝对路径读取。
5. 进入手动目录，按顺序运行下列三条命令。每一步确认没有 ERROR 后再继续。最后一条已含 -runall，表 VII 可能需要数日。
   
       xvlog -f x.f
       xelab -f e.f
       xsim -f go.f

6. 逐项核对控制台 # xsim 行的 -testplusarg 与 go.f。检查表 VII 的 T7_SUMMARY，表 VIII 的 BENCH_END，其他表的 SIM_PASS 和 N_DONE。保留日志及生成的 CSV。出现异常请把手动目录单独压缩并注明任务 ID、版本、错误。自动回包仍由原目录生成，手动重放结果单独存档。
