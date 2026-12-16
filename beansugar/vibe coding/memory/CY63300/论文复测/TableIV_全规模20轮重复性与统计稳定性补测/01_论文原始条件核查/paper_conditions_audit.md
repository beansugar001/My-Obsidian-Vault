# SEHTAG 论文 Table IV 原始实验条件核查报告（第一阶段）

- **核查时间**：2026-12-14
- **论文原文**：`D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf`（Section V-D Eq. 10–11，Section VI-A/B，Table IV，第 9–10 页）
- **核查原则**：严格区分「论文原文明确规定」「此前 Table IV 重建实验既有设置」「本轮全规模 20 轮补测新增验证条件」与「论文未说明（标注为未知）」，绝不混淆。

## 一、论文原文 10 项条件逐条核查表

| 编号 | 核查项 | 论文原文明确说明（精确页码/章节） | 论文未说明项（标注未知） | 既有 Table IV 工程设置（2026-12-13） | 本轮全规模 20 轮补测设置（2026-12-14） |
|---|---|---|---|---|---|
| 1 | 每种操作规定执行次数 | **100,000 次受测操作**（p.9 Sec. VI-B: *"followed by 100,000 measured operations"*） | 未区分 9 对象轮询是否恰好 100,000 或 99,999 | 命中 3 项为 `100,000` 次（单轮）；未命中 3 项为 `99,999` 次（`11,111 × 9`，单轮） | 6 项核心各跑满 **20 轮**（命中 `100,000`、历史未命中口径 `99,999`），并独立补测 **精确 `100,000` 次未命中**（`11,111 × 9 + 1`）做双口径直接对照 |
| 2 | 独立重复轮数 | **20 轮独立重复**（p.9 Sec. VI-B: *"The experiment is repeated 20 times"*） | 未说明 20 轮之间是否变化随机种子、输入地址或系统状态 | 仅在缩小规模（`1,000 / 999 / 100`）上跑了 20 轮；全规模 `100,000 / 99,999` 仅单轮 | 每项全规模均独立重新启动 `vvp` 仿真器完整运行 **20 轮**（零复用进程、零复制结果） |
| 3 | 预热次数 | **1,000 次预热迭代**（p.9 Sec. VI-B: *"Each test includes 1,000 warm-up iterations"*） | 未说明未命中场景的预热次数是 1,000 次操作还是 1,000 轮外层循环 | 命中项预热 `1,000` 次操作；未命中项预热 `112 × 9 = 1,008` 次操作 | 保持与历史一致（命中 `1,000` 次、未命中 `1,008` 次），并在被动监视器中逐轮实测记录预热阶段 `wu_mc_hits / wu_mc_misses / wu_mc_refills` |
| 4 | CPU 及缓存配置 | 单核 Tinyriscv RV32IM 裸机 Machine 模式；4-bit 标签、256 项 HAT、8 项 MetaCache（2R1W + Eq. 11 混合仲裁）、8 项隔离队列、4 项 recent-free 表（p.9 Sec. V-D, VI-A） | 未公开最终 FPGA 版完整 RTL（开源仓库 `hat_enable=0` 且无 8 项 MetaCache/LDMeta 接入）；未说明 Zynq 内存总线等待周期细节 | 完整 CPU 修订核：`tinyriscv + 原仓未改动 rib.v + 64KB ram.v + 256 项 HAT + Rev4 封装 + 8 项全相联 LRU metacache_t4` | **100% 逐字节复用**历史已验证的 25 份 Table IV RTL 文件（SHA-256 核验一致），零修改 RTL |
| 5 | 编译优化等级 | `-O2 -march=rv32im -mabi=ilp32`（p.9 Sec. VI-A） | 未公开 `instruction_latency` 完整真实固件源码（开源仓库版仅含空壳 stub 且引不存在 CSR） | `riscv-none-embed-gcc 8.3.0 -march=rv32im -mabi=ilp32 -O2 -nostdlib -nostartfiles -Wl,-Ttext=0x0` | 完全沿用同一编译器、同一参数与同一汇编内核 |
| 6 | 计时起点与终点 | 关闭 UART 输出；扣除空循环周期后除以操作数；安全停顿独立统计；RTL 用于核验 MetaCache 与提交抑制（p.9–10 Sec. VI-B） | 未明确说明 Table IV 主表数字来自 Zynq FPGA 实跑还是 XSim/Verilator 仿真；未公开计时器具体 CSR 编号与边界指令位置 | 汇编架构标记写入 `x31=1..2`（空循环）、`x31=3..4`（实测循环）触发被动周期监视器，同时独立采集 `sec_stall_cnt` 与 `non_sec_stall_cnt` | 沿用同一 `x31` 架构标记边界；在测试台被动新增 `mc_refills`、`retired_insts`、`wu_*` 及扩展 X/Z 监测（零修改 RTL 与被测固件） |
| 7 | 是否扣除空循环 | **明确扣除空循环**（p.10: *"subtracting the empty-loop cycle cost from the measured cycle count and normalizing by the number of executed operations"*） | 未公开空循环汇编实现及循环展开倍数 | 同外层迭代次数的精确空循环（`addi t0,t0,-1; bnez t0,10b`）逐轮实测并扣除 | 保持同一空循环扣除方法，并另立 `12_BASE与空循环对照` 与误差分析验证不扣/边界偏移影响 |
| 8 | 是否计入初始化与缓存回填 | 预热（1,000 次）在测量之前完成，不计入正式测量；正式测量区间内发生的 MetaCache 未命中 HAT 回填停顿**计入**测量周期与安全停顿（p.9–10） | 命中场景中为何仍有 `0.1 cyc/op` 安全停顿及 `LDMeta/miss` 为何 `5.2`（`Sec.stalls=3.2`）未在文中给出逐周期分解 | 预热与 `HALLOC` 初始化位于 `x31=1` 之前；测量区间内真实 3 阶段硬件回填 FSM 计入 `meas_cyc` 与 `sec_stall_cnt` | 除保持主口径外，在第 7 阶段新增冷启动（`wu=0`）、不同预热/规模与含初始化对照单变量实验，定量评估各因素对小数周期的贡献 |
| 9 | 平均值计算方法 | 总净周期 ÷ 执行操作数，且 20 轮重复后报告均值为 1 位小数（p.10 Table IV） | 未报告 20 轮标准差、最小/最大值、P95/P99，也未说明是对 20 轮均值再平均还是合并 200 万次操作总周期再平均（等长轮次下二者数学等价） | 主表按 `net_cyc / n_ops` 报告 4 位小数；小规模 20 轮报告均值/中位/最小/最大/P90/P95/P99/标准差/95% CI | 本轮对全部 20 轮全规模实测分别计算均值、最小、最大、中位数、标准差、变异系数、轮均值 P95/P99，并明确区分「轮均值分布」与「单条指令延迟分布」 |
| 10 | BASE 与 SEHTAG 对照方式 | 同一 Tinyriscv RV32IM、同一 ISA、同一编译选项、同一内存布局；BASE 关闭/移除 SEHTAG 扩展（p.9 Sec. VI-A） | Table IV 中 `LDMeta/hit`、`LDMeta/miss` 对应 BASE 为 `N/A`；`Checked load/store` 未分别单列 Load 与 Store 行（合并为一行 `2.0 / 2.1 / 5.1`） | 同一 RTL + `rib.v` + `ram.v`，编译 `-DBASE_MODE` 跑普通 `LW`/`SW`；LW 与 SW 严格分测；历史 BASE 仅跑 `10,000 / 9,999` 单轮 | 本轮将 BASE 的 Load/Store 命中（`100,000`）与未命中访问序列（`99,999` 与 `100,000`）同样补齐至**全规模独立重复对照**，实现与 SEHTAG 严格同规模配对 |

## 二、本轮聚焦的 Table IV 六项核心指标（论文原文值）

| 序号 | Table IV 论文行 | 论文 BASE (cyc/op) | 论文 SEHTAG (cyc/op) | 论文 Extra (cyc/op) | 论文 Sec. stalls (cyc/op) | 本轮拆分实测项 |
|---:|---|---:|---:|---:|---:|---|
| 1 | `LDMeta / hit` | N/A | `2.0` | N/A | `0.1` | 实验 01：`LDMeta` 缓存命中（`100,000` × 20 轮） |
| 2 | `LDMeta / miss` | N/A | `5.2` | N/A | `3.2` | 实验 02：`LDMeta` 缓存未命中（`99,999` × 20 轮 + 精确 `100,000` 补测） |
| 3 | `Checked load/store / hit` | `2.0` | `2.1` | `0.1` | `0.1` | 实验 03：受检 `Load` 命中（`100,000` × 20 轮）+ 实验 04：受检 `Store` 命中（`100,000` × 20 轮）+ BASE 同规模对照 |
| 4 | `Checked load/store / miss` | `2.0` | `5.1` | `3.1` | `3.0` | 实验 05：受检 `Load` 未命中（`99,999` × 20 轮 + 精确 `100,000` 补测）+ 实验 06：受检 `Store` 未命中（`99,999` × 20 轮 + 精确 `100,000` 补测）+ BASE 同规模对照 |
