# 在 Vivado 2022.2 运行 Table IV D8

## 先看目标
要交回实验数据，请完成第一节。第二节用于观察一组正式规模的波形。不要用 D2 的 manual_tb.v、旧工程或旧的 D:/TIV_hex 固件。D8 通过 SRAM 邮箱结束，顶层为 d3。建议使用 D:/TIV_D8 等无空格的短英文路径。

## 一、手动开始整套正式运行
1. Windows 开始菜单打开单独的 Vivado 2022.2 Tcl Shell。不要在正在布线的 Vivado 窗口执行。电脑上安装 Python 3.10+ 和 xPack riscv-none-embed GCC 8.3.0，bin 目录加入 PATH。
2. 输入以下命令，每行回车。最后一行请按实际目录调整。
```tcl
exec python --version
exec riscv-none-embed-gcc --version
exec where.exe xsim.bat
cd D:/TIV_D8
source docs/full.tcl
```
3. 输入 AUTO 让 XSim 自动跑完全部组，或输入 STEP 手动逐组确认。STEP 每看到一次提示先核对组名、HEX 哈希和输出路径，输入大写 RUN，开启该组20轮。共171组。关闭窗口会中断。若 Tcl Shell 无法交互，请在同一个已配置好 Vivado PATH 的 Windows cmd 中 cd /d D:\TIV_D8，再执行下行，作用与 STEP 相同。
```bat
python -X utf8 -B engine\dispatch.py manual xsim
```
4. 先会看到 selftest 的 每组 N=19 的自检。它结束后应出现 full 和轮号 01/20。每轮为独立 xsim 进程。看 results/xsim/FORMAL/full/rounds.csv，全部完成后应为3420行数据，另有一行标题。一个组最后一行是20/20，不能据此提前关闭。
5. 看到 SEND 后交 RETURN 中对应的 FULL_REVIEW 压缩包。断电后确认同目录已无运行，先双击 03_RECOVER，再双击 02_RESUME。不要混用另一台电脑的缓存。保留失败记录。

## 二、单独观察十万次波形
在另一个新解压副本做以下操作，不要污染正式实验。使用 Vivado 2022.2 已配置环境的 Windows 命令提示符。路径按实际更换。
```bat
cd /d D:\TIV_D8\engine
xvlog -f ../docs/SEHTAG.f
xelab d3 -relax -debug typical -s WATCH
echo WATCH -testplusarg ROM=../ROM_100k/SEHTAGLWhit_C.hex -testplusarg LIMIT=300000000 -gui>watch.f
xsim -f watch.f
```
在 GUI 的 Scope 选择 d3，添加 clk、rst、m1_addr、m0_req、m0_addr、j、k。进入 dut 选择 d3_addr、d3_data、freeze、mc_hit、mc_stall、sec_stall_cnt。BASE 核无安全信号。右键 Add to Wave Window，点击 Restart，再 Run All。只需看窗口边界时避免记录所有信号。大波形会占用额外磁盘。完整结束后在 Tcl Console 查找四行 MCYCLE、两行 STALL、ATTR、CHECK、D3、TB。确认 n=100000、ok=1、faults=0，读命中 hits=100000。保存 xsim.log 及截图，独立标注波形观察，不能充当20轮回包。

切换到读未命中换 SEHTAGLWmiss_C.hex。换 BASE 时另解压一份，用 BASE.f 和 BASELWhit_C.hex，避免混入同名模块。W8.f 可配 SEHTAGpair、SEHTAGwarmPair、SEHTAGnear245 的三种镜像，八路分配不改变地址匹配。所有 ROM 见 ROM_100k。选择其他组后重新启动 xsim，Restart 不会改变镜像。


## 三、怎样检查三条路径
一次 STEP 按提示依次跑 C、ctrl、solo。单独看波形时将 _C.hex 改成 _ctrl.hex 或 _solo.hex，ctrl 正式段应无目标事件。控制台 D3 是兼容的旧邮箱记录名，顶层仍叫 d3。FIFO8 是新增事件，WIN 是旧版 事件汇总，ATTR 是 D4 冻结分类。手动 STEP 与自动入口运行同一脚本和正式矩阵。在 Vivado GUI 的 Tcl Console 中不保证能交互，请用独立 Tcl Shell 或 cmd。正式 171 组包括 BASE 30、SEHTAG 39、W4 和 W8 各 12、F1 和 F8 各 39。每种模式下都要跑齐，核对 3420 条原始记录和 171 条 summary.csv 汇总，确认没有 errors.csv。

## 四、手动检查第一行
在上面 Windows cmd 的 echo 行把 SEHTAGLWhit_C.hex 换成 SEHTAGpair_C.hex。观察 dut 下 start、hat_enable、freeze、hat_valid、finish_op。展开 dut/u_hat/u_hat_par，添加 state、free_index、pool_found_comb、pool_idx_comb。Restart 后先 Run For 5 us，放大第一个 start。state=0 且 hat_enable 为1时接受请求，state=3 且找到有效块时截止。不要把一直为1的 pool_found_comb 单独当作终点。Run All 后在 A5 中核对 accept 和 pool_tick。窗口只用于看波形，正式回传走第一节。
自动 XSim 在 SEHTAG、F1、F8 warmPair C 第1轮另存 allocation.vcd（前8微秒，含首批请求，属于预热样例）。正式事件查 events.csv 和原始日志。若使用 GUI 看近满场景，初始化时间更长，先定位正式快照。不要将窗口截屏代替原始日志。

## 五、D8 复核
XSim 先执行8组自检。进入正式任务后每个模式先自动进行一次 live253，STEP 只对171个主组提示。第1个 RUN 之前会构建 BASE 诊断，可能等待较久。单独看近满波形把 ROM 换成 SEHTAGlive253_C.hex，只有一次测量，不能纳入 full 统计。普通分配用 SEHTAGpair_C.hex。BASE 观察 m0_req、m0_addr、m0_we，链表头以 ELF 符号 head 为准，BASEscatter 手动需补 -testplusarg HEAD=20008000。观察缓存时展开 dut/u_mc_t4，添加 valid、line_oid、gen、hit，核对 dut/src_oid、snap、mc_stall、mc_refill_done、fault_o。注意复位后分配已填入缓存，cold 指无软件预热。全量会自动归档首批分配 VCD 和逐轮日志。手动单波形不计正式成绩。

## D8 新增操作
上述 WATCH 默认是串行对照。看八路回退时在独立新解压目录把 SEHTAG.f 换成 F8.f，串行回退用 F1.f。ROM 仍用 SEHTAG 前缀，换成 SEHTAGnear245_C.hex 或 SEHTAGscatter_C.hex。先看 SEHTAGwarmPair_C.hex 缩短观察距离。展开 d3/dut/u_hat/u_hat_par，观察 fcount8、fslot8、fblock8、fpush8、fpop8、fskip8、state。隔离满后旧对象出队，下一次成功分配才 pop。live253 仅一次队空诊断。独立 WATCH 不会自动交回数据，正式必须走第一节。自动运行增加两组 burst8 模块自检。结果读 Table_IV_D8.csv 与 FIFO8.csv。
