# CY63300 WRTAG 本地 RTL 仿真

使用 Icarus Verilog 12 对本地 Repo_Fanglongrui 提交 189fff578a44b61a328af08e32e60ac890b19a91 仿真。测试源码与波形存于本目录，仓库 RTL 保持原样。

| 检查 | 结果 |
| --- | --- |
| 原仓库 tb_wrtag.v | 编译失败。它观察 regs.tags，但当前 RTL 使用 regs.ext_tags。原始错误见 official_compile.log。 |
| 修正观测点后的原版 CPU | PASS。原仓库指令序列逐条检查。两次置位都因 BNB 指针有效位为 0 而没有标签写使能。两次清除都到达目标寄存器的标签写口，写入 0，寄存器数据保持原值。 |
| 原版 SEU 单元 | PASS。测试台预置有效指针条件时，置位产生 x5 的标签写使能，4 位标签为 0x8。无有效指针条件时禁止置位。清除产生写使能并输出 0。 |

CPU 对照的标签初值是 0，清除检查验证写入路径及数据保持。置位成功只验证到原版 SEU 的输出。CPU 端到端置位仍需用正常流程建立有效 BNB 项。HAT 动态分配未纳入本轮。此轮未连接实物。

在本目录执行 run_local.ps1 可复现两项有效对照。local_run.log 保存 CPU 逐条断言，seu_run.log 保存 SEU 单元结果，wrtag_local.vcd 保存 CPU 波形。
