# A · 整核时序与流水线
先读 fpga/ref/v7_xil_cpu_timing_setup.rpt。历史 -1 器件最差路径从 u_id_ex/inst_ff 到 u_bnbcache/bnb_lookup_gen_reg，数据路径 13.708 ns，其中布线 9.676 ns。请先确认本机的起止点和高扇出信号，再决定是否修改 MetaCache、HAT、执行或写回逻辑。

| 运行名 | 自动执行内容 |
|---|---|
| ref、base | 100 MHz 的 V7 与无防护 BASE 对照 |
| retime | 只开启综合寄存器重定时 |
| fanout | 只改变布局后物理优化为 AggressiveFanoutOpt |
| postroute | 默认流程后追加一次布线后物理优化 |
| retime75、retime104 | 在同一种重定时策略下改为 75 和 104 MHz |

自动部分共 7 次独立实现。与同机 ref 比较 WNS、TNS、WHS、失败端点、逻辑级数、布线延迟和 LUT/FF。给出实际满足约束的最高测试档。75 和 104 两个测试点不足以证明极限频率。BASE 论文为 118 MHz，V7 的论文对照为 104 MHz。

## 需要你判断和完成的 RTL 优化
至少选一个由最差路径支持的修改。先尝试等价组合逻辑重排或减少扇出；若增加流水级，请同步检查 valid、hold、flush、地址、元数据、写回和异常对齐。保留错误处理。不要直接改动冻结基线。执行 python team.py init，再编辑 fpga/rtl/candidate 下已有文件，然后运行 python team.py run candidate candidate104。若新建模块，请从已有文件中包含并在备注列出。避免同一模块被重复编译。按 100 和 104 MHz 对比功能与时序，记录新增周期是否抵消提频收益。未验证等价时只记候选，不能替换基线。

## 另两项任务
offline 负责表 XIV 模块 336 组，及表 VIII 中 09、10、17、18 的 28 组 PC 验证。回传应有 return_A_full.zip 和 return_A_host.json。已有说明中的 B 命令不用运行。
