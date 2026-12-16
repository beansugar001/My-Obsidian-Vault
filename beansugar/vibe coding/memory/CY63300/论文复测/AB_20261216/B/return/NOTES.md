# 角色 B 回传说明

## 0. 结论摘要

- 角色 B 的 11 项默认实现、候选 CPU/SoC 两项实现、ref/share/candidate 共 6 组 SAIF 功耗分析已完成；离线表 XIV **84/84**、表 VIII **16/16** 完成。
- **所有实现都没有达到 100 MHz 时序目标**；V7 系列仍有负 WNS，且存在一个预存的组合逻辑环（`flat` 为 4 个）。不能把这些结果写成时序闭合或上板实测。
- 候选 RTL 只修改 `fpga/rtl/candidate/ex.v`：把同一执行级中重复的移位/右移掩码网络合并为共享网络。CPU 相对 ref：LUT 8092→7943（**−149，−1.84%**），FF 6845→6844（**−1，−0.01%**），WNS −4.466→−3.738 ns（**+0.728 ns**），BRAM/DSP 不变。SoC：LUT 8166→7927（**−239，−2.93%**），FF 6816→6814，WNS −7.857→−7.420 ns（**+0.437 ns**）。这是可验证但有限的面积/时序改善，不是时序达标，也不是通过牺牲容量或增加 BRAM/周期换来的。
- **没有做实体功耗测量**，没有连接板卡、烧录或运行 NVR。50 MHz SAIF 只是本地同频估算。

## 1. 系统、工具与执行范围

| 项目 | 本次记录 |
|---|---|
| 系统 | Windows 11 家庭版中文版，10.0.26300，AMD Ryzen 9 7945HX（16 核/32 线程），15.69 GB RAM |
| Python | 3.14.7（`C:\Users\learner\DLclassMiniconda\python.exe`；包要求 3.10，环境未找到 3.10。未使用 `-O`） |
| GCC | 16.2.0（`D:\programs\w64devkit\w64devkit\bin\gcc.exe`） |
| Icarus Verilog | 12.0（`C:\iverilog`，PATH 原先没有；本次安装后使用） |
| Vivado / XSim | **2025.2**（`D:\Vivado\2025.2`）；论文/历史参照为 2022.2，但本任务不要求安装 2022.2，按 README “其他版本单列”处理。器件 xc7z020clg400-1 可选并成功综合、布局布线 |
| 执行时间 | 自动实验约 2026-12-15 21:00:57–23:35:38（+08:00，含中途重跑）；2026-12-16 10:35 重跑 check 成功；pack 另行生成 |

**版本口径**：本机只有 Vivado 2025.2，因此全部 FPGA 数字按 **2025.2 单列结果**交付；任务和用户已确认论文的 2022 版本不是必须安装的运行条件。与 2022.2 历史/论文的数值差异保留版本标注，不能把 2025.2 数字冒充 2022.2。相对 2022.2 历史（BASELINE.md/history.csv）的 LUT/FF 差多在 ±1% 内，WNS 有约 0.3–0.5 ns 的版本差，仅作对照。表 XIV/表 VIII 用 Python 3.14.7 与 Icarus 12.0，未依赖 Vivado。

**预检**：第一次 `python team.py check` 已读到 “checked original inputs”，并找到 Python/iverilog/vvp/gcc/vivado/xvlog/xelab/xsim，但在 `vivado -version` 子进程处失败（2025.2 打印版本后返回退出码 1，`team.py` 使用 `check=True`）。失败原文保留在 `out/extra/preflight_check.txt`。随后未改 `team.py`、未改器件/约束，只在 PATH 前加入一个兼容包装脚本，把 `vivado -version` 这一信息性调用的退出码规范为 0，其它 Vivado 调用原样转发；重跑 `python team.py check` 退出码 0，快速回归输出 `REG_SUMMARY ... mc_sehtag pass=1` 并打印 `PREVIEW READY - design not elaborated; check MISSING tools`。成功记录在 `out/extra/check_console_20261216.log`、`out/extra/vivado_2025_2_version_wrapper.txt`。完整 `run`/`power` 另外全部成功。

**中断/重跑**：第一轮矩阵在 `soc_ref` 综合过程中因会话/工具中断，已把该半成品连同首轮日志移到 `interrupted/soc_ref_20261215_2125/`，随后从头重跑 `soc_ref` 成功。首轮日志另复制为 `out/extra/soc_ref_interrupted_console.log`。这不是 RTL/工具报错，失败项没有计入完成。

## 2. 资源归属与基线证据

先读 `fpga/ref/v7_xil_cpu_util_impl_hier.rpt`。提供的 2022.2 V7 整核共 **8082 LUT / 6847 FF / 1 BRAM / 4 DSP**，顶层 direct 行为 `(tinyriscv)` 的 **2487 FF**；括号行是模块自身，下面缩进的实例是子层，不能重复相加。顶层 direct + 各子层 FF 恰好为 6847。

| 层级（2022.2 基线） | LUT | FF | BRAM | 说明 |
|---|---:|---:|---:|---|
| tinyriscv 总计 | 8082 | 6847 | 1 | 顶层 |
| (tinyriscv) 自身 | 24 | 2487 | 0 | 不能算成 HAT |
| u_bnbcache | 580 | 1057 | 0 | 缓存栈/BnB 状态，最大子层 FF 来源 |
| u_ldptr | 254 | 414 | 0 | 指针状态 |
| u_mc_t4 | 538 | 428 | 0 | MetaCache |
| u_hat | 737 | 402 | 1 | HAT 只占 5.9% FF、9.1% LUT |
| u_id_ex | 3776 | 391 | 0 | 含被吸收的译码/读出组合逻辑 |
| u_fnld / u_fnst | 492 / 105 | 410 / 204 | 0 | 其它安全状态 |
| u_regs / u_if_id / u_csr_reg | 175 / 669 / 129 | 128 / 88 / 352 | 0 | |

**归属结论**：额外 5772 FF（6847−base_clean 1075）不是“全部 HAT 引起”。HAT 仅 402 FF；bnbcache 1057、ldptr 414、mc 428、fnld 410、fnst 204 等各自占显著份额，顶层自身还有 2487 FF。本机 2025.2 ref 的层级归属几乎相同：总 8092/6845，顶层自身 2487 FF，u_hat 735/402/1 BRAM，u_mc_t4 551/428，u_bnbcache 594/1057，u_ldptr 247/415，u_id_ex 3821 LUT/360 FF。整核层级里的模块计数与独立综合的模块计数边界不同，不能直接拿论文表 VI 的独立 HAT/MetaCache LUT/FF 对照。

## 3. 默认实现矩阵

所有行的目标时钟都是 100 MHz（10 ns）。下表的动态/静态/总功耗是 `power.rpt` 的 **100 MHz 默认活动估算**（无 SAIF，Medium confidence，未匹配网数字段 NA），不是 SAIF 或实体测量。所有行的 Icarus 回归均为 CRC32/AES/HAT/MetaCache 四组通过，faults=0、xz=0；所有行四组功能回归结果相同。日志/报告各在 `out/<任务>/`，`result.json` 是机器汇总，`reg.json` 是回归汇总。

### 3.1 CPU 顶层实现（CPU 表单列）

| 任务 | 回归 | WNS (ns) | TNS (ns) | WHS (ns) | THS (ns) | LUT | FF | BRAM | DSP | 动态/静态/总 W | 相对 ref 的变化 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| ref | 4/4 | -4.466 | -14775.992 | 0.057 | 0.000 | 8092 | 6845 | 1 | 4 | 0.043/0.103/0.146 | 基线 |
| base (BASE) | 4/4 | -6.620 | -1617.171 | 0.104 | 0.000 | 2937 | 1072 | 0 | 4 | 0.013/0.103/0.116 | 不同设计；较 ref LUT −5155/−63.70%，FF −5773/−84.34%，WNS −2.154 ns |
| share | 4/4 | -4.466 | -14775.992 | 0.057 | 0.000 | 8092 | 6845 | 1 | 4 | 0.043/0.103/0.146 | 与 ref 完全相同；`-resource_sharing on` 未改结果 |
| flat | 4/4 | -7.214 | -33259.398 | 0.035 | 0.000 | 8124 | 6840 | 1 | 4 | 0.043/0.103/0.146 | LUT +32/+0.40%，FF −5/−0.07%，WNS −2.748 ns；组合环由 1 增至 4 |
| share_h64 | 4/4 | -3.851 | -12523.286 | 0.055 | 0.000 | 7669 | 6624 | 1 | 4 | 0.043/0.103/0.146 | LUT −423/−5.23%，FF −221/−3.23%，WNS +0.615 ns |
| share_h128 | 4/4 | -3.819 | -12619.163 | 0.057 | 0.000 | 7651 | 6708 | 1 | 4 | 0.041/0.103/0.144 | LUT −441/−5.45%，FF −137/−2.00%，WNS +0.647 ns |
| share_h512 | 4/4 | -3.781 | -13335.508 | 0.057 | 0.000 | 8639 | 7125 | 1 | 4 | 0.045/0.103/0.148 | LUT +547/+6.76%，FF +280/+4.09%，WNS +0.685 ns |
| share_m4 | 4/4 | -3.769 | -9932.888 | 0.031 | 0.000 | 7597 | 6656 | 1 | 4 | 0.041/0.103/0.144 | LUT −495/−6.12%，FF −189/−2.76%，WNS +0.697 ns |
| share_m16 | 4/4 | -4.994 | -16949.969 | 0.056 | 0.000 | 8980 | 7231 | 1 | 4 | 0.046/0.103/0.149 | LUT +888/+10.97%，FF +386/+5.64%，WNS −0.528 ns |
| candidate | 4/4 | -3.738 | -9554.698 | 0.052 | 0.000 | 7943 | 6844 | 1 | 4 | 0.043/0.103/0.146 | LUT −149/−1.84%，FF −1/−0.01%，WNS +0.728 ns |

说明：share_h64/h128/512 是 HAT 容量 64/128/512、固定缓存 8 项；share_m4/m16 是 HAT 固定 256 项、缓存 4/16 项；share/ref 对应 HAT 256 + 缓存 8。share_h128 的 LUT 略低于 h64 属综合映射的小幅非单调，表 XI 的总体斜率仍向上；所有 WNS 均为负，不能把相对 ref 的改善写成达标。

### 3.2 含 ROM/RAM/RIB 的 SoC 实现（与 CPU 分表）

SoC 包装引入本地 ROM/RAM/RIB，BRAM 从 1 增为 21。SoC 自动回归仍是 CPU 顶层四组（脚本行为），不是 SoC 外部存储接口的全功能验证。

| 任务 | 回归 | WNS (ns) | TNS (ns) | WHS (ns) | THS (ns) | LUT | FF | BRAM | DSP | 动态/静态/总 W | 相对 soc_ref 的变化 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| soc_ref | 4/4 | -7.857 | -28047.637 | 0.117 | 0.000 | 8166 | 6816 | 21 | 4 | 0.089/0.105/0.194 | 基线 |
| soc_share | 4/4 | -7.857 | -28047.637 | 0.117 | 0.000 | 8166 | 6816 | 21 | 4 | 0.089/0.105/0.194 | 与 soc_ref 完全相同 |
| candidate_soc | 4/4 | -7.420 | -25707.105 | 0.048 | 0.000 | 7927 | 6814 | 21 | 4 | 0.088/0.105/0.193 | LUT −239/−2.93%，FF −2/−0.03%，WNS +0.437 ns |

soc_ref 相对 CPU ref（不同顶层/边界，仅作参考）：LUT +74/+0.91%，FF −29/−0.42%，WNS −3.391 ns，BRAM +20，默认功耗 +0.048 W。论文表 V 的 system 口径为 13618/4291→15930/6544，本机 soc_ref 的 8166/6816 与论文外设边界不一致，不能把 LUT 差直接解释为优化或退化；这里只报告本地能复现的包装比较。

### 3.3 与论文和 2022.2 历史基线的差距

论文值取 BASELINE.md；历史值为 2022.2 的本地快照。论文偏差均以论文值为分母；本机整体比历史更差时如实给出。

| 项目 | 论文 | 2022.2 历史 | 本机 2025.2 | 本机相对论文 / 历史 |
|---|---:|---:|---:|---|
| CPU 最低/最高 LUT/FF（表 V） | 2660/974 → 5004/3075 | base_clean 2957/1075；V7 8082/6847 | base 2937/1072；ref 8092/6845 | base LUT +277/+10.41%，FF +98/+10.06%；ref LUT +3088/+61.71%，FF +3770/+122.60%；相对历史均约 −1%~+0.1% |
| SoC LUT/FF | 15930/6544（最高档） | s03 8151/6821 | soc_ref 8166/6816 | 边界不同；相对历史 +15/+0.18%、−5/−0.07% |
| V7 时序 WNS | 论文给出 104 MHz 版本，未给 10 ns WNS | −3.964 ns（100 MHz） | −4.466 ns（100 MHz） | 本机比历史差 0.502 ns；均为负 |
| Base Clean 时序 WNS | — | −6.145 ns | −6.620 ns | 本机比历史差 0.475 ns；均为负 |
| 默认 100 MHz 功耗（V7） | 0.145→0.177 W（论文口径不同） | 0.150 W | 0.146 W | 本机比历史 −0.004 W/−2.67%；不是 SAIF，不是实体功耗 |
| HAT / MetaCache 独立模块 | 647/558、422/380 | 756/403、912/780 | 未做独立综合；整核层级 u_hat 735/402、u_mc_t4 551/428 | 边界不同，不直接比较 |

### 3.4 表 XI、XIII 容量对照（同一 share 策略）

**表 XI：缓存固定 8 项，HAT 容量四档**

| HAT 容量 | 本机 LUT | 本机 FF | 论文 LUT | 论文 FF | 本机相对论文 LUT / FF |
|---:|---:|---:|---:|---:|---|
| 64 | 7669 | 6624 | 4514 | 2623 | +3155/+69.89%，+4001/+152.54% |
| 128 | 7651 | 6708 | 4683 | 2780 | +2968/+63.38%，+3928/+141.29% |
| 256 | 8092 | 6845 | 5004 | 3075 | +3088/+61.71%，+3770/+122.60% |
| 512 | 8639 | 7125 | 5631 | 3657 | +3008/+53.42%，+3468/+94.83% |

本机四档与 2022.2 历史四档（7634/6621、7644/6695、8082/6847、8670/7118）相比，LUT/FF 差均在约 ±0.5% 内；论文值明显低，除工具/边界差异外也与论文未给出完整约束一致，不能据此声称算法或实现等价。

**表 XIII：HAT 固定 256 项，缓存容量三档**

| 缓存容量 | 本机 LUT | 本机 FF | 论文 LUT | 论文 FF | 本机相对论文 LUT / FF |
|---:|---:|---:|---:|---:|---|
| 4 | 7597 | 6656 | 4825 | 2873 | +2772/+57.45%，+3783/+131.67% |
| 8 | 8092 | 6845 | 5004 | 3075 | +3088/+61.71%，+3770/+122.60% |
| 16 | 8980 | 7231 | 5366 | 3458 | +3614/+67.35%，+3773/+109.11% |

本机三档相对历史（7653/6658、8082/6847、8956/7236）为 −56/−2、+10/−2、+24/−5；与容量增长方向一致。**所有 11 项和候选都在 100 MHz WNS<0；上述面积/频率差不是时序达标前提下的结果。**

## 4. 功耗（默认估计 vs 50 MHz SAIF vs 实体）

`fpga` 的默认 `power.rpt` 已在第 3 节列出。下表为 `python team.py power ref share candidate` 得到的 **50 MHz** 功能网表 SAIF 估算（`power50.rpt`，网表为对应 100 MHz 已布线设计 + 20 ns 时钟重建）。

| 设计/刺激 | 时钟 | 匹配网数 | 覆盖率 | 置信度 | 静态 W | 动态 W | 总 W | 仿真周期/命中/未命中 | timing50 WNS (ns) |
|---|---:|---:|---:|---|---:|---:|---:|---|---:|
| ref / hat_sehtag | 50 MHz | 13050/17706 | 74% | High | 0.103 | 0.027 | 0.130 | 2064 / 160 / 32 | -0.959 |
| ref / mc_sehtag | 50 MHz | 13050/17706 | 74% | High | 0.103 | 0.020 | 0.123 | 7026 / 256 / 650 | -0.959 |
| share / hat_sehtag | 50 MHz | 13050/17706 | 74% | High | 0.103 | 0.027 | 0.130 | 2064 / 160 / 32 | -0.959 |
| share / mc_sehtag | 50 MHz | 13050/17706 | 74% | High | 0.103 | 0.020 | 0.123 | 7026 / 256 / 650 | -0.959 |
| candidate / hat_sehtag | 50 MHz | 13006/17566 | 74% | High | 0.103 | 0.027 | 0.130 | 2064 / 160 / 32 | +6.262 |
| candidate / mc_sehtag | 50 MHz | 13006/17566 | 74% | High | 0.103 | 0.021 | 0.124 | 7026 / 256 / 650 | +6.262 |

- 6 组 XSim 均输出 `SAIF_SIM_DONE pass=1 ... faults=0 half_ns=10`，`coverage.txt` 为 74% of nets annotated；`console.log`/`xsim.log` 无 fatal/错误。默认 100 MHz 报告是 Medium confidence，且没有 SAIF 匹配网数（NA）。
- 候选相对 ref 的功耗：100 MHz 默认同为 0.146 W；50 MHz SAIF HAT 同为 0.130 W，MC 由 0.123→0.124 W（+0.001 W，约 +0.81%）。没有证据支持候选有功耗收益；这可能是不同网表活动与映射的差异，不应解释成显著功耗变化。
- 本地 HAT 刺激为 160 命中/32 未命中、2064 周期，MetaCache 为 256/650、7026 周期，都是 50 MHz 功能网表活动，不是论文工作负载、不是板级活动，也不验证实际时序。论文/历史默认功耗口径不同，不能与本表混算。
- **实体功耗：未做。** 按任务要求未连接板卡、未烧录；因此不能给出论文式实体功耗比较。

## 5. 候选 RTL 修改、验证和代价

**目标与修改**：选择执行级 `ex.v` 中重复的移位数据选择逻辑。原 RTL 分别实现 SR/SRI 的右移（两个移位器）、两个 32 位右移掩码、SLL/SLLI 的左移（两个移位器），同一时刻按 opcode 只用其中一组。候选改为：

- `shift_amount` 按 opcode 在 `reg2_rdata_i[4:0]`（R 型）与 `inst_i[24:20]`（I 型）间选择；
- 一个 `shift_right`、一个 `shift_right_mask` 和一个 `shift_left` 供 SRI/SRAI、SR/SRA、SLLI/SLL 共用；
- SLL 的输入仍保持为 `op1_i`，SLLI 仍保持 `reg1_rdata_i`；右移仍取 `reg1_rdata_i`，算术右移的符号扩展仍取 `inst_i[30]` 和 `reg1_rdata_i[31]`。

没有改变任何存储、复位、保护位、容量、指令语义或流水级。`out/extra/candidate_ex_diff.txt` 是完整 diff；补充测试 `out/extra/shift_tb.v` 直接实例化 `ex`，对 4000 个确定性随机向量（SLL/SLLI/SRL/SRLI/SRA/SRAI，且 R 型 SLL 故意令 `op1_i` 与 `reg1_rdata_i` 不同）检查结果；原版和候选均输出 `vectors=4000 mismatches=0 hash=af822b4c`、`SHIFT_TB PASS`。

**功能验证**：candidate 和 candidate_soc 的 CPU 四组回归均通过，结果与 ref 相同（CRC32 `0xcbf43926`、AES `0x3925841d`、HAT `0x00022920`、MC `0x00001040`；HAT 命中/未命中 160/32，MC 256/650；faults=0、xz=0）。未新增流水级，所以没有流水级测试需求；仍只覆盖这四个程序和一组定向移位测试，不是完整 ISA/形式等价证明。

**实际代价**：候选与 ref 同为 100 MHz、BRAM 1、DSP 4；CPU 无新增流水周期，四组 `csr_cyc` 完全相同；WNS 改善约 0.728 ns，WHS 0.057→0.052 ns（仍正）；默认功耗不变，50 MHz SAIF MC +0.001 W。SoC 同 BRAM 21，WNS 仍 −7.420 ns。**没有用增加容量、删除保护位、增加 BRAM 或降低时钟目标来换 FF**；FF 本身也基本不变（−1/−2）。

**结论边界和未覆盖项**：LUT/时序结果是在 2025.2、当前 OOC 约束、rebuilt hierarchy 和现有工具优化下观察到的；候选没有修复预存组合环，也没有达到 100 MHz。工具版本差异、组合环被不同方式切断、布线全局优化都会影响 WNS 归因；应把候选看作局部共享逻辑的面积/时序实验，而不是已签核的优化。尚未做：完整 ISA/外部存储 SoC 仿真、形式等价、板级测量。

## 6. 报告质量、组合环与异常

- 所有运行 `route.rpt` 显示 fully routed nets = routable nets（ref 13751/13751，candidate 13593/13593，candidate_soc 13603/13603，soc_ref 13841/13841），`# of nets with routing errors = 0`；`drc.rpt` 无 Error，但有 **1 个 Critical Warning：`LUTLP-1` Combinatorial Loop Alert**（ref/share/candidate 等 V7 系），`flat` 的时序报告识别到 4 个组合环。`base` 没有组合环。
- `timing.rpt` 的 `check_timing` 显示 no_clock=0、unconstrained_internal_endpoints=0、loops=1（flat 为 4）；`hold.rpt` 的最小裕量为正。但组合环是严重异常：提供的 2022.2 V7 报告同样有 1 个环，`base_clean` 为 0；它来自 HAT 查询逻辑经 `u_hat`/`u_id_ex` 的反馈路径，不是 flop，也不是本次引入。
- 为防止只看总结而漏掉组合环路径，额外对 `out/ref/routed.dcp` 直接 `report_timing -to u_id_ex/reg2_rdata_ff/qout_reg[7]/D`：100 MHz slack 为 **−10.959 ns**，比 summary 的 WNS −4.466 ns 更差；候选对应 HAT 路径直接报告为 **−1.841 ns**。证据：`out/extra/ref_unreported_loop_path.rpt`、`candidate_loop_path_from_hat.rpt`。因此 summary WNS 不能完整代表所有环路径，**任何人都不能据此声称时序闭合**；候选改善部分是真实网表结果，但需要先消除组合环后再做签核。
- 50 MHz `timing50.rpt` 由已布线 100 MHz DCP 上重建 20 ns 时钟得到：ref/share WNS −0.959 ns，candidate +6.262 ns。它们不是独立的 50 MHz 实现，且组合环处理会改变路径排序；仅作功耗同频上下文，不能替代 100 MHz 时序结论。 
- `flat` 的相对 ref 变化为 LUT +32、FF −5、WNS −2.748 ns，组合环由 1 增至 4；资源共享 `share`/`soc_share` 与各自基线完全相同，说明本次工具未识别出额外可共享资源。它们均不构成面积/时序优化。
- 预检第一次失败（`vivado -version` 退出码）已通过只规范该信息性退出码的兼容包装解决，重跑 check 成功；失败和成功两份日志都在 `out/extra/`。首轮 `soc_ref` 中断和 `flat` 的 4 个组合环也在 `out/extra/` 记录；中断项已重跑并从 final pending 中消失。

## 7. 离线：表 XIV 与表 VIII

### 7.1 表 XIV 完整 CPU（角色 B，84 组）

`python team.py offline` 完成 smoke 4/4、full **84/84**、failures=0；输入清单校验通过（`inputs` 摘要 `b25d7837…`），Python 3.14.7、Icarus 12.0。每组均独立启动 vvp；12 个乱序种子全部报告，未挑选种子。证据：`offline/return_B_full.zip`（含每组日志、`results.csv`、`info.json`、命令和哈希）与 `out/extra/offline_summary.txt`。

| 容量 | 策略 | 命中率均值 | 命中率范围 | CPU 净周期均值 | 命中率相对论文 B | 周期相对论文 B |
|---:|---:|---:|---|---:|---:|---:|
| 4 | P3 | 63.9456% | 59.52–83.33% | 3.0816 | −1.0544 pp | −0.0684 |
| 4 | P4 | 69.8129% | 66.67–83.33% | 2.9056 | +4.8129 pp | −0.2444 |
| 8 | P3 | 73.5544% | 66.67–83.33% | 2.7934 | −10.4456 pp | +0.2134 |
| 8 | P4 | 74.0646% | 66.67–83.33% | 2.7781 | −9.9354 pp | +0.1981 |
| 16 | P3 | 100% | 100% | 2.0000 | 0 pp | −0.1000 |
| 16 | P4 | 100% | 100% | 2.0000 | 0 pp | −0.1000 |

P4−P3 在同一容量、同一访问顺序下配对：命中率差均值 **+2.1259 pp**，范围 0–8.3333 pp，42 对中 18 对非零。论文 B 的命中率/周期为 4 项 65%、8 项 84%、16 项 100%，周期 3.15/2.58/2.10；论文逐笔顺序未知，本结果是重建场景下顺序敏感性的离散分布，不能当作论文置信区间或芯片测量噪声。固定 `round`/`pairs` 也全部在 84 组内；没有把 P3（对照）写成论文场景 A。

### 7.2 表 VIII 离线准备（角色 B，16 组）

`offline/return_B_host.json` 由 `prep/host.py B` 生成；`16 runs, 4 variants verified`。程序编号 11、12、15、16，每项 base 规模 × O1/O2/O3/Os，共 16 次编译执行，全部 rc=0、`status=PASS`、`host_cyc=0`，同一编号四个优化等级校验值/units 一致；编译器 GCC 16.2.0。检查结果：

- 11：checksum `0x00018003`，units 64，aux0 `0x00008001`。
- 12：checksum `0xffffffa0`，units 64，aux0 `0x00000000`。
- 15：checksum `0xffff60d5`，units 160，aux0 `0x00000009`。
- 16：checksum `0xffffe120`，units 160，aux0 `0x00000000`。

SCOPE.md 已限定：FFT/IFFT 只覆盖 64 点（不是论文 512 点）、LPC 只覆盖 160 样本核心（不是完整 GSM 编解码器）；相同校验值不保证算法等同论文，且 PC 周期不能填芯片周期。未运行 A 命令。

## 8. 未完成项、建议与结论

**未完成/不能声称的事**：

1. 全部 FPGA 数据是 2025.2（论文/历史为 2022.2）。README 允许其他版本单列，用户也确认不要求 2022.2，因此这不是缺失项；与历史/论文比较时必须保留版本标注，不能按同一工具版本合并。 
2. 所有 100 MHz 实现均 WNS<0，未达频率目标；V7 系保留预存组合环（DRC critical warning），未修复，不应上板或当作时序签核。 
3. 没有实体功耗、上板、烧录或 NVR 操作；只有 100 MHz 默认估算和 50 MHz SAIF 估算。
4. 表 VIII 只有包内限定规模的功能基线；表 XIV 是 12 个固定乱序的顺序敏感性，不是论文原始轨迹恢复。
5. 候选只做了四组 CPU 回归 + 4000 向量移位测试；没有完整 ISA/SoC 外部存储验证或形式等价；候选仍有组合环。

**已证实**：自动矩阵、离线两包、回归、功耗 SAIF 全部产出了文件；候选在 CPU 和 SoC 上都减少了 LUT、WNS 改善但未闭时序，FF/BRAM/DSP 与容量/工作周期没有代价性变化。 

**推测/下一步**：候选的 LUT 收益应主要来自去掉重复移位网络，但 WNS 的全局变化可能混入组合环断环方式、布局和 2025.2 版本因素；若负责人另有需要，可在 2022.2 重跑对照；在考虑是否保留该共享移位修改前，应单独处理预存组合环（这属于独立 RTL/架构任务，不能在本轮保护逻辑修改中随意加入）。表 XI/XIII 的容量斜率与 2022.2 历史方向一致，均为正增长；论文差距的主因仍需按论文完整边界和约束另作重现。 

## 9. 原始文件索引

- 实现汇总/报告：`out/<任务>/result.json`、`timing.rpt`、`setup.rpt`、`hold.rpt`、`route.rpt`、`drc.rpt`、`hier.rpt`、`synth_hier.rpt`、`power.rpt`、`reg.json`、`console.log`。
- 功耗：`out/{ref,share,candidate}/saif_{hat,mc}/coverage.txt`、`power50.rpt`、`timing50.rpt`、`xsim.log`；汇总 `out/extra/power_summary.txt`、`default_power_summary.txt`。
- 离线：`offline/return_B_full.zip`、`offline/return_B_host.json`、`offline/return_B_smoke.zip`（试跑保留）、汇总 `out/extra/offline_summary.txt`。
- 候选：`fpga/rtl/candidate/ex.v`、`out/extra/candidate_ex_diff.txt`、`out/extra/shift_tb.v`、`out/extra/shift_{candidate,base}.log`。
- 质量/异常：`out/extra/report_audit.txt`、`ref_unreported_loop_path.rpt`、`candidate_loop_path_from_hat.rpt`、`preflight_check.txt`、`check_console_20261216.log`、`vivado_2025_2_version_wrapper.txt`、`soc_ref_interrupted_console.log`。
