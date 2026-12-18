# Table IV D8 | Free FIFO 8
1. 发包人只发 TIV_D8.zip。执行人解压到 D:\TIV_D8 等短英文路径。Windows 64 位，Python 3.10+，Vivado 2022.2，xPack riscv-none-embed GCC 8.3.0-2.3 含 objdump、objcopy 加 PATH。预留数 GB，关闭自动休眠。禁止上板，不需要 100 MHz。不要运行 control 内的对照包。
2. 双击 01_START.cmd。默认 XSim 自动验证 SHA 和工具，8 组 CPU 自检及 2 组队列自检后直接进入 full，171 组 × 20 轮共 3420 次，另有 6 次 live253。可能需要多天。可选 Icarus 12 用 01_START.cmd icarus，续跑与补收也带 icarus，Icarus bin 排在 GCC 前。手动全量按 docs/零基础手动Vivado仿真.md。单组 GUI 和 audit 不计正式结果。
3. 看 results/xsim/FORMAL/full/rounds.csv，单组 20/20 不能提前关。关注 Table_IV_D8.csv、FIFO8.csv、aligned.csv。读 docs/方法与口径.md。异常行只审核历史，启动样本不够十万次。D8 是自主优化，不能代替作者原方案。
4. 看到 SEND 后只交 RETURN/RETURN_IV_D8_xsim_FULL_REVIEW_数字.zip，连同姓名、机器、工具、耗时与异常交回发包人。失败交 FAILED。中断先确认进程停止，03_RECOVER.cmd 交 RECOVER_UNVERIFIED，02_RESUME.cmd 断点续跑。NO_DATA 代表无日志。无 ZIP 发 RETURN/bootstrap.txt 和控制台截图。不要编辑日志或复制单轮。首次运行不要用续跑。保留旧失败。
