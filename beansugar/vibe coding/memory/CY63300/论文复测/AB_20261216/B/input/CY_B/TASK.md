# B · 面积、容量与功耗
先读 fpga/ref/v7_xil_cpu_util_impl_hier.rpt。历史 V7 共 6847 FF，其中 (tinyriscv) 顶层直接归属 2487，u_bnbcache 1057，u_hat 402，u_mc_t4 428。括号行与子层分开，避免重复相加。先追踪综合后实际归属，不能把所有额外 FF 都归因于 HAT。

| 运行名 | 自动执行内容 |
|---|---|
| ref、base | V7 与 BASE 整核基线 |
| share、flat | 分别只开启资源共享、只改变层级展平 |
| soc_ref、soc_share | 含 ROM、RAM 和 RIB 的本地 SoC 包装，默认与资源共享对照 |
| share_h64、share_h128、share_h512 | 固定缓存 8 项，配合 share 的 256 项得到表 XI 四档 |
| share_m4、share_m16 | 固定 HAT 256 项，配合 share 的 8 项得到表 XIII 三档 |

自动部分共 11 次独立实现，另有 4 组功耗分析。表 V 的 CPU 与 SoC 必须分表。记录 LUT、FF、BRAM、DSP、WNS 和层级增量。表 XI、XIII 在同一策略下比较容量斜率。历史默认值见 history.csv。整核内模块和独立模块的资源统计边界不同。

## 功耗
python team.py power ref share 对两种已布线设计分别跑 hat_sehtag 和 mc_sehtag。使用 XSim 功能网表、统一 50 MHz，120 ns 后开启 SAIF。检查 coverage.txt、console.log、power50.rpt、timing50.rpt，列出匹配网数、覆盖率、置信度、静态、动态和总功耗。无覆盖率、时钟不符、仿真异常均不采信。50 MHz 结果只用于同频横比。100 MHz 默认活动估算、50 MHz SAIF 估算和实体功耗分列。功能网表不会验证实际时序。报告本地 HAT 和缓存刺激与论文工作负载的差异。

## 需要你判断和完成的 RTL 优化
用层级报告选一个明确的面积来源，例如可共享的数据选择逻辑或重复存储。不要降低容量、删保护位或改变复位语义。执行 python team.py init，编辑 fpga/rtl/candidate 中已有文件后执行 python team.py run candidate candidate_soc，再执行 python team.py power candidate。检查同容量、同工作量下是否以增加 BRAM、周期或降低频率换取了 FF 节省。SoC 只做实现对照，自动功能回归的顶层为 CPU。记录未覆盖场景。

## 另两项任务
offline 负责表 XIV 完整 CPU 84 组，及表 VIII 中 11、12、15、16 的 16 组 PC 验证。回传应有 return_B_full.zip 和 return_B_host.json。已有说明中的 A 命令不用运行。
