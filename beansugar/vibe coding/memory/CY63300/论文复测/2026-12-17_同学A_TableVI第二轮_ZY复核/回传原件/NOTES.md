# 回传记录（角色 A，Table VI 第二轮自动流程）

**姓名或代号、日期、系统、工具版本、运行命令：**

- 日期：2026-12-16；工作目录：`C:\cy\CY_A_VI_1216`（由提供的 `CY_A_VI_1216.zip` 解压）。
- 系统：Windows 11；Python 3.14.7；Icarus Verilog 12.0；Vivado / XSim **2025.2**（器件 xc7z020clg400-1）。包内说明推荐 2025.1，当前机器只有 2025.2，全部结果为 2025.2 单列口径。
- 命令：`python run.py check`（退出 0，`Verified inputs`），随后 `python run.py all`（退出 0）。未使用 `-O`。
- 为适配 2025.2 的 `vivado -version` 非零返回码，PATH 前置了只规范该信息性退出码的兼容包装；其它 Vivado 调用原样转发。未修改 `flow.py`、`run.py`、RTL、测试台或约束。

**完成组、失败组、警告与原因：**

- 四个实现组 `base`、`candidate`、`base_keep`、`candidate_keep` 全部完成，各自四组 CRC32/AES128/HAT/MC 回归均 pass、faults=0、xz=0。
- 所有组的 `route.rpt` 均为 fully routed = routable（base 4062/4062、candidate 13458/13458、base_keep 4009/4009、candidate_keep 12991/12991），routing errors=0；`drc.rpt` 无 Error、无 Critical Warning；`timing.rpt` 的 combinational loop=0、unconstrained_internal_endpoints=0、no_clock=0。
- 自动流程没有产生 `out/errors.txt`（无自动失败组）。
- **验收阻塞：8 组 SAIF 的功能回归虽然都 PASS，但网表注释覆盖率只有 74.7%（base 4148/5552）和 74.4%（candidate 13000/17473），低于 README 要求的 95%。** `power50.rpt` 的置信度显示 High，但注释比例偏低；按 README 不能直接验收功耗/层次数据，需要查明未注释网络后再复核。这里的 74/75% 来自 Vivado 2025.2 的注释统计，不是功能仿真失败。
- 所有组 100 MHz WNS 仍为负；这是目标条件下的结果，不是时序通过或上板结果。
- 第 6 项模块消融未做：输入包中没有 `fpga/rtl/ablation` 目录，且 README 要求主包回传后再人工设计逐模块消融。`out/review.csv` 未完成；在 SAIF 覆盖率未解决前也不应将当前功耗填入最终审查表。

**实现结果（Vivado 2025.2，100 MHz，OOC）：**

| job | 回归 | WNS/TNS (ns) | WHS/THS (ns) | WPWS | LUT | FF | BRAM | DSP | 默认总 W |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 4/4 | -6.620 / -1617.171 | 0.104 / 0.000 | 3.75 | 2937 | 1072 | 0 | 4 | 0.116 |
| candidate | 4/4 | -4.194 / -15464.339 | 0.029 / 0.000 | 3.75 | 7852 | 6779 | 1 | 4 | 0.145 |
| base_keep | 4/4 | -6.672 / -1788.980 | 0.144 / 0.000 | 3.75 | 2901 | 1069 | 0 | 4 | 0.114 |
| candidate_keep | 4/4 | -6.039 / -21720.871 | 0.065 / 0.000 | 3.75 | 8104 | 6083 | 1 | 4 | 0.145 |

上一轮包记录为 base 3035 LUT/1071 FF、WNS -6.657、默认 122 mW；candidate 7887 LUT/6765 FF、WNS -4.827、151 mW。本次数值与上一轮不是同一 Vivado 版本/同一报告快照，仅作追踪。

**TCU / SEU 与顶层 FF 去向及证据：**

- `candidate_keep`（hierarchy none）中 `u_tcu` 为 584 LUT、0 FF；`u_seu` 为 298 LUT、0 FF，均为纯组合逻辑。`candidate`（默认 rebuilt）中二者不再以独立实例出现，被综合/层次处理吸收；不能把它们的 LUT 直接加到默认 candidate 的独立行。
- `candidate` 顶层自有 2413 FF 的构成：元数据数组 FDRE 共 2326 个（version 496、origin 992、extent 496、slot_id 310、has_pid 32），其余顶层 FF 87 个；在 `cells.tsv` 中数组实例为 `version_reg/origin_reg/extent_reg/slot_id_reg/has_pid_reg`。`u_tcu`/`u_seu` 在 keep 组均为 0 FF，所以 **2413 FF 不能归因于 TCU/SEU 寄存器**。
- `candidate_keep` 顶层自有 FF 为 1792，数组 FDRE 降到 1705（origin 403、slot_id 279、has_pid 31，version/extent 不变），其余顶层 FF 仍为 87。即顶层 FF 的 621 位差全部落在元数据数组；candidate 与 candidate_keep 的总 FF 差为 696，其余 75 位来自 u_id_ex（413→341）、u_ldptr（414→413）、u_fnld（410→409）、u_fnst（204→203）的模块边界/寄存器优化。该差异随 `-flatten_hierarchy` 设置出现，不能在没有额外等价性分析时直接称为 TCU/SEU 节省。
- 相关证据：`out/candidate/deep.rpt`、`out/candidate_keep/deep.rpt`、`out/candidate/cells.tsv`、`out/candidate_keep/cells.tsv`、各自 `result.json`。

**各模块归属、共享资源和差额：**

- 默认 candidate 的层级归属（`deep.rpt`，父子不可重复相加）：顶层自身 7 LUT/2413 FF；u_hat 715 LUT/402 FF/1 BRAM；u_mc_t4 560/428；u_bnbcache 565/1057；u_fnld 543/410；u_fnst 129/204；u_id_ex 3766 LUT/413 FF；u_ldptr 165/414；u_regs 175 LUT/128 FF（含 66 LUTRAM）；u_csr_reg 126/352；u_div 377/238；u_clint 83/109；u_ex 48/34；u_if_id 532/72；bridge 53/73；u_pc_reg 18/32。
- keep 组的模块边界更完整：candidate_keep 中 u_tcu 584/0、u_seu 298/0、u_hat 785/402/1 BRAM、u_mc_t4 728/428、u_bnbcache 788/1057；顶层自身 1288 LUT/1792 FF。与默认 candidate 的模块级差主要是层次合并/跨层 LUT 组合与寄存器优化，不能逐项当作独立逻辑改动。
- 共享与未归属逻辑：单个模块行未覆盖的顶层数组、安全控制、流水线及跨层组合逻辑无法在这次自动流程中完全拆分；应视为共享/未归属，不用“整核减基线再减已知模块”直接冒充 Others。

**SAIF 匹配率、不可比项和时钟条件：**

- 时钟/负载：base 使用 `*_base` 固件、candidate 使用 `*_sehtag` 固件；功能网表在 50 MHz 采集 SAIF，100 MHz 为同一 SAIF 重新施加 10 ns 时钟后的估算，不是 100 MHz 实跑。CRC32/AES128 使用同一镜像，可作为优先配对；HAT/MC 两版固件不同，只作负载对照。
- 8 组 XSim 均完成，全部 `SAIF_SIM_DONE pass=1 faults=0 half_ns=10`，结果与回归校验值一致：CRC32 `0xcbf43926`、AES128 `0x3925841d`、HAT `0x00022920`、MC `0x00001040`。base 四组周期 83472/59433/2246/7180；candidate 四组周期 83472/59433/2064/7026。
- 匹配率：base 所有负载 75% (4148/5552，精确 74.7118%)；candidate 所有负载 74% (13000/17473，精确 74.4005%)。`power50.rpt` 报 High confidence，但 **低于 95% 的验收门槛**。
- 50 MHz SAIF 总功耗与同一 SAIF 在 100 MHz 重新约束后的总功耗（W，未取整前来自报告）：

| 设计 | 负载 | 50 MHz 总 | 100 MHz 重新约束总 |
|---|---|---:|---:|
| base | crc32 | 0.129 | 0.133 |
| base | aes128 | 0.121 | 0.125 |
| base | hat | 0.121 | 0.124 |
| base | mc | 0.120 | 0.123 |
| candidate | crc32 | 0.152 | 0.163 |
| candidate | aes128 | 0.143 | 0.155 |
| candidate | hat | 0.130 | 0.140 |
| candidate | mc | 0.123 | 0.133 |

- 同负载、同频率下 candidate−base 的 1000×ΔW：50 MHz 为 crc32 +23 mW、aes128 +22 mW、hat +9 mW、mc +3 mW；100 MHz 重新约束估算为 +30、+30、+16、+10 mW。由于 HAT/MC 两版固件不同且注释覆盖不足，这些是负载/工具条件下的对照，不是最终验收数字；未做实体功耗。
- 层次功耗报告 `power50_deep.rpt`/`power100_deep.rpt` 已生成；candidate 50 MHz mc 深报告中可见 u_bnbcache 0.001 W、u_hat 0.002 W、u_mc_t4 0.001 W、u_id_ex 0.008 W（含 inst_ff 0.006 W），但许多模块在层次功耗表中未单列，需按“共享/未单列”处理，不能按比例补齐。

**消融变更、回归与可比性：**

- 未进行模块消融，无 `fpga/rtl/ablation` 修改；不报告消融配对差值。
- 自动流程本身没有失败组。当前不可验收项是 SAIF 覆盖率低于 95%、100 MHz 时序未通过，以及需要人工完成模块审查/消融。

**输出：** 本文件的更新版本和自动流程报告通过 `python run.py pack` 生成 `RETURN_A_VI_20261216_*.zip`；原始路径 `out/status.csv`、各组 `result.json`/`timing.rpt`/`route.rpt`/`drc.rpt`/`hier.rpt`/`deep.rpt`/`cells.tsv`、`saif_*/coverage.txt`、`saif_*/power50*.rpt`、`saif_*/power100*.rpt`、`saif_*/xsim.log` 均在包内。
