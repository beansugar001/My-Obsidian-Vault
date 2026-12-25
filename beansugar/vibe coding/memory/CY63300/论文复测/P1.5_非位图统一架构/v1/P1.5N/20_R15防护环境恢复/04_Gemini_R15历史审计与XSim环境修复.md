# R15 第一阶段｜历史日志审计与 XSim 环境修复

请用中文简述计划后直接执行。此次仅做 A、B 两项，唯一允许运行的仿真是独立纯时钟 tb_clock_probe.v。旧 02、03 任务书仅供查阅，后续工作等用户另行下发。完成或遇到明确阻塞后，归档并停止。禁止启动 HAT、整核、MiBench、综合、布局布线、上板或后台定时任务。保留 RTL、固件、测试台原件和 Word。

## A　只读审计历史记录

- 先读 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\CY63300项目长期记忆_接手必读.md，再看 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测 下的进度表、各表优化策略中 R15 部分和本提示同目录的 01、02、审计与仿真记录.md。按已有索引查原始证据，避免整库转储。
- D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\cy63300自动测试日志 下重点查 11 月 16 日启动与分配及 CPU 合法路径、18 日使能仿真、21 日栈对象登记、12 月 1 日硬件全防护离线及实物记录。对照固件、反汇编、波形或原始输出，记录对象登记、标签写入、CSR 0x803 写入和读回、使能保持区间、合法访问与拒绝时实际提交情况。复核 H1 合法连续写误报与 H2 首次越界写已提交。实物、公开 RTL、本地适配版分别列出。
- 核对 IX13/paired/O2 下 CRC32、AES 编码、Dijkstra、MCF、Libquantum 五组 strict 的 diag.log、diag.trace、program.s、disasm.log。从启动追到第一笔被拒栈写，查 sp 身份是否曾建立，列 PC、指令、地址、标签、req/we、结束状态。追踪不足标待核。
- 对照 C:\Users\24796\Documents\组\R15\R15_0_1 和作者 CY3\Public\SEHTAG-main。静态核查旧 start.S、security_smoke.dis、tb_security_smoke.v 和 RTL 的真实开关来源、复位默认值、BASE_MODE、EX 标签与 HAT 路径、取指 PC=0x30 判定、越界目标核验。列修复建议，留待下一阶段实施。
- 输出历史证据表，每项注明版本、平台、证据文件与行号或波形时间，分别判断开关、实际受检、覆盖、全量完成。缺失值记未知，区分观察和推断。

## B　只修 XSim 运行环境

1. 检查 C、D 盘余量及现有进程。新建 D:\sim\R15_env\<时间戳>，TEMP、TMP 仅对当前进程指向工作目录。对照 D:\sim\R14C_run_20261225_133529.log、D:\sim\R14C\work\formal\runs\S14_T2\xsim.log 和成功启动脚本，核对 R15 的 clock.*、probe.*。记录工具实际路径、版本、命令行、工作目录和关键环境差异。无需重新运行 R14C。
2. 在独立 cmd 批处理用 call 加载 D:\Xilinx\Vivado\2022.2\settings64.bat，核实安装路径，再通过官方 bin 包装器依次 call xvlog.bat tb_clock_probe.v、call xelab.bat tb_clock_probe -s CLOCKPROBE、call xsim.bat CLOCKPROBE -runall。复制原始时钟文件并核对哈希。每步保存日志和退出码，出错即停止该次尝试。禁止直接调用 unwrapped、绕过签名校验、永久改系统环境或重装软件。
3. 若无输出，核查进程树、仿真时间、日志增长、标准输入与 Tcl 退出方式。一次只改变一个条件，记录前后证据。纯时钟诊断若持续 120 秒无进展，保存现场，仅清理能确认属于本次的进程。该限制只适用于本次纯时钟。环境需系统级修改则报告阻塞，仍完成 A。
4. 在两个干净目录各独立运行一次，均须看到 CLOCK_PROBE_PASS edges=10、时间推进至第十个上升沿（按原 TB 为 95 ns，注意输出单位）、$finish 和零退出码。可复现才登记环境通过。若仅新入口可用，原故障原因未定位，照实写明。

## 交付即停止

将审计表、结论、可复用的纯时钟启动脚本、命令、版本、哈希及成功和失败日志保存到 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\CY63300\论文复测\P1.5_非位图统一架构\v1\P1.5N\20_R15防护环境恢复\runs\<时间戳>。同步长期记忆、各表优化策略和测试进度表，保留原有入口。回复审计结论、两次时钟运行结果、修复或阻塞原因、证据目录和晚间建议。防护启动与正式性能仍待另行执行。