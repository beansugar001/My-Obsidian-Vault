# 在 Vivado 2022.2 运行 Table IV D3

## 先看目标
要交回实验数据，请完成第一节。第二节用于观察一组正式规模的波形。不要用 D2 的 manual_tb.v、旧工程或旧的 D:/TIV_hex 固件。D3 通过 SRAM 邮箱结束，顶层为 d3。建议使用 D:/TIV_D3 等无空格的短英文路径。

## 一、手动开始整套正式运行
1. Windows 开始菜单打开单独的 Vivado 2022.2 Tcl Shell。不要在正在布线的 Vivado 窗口执行。电脑上安装 Python 3.10+ 和 xPack riscv-none-embed GCC 8.3.0，bin 目录加入 PATH。
2. 输入以下命令，每行回车。最后一行请按实际目录调整。
```tcl
exec python --version
exec riscv-none-embed-gcc --version
exec where.exe xsim.bat
cd D:/TIV_D3
source docs/full.tcl
```
3. 输入 AUTO 让 XSim 自动跑完全部组，或输入 STEP 手动逐组确认。STEP 每看到一次提示先核对组名、HEX 哈希和输出路径，输入大写 RUN，开启该组20轮。共13组。关闭窗口会中断。若 Tcl Shell 无法交互，请在同一个已配置好 Vivado PATH 的 Windows cmd 中 cd /d D:\TIV_D3，再执行下行，作用与 STEP 相同。
```bat
python -X utf8 -B engine\dispatch.py manual xsim
```
4. 先会看到 selftest 的 19 次自检。它结束后应出现 full 和轮号 01/20。每轮为独立 xsim 进程。看 results/xsim/FORMAL/full/rounds.csv，全部完成后应为260行数据，另有一行标题。一个组最后一行是20/20，不能据此提前关闭。
5. 看到 SEND 后交 RETURN 中对应的 FULL_REVIEW 压缩包。断电后确认同目录已无运行，先双击 03_RECOVER，再双击 02_RESUME。不要混用另一台电脑的缓存。保留失败记录。

## 二、单独观察十万次波形
在另一个新解压副本做以下操作，不要污染正式实验。使用 Vivado 2022.2 已配置环境的 Windows 命令提示符。路径按实际更换。
```bat
cd /d D:\TIV_D3\engine
xvlog -f ../docs/SEHTAG.f
xelab d3 -relax -debug typical -s WATCH
xsim WATCH -testplusarg ROM=../ROM_100k/SEHTAGLWhit.hex -testplusarg LIMIT=300000000 -gui
```
在 GUI 的 Scope 选择 d3，添加 clk、rst、m1_addr、m0_req、m0_addr、j、k。进入 dut 选择 d3_addr、d3_data、freeze、mc_hit、mc_stall、sec_stall_cnt。BASE 核无安全信号。右键 Add to Wave Window，点击 Restart，再 Run All。只需看窗口边界时避免记录所有信号。大波形会占用额外磁盘。完整结束后在 Tcl Console 查找四行 MCYCLE、两行 STALL、CHECK、D3、TB。确认 n=100000、ok=1、faults=0，读命中 hits=100000。保存 xsim.log 及截图，独立标注波形观察，不能充当20轮回包。

切换到读未命中换 SEHTAGLWmiss.hex。换 BASE 时另解压一份，用 BASE.f 和 BASELWhit.hex，避免混入同名模块。W8.f 只配 SEHTAGpair.hex，八路分配不改变地址匹配。所有 ROM 见 ROM_100k。选择其他组后重新启动 xsim，Restart 不会改变镜像。

