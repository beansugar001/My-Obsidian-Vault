# 表 V / VI 共同执行说明 · HW9
先看 role 文件确认本包任务，再读 TASK.md。两包可独立运行。只做 Vivado 离线分析，不接板，不生成下载文件。所有正式数据来自 out/run_...。history 仅供解析器自检，禁止当成本轮结果。

## Windows 操作
1. 解压到短英文无空格目录如 D:\HV 或 D:\HVI。安装 Python 3.10+ 和 Vivado 2022.2 的 Zynq-7000 支持。在 cmd 调用本机 Vivado 安装目录下 settings64.bat 后，用 where python、where vivado.bat 确认路径。器件 xc7z020clg400-1。请预留数 GB 以上空间，避免休眠，正式布线可能耗时数小时以上。不要并行重复跑相同 CPU。
2. CHECK.cmd 验证输入清单、Vivado 和器件。许可实际以综合日志为准。SMOKE.cmd 展开工程，V 另做 BASE_CORE 综合，VI 检验错误交接包被拒。两包读取历史真实报告检验解析。每步执行 echo %ERRORLEVEL%，非零立即 COLLECT.cmd，发回 RETURN 压缩包及异常说明。短测通过也先 COLLECT 回传，不能用冒烟数据填论文。
3. V 同学先 RUN.cmd，先跑 BASE_CORE、SEHTAG_CORE，再 BASE_SOC、SEHTAG_SOC。out 下本次 run_数字 目录内出现 core_handoff.zip 即可单独复制给 VI，无需等 SoC。等所有步骤退出再 COLLECT.cmd。若只有部分成功，发还现有证据，禁止补零。
4. VI 同学优先把 V 的 core_handoff.zip 原名放 main.py 旁，再 RUN.cmd。会核对 Vivado 版本、两颗核、器件、源码清单、宏、约束、脚本、实现阶段和各文件 SHA-256，再从原始报告复算 LUT 与 FF，对照 V 导出记录。导入不重跑实现。不匹配立即停止，保留错误，不能改 manifest。未拿到交接包可独立 RUN，但须先商量避免重复；无包会重新跑两核，交叉核验为 pending。最后 COLLECT.cmd。
5. 只收 last 指向的最近一次。另起任务前先回传。中断后保持相同输入和工具，cmd 设置 set CY_RESUME=run_原数字 后 RUN.cmd，会备份原目录并核对已完成阶段哈希，未完成阶段从该组起点重跑。主动重跑需 set CY_NEW_RUN=1。全规模及断点恢复未作全流程验收。不要混用不同机器目录。提交系统、版本、硬件配置、耗时及异常说明，不附许可文件。

## 依据和限制
- 论文 VI-A/C 及表 V、VI。共同锁定 10 ns、4线程、默认综合，AltSpreadLogic_high 布局，AggressiveFanoutOpt 物理优化，Explore 时序驱动布线，不引入 SAIF。封装和速度档为本地选择。无外部 IP，build.tcl 从清单创建内存工程。未取得作者原始 XPR。author 内是公开代码的文本对照，不参与编译。
- BASE 为历史 B2 清洁核，防护为 R7 修复核，采用 IV9 串行配置，未引入 IV9 仿真专用 CSR 读口。256 槽、64 字节间距，MetaCache 8 项。HAT_ALLOC_MODE=0 和 HAT_MATCH_MODE=0 对应分配和释放/验证逐槽查询，宽度宏 8 在串行分配中不生效。组合元数据查询仍保留编号和范围匹配；缓存按地址范围命中。作者公开 mcu_memory_security.v 有逐槽 SEARCH 和独立范围查询；公开 tinyriscv.v 将 hat_enable 固定为零。保留修复后的接入，不能据此声称等同论文完整 PID 逻辑或作者最终网表。没有使用 R8 分组复制或按结果挑选策略。
- V 系统为 soc/full.v 重建 OOC，CPU、RIB、16 KiB ROM、64 KiB RAM、GPIO、UART、SPI、timer；同一外壳用于两组。作者公开系统另有 UART debug 和 JTAG，边界并不完全相同。外设端到端未验。不要把整核当系统。scope.csv 和 *.lst 保留边界。检查 audit.txt、synth_h.rpt、hierarchy.rpt，核对是否优化移除。黑盒导致综合验收失败。
- 主表使用 route 阶段 Slice LUTs 与 Register as Flip Flop；Slice Registers、逻辑/存储 LUT、DSP、BRAM 分列。LUT 层次行含子层级。VI 中 u_seu 是 SIEU 候选，u_hat 包含队列。缺失或共享层级标 review，不能按总差额分摊。module_power.csv 是报告层次动态功耗，不能直接充当模块增量。整核采用 vectorless 总功耗，环境与置信度见 power_settings.csv，开关活动为同版本工具默认值。
- timing.csv 保存 WNS、TNS、WHS、THS、DRC、约束缺口、完全布线统计。仅对 core 同钟10 ns单周期、无内部漏约束且保持通过的路径给出内部推算 1000/(10-WNS)。核外延迟未约束时主表 Fmax 保留 review。负裕量表示未达标，不能把估值当实际频率。复核原始时序报告和 DRC 后再引用。历史 R7 Quick 与本版不是同配置。

