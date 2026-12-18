本教程只用于手动学习。正式执行和回传一律以顶层 00_先读我.md 为准。先进入 engine 子目录。

# 从零开始手动运行 Vivado 2022.2 · 表 IV
## 先看一遍信号如何变化
1. 用 Windows 解压全部文件到 D:\TIV，不要在压缩包内双击。使用带 Vivado Simulator 的 Vivado 2022.2，不用连接板卡。先用资源管理器确认当前目录同时有 rtl、xvlog.f 和 README.md。这个示例已带 hex，手动试跑不需要先编译 RISC-V 程序。
2. 打开开始菜单，找 Vivado 2022.2 Tcl Shell 之外的 Windows 命令提示符 cmd。下面每行分别回车，安装目录不同就把第一行改成自己的路径。保持同一个黑窗口。
~~~
call D:\Xilinx\Vivado\2022.2\settings64.bat
cd /d D:\TIV\engine
where xvlog
xvlog -f xvlog.f
xelab -f xelab.f
xsim -f xsim.f
~~~
3. where 应显示安装目录。xvlog 编译 Verilog、xelab 把模块连接成快照，xsim 执行到 $finish。每行看到 ERROR 就先停，记录完整报错。参数已写入三个 .f 纯文本文件，勿移走；Windows 直接粘贴带等号的长参数可能拆错。当前目录会生成 xsim.dir 和日志。
4. 查找 T4F20_RESULT，核对 pass=1、xz=0、faults=0、n_ops=19、mc_hits=19。示例为防护核连续读取已经缓存的对象，净周期=(113−75)/19=2。manual_tb.v 仅对观察信号声明次序做兼容处理。
5. 想看波形，在文件夹复制 xsim.f 为 wave.f，用记事本把最后的 -runall 换成 -gui，保存后在同一个窗口输入 xsim -f wave.f。左边 Scope 点测试台，再点 dut，Objects 里按住 Ctrl 选择 clk、rst、freeze、ie_inst_addr_o，右键 Add to Wave Window。另选 mc_hit、mc_stall、sec_stall_cnt。在 Vivado 底部 Tcl Console 依次输入 restart、run all，点 Zoom Fit 查看整段波形。用两个游标对齐上升沿读周期。关闭前保存截图和 xsim.log。切换测试包请换目录，避免旧快照混用。
