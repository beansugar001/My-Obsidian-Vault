# 手动运行 PACKAGE 全量仿真

1. 先阅读 00_先读我.md。要提交自动验收包，直接用 01_START 即可。下面的手动实验单独存档，避免重复启动长测。
2. Windows 在开始菜单中打开 Vivado 命令提示符，输入 cd /d D:\sim\PACKAGE。分别输入 python --version、xvlog -version 检查版本。Linux 先加载 settings64.sh，在包目录使用 python3。
3. 输入 python -B manual.py CTRL full。最后一行是生成的工作目录。输入 cd /d 加空格和该路径，Linux 用 cd。打开 go.f，检查 ROM 指向 CTRL.hex 并含 -runall。diag 仅供诊断。
4. 依次输入下列命令，每一步正常结束再进行下一步。xvlog 编译设计，xelab 生成仿真快照，xsim 运行到程序结束。

~~~text
xvlog -f x.f
xelab -f e.f
xsim -f go.f
~~~

5. 等到 BENCH_END、16 行 M/E 寄存器和 ram.txt 全部出现。默认运行 1000 ns 只覆盖启动的一小段。错误时保留完整日志。BENCH_END 的整机拍数包含准备和校验，请按说明中的程序计时字段读数。
6. 回到包根目录，用 python -B manual.py CAND full 生成第二组参数，先从包根目录切换到新输出的工作目录，重复第 4、5 步。手动回传请将两个目录一起压成 PACKAGE_MANUAL.zip，并写明 Vivado 版本。04_COLLECT 只读取自动运行结果。
