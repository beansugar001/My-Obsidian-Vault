# SEHTAG 论文 Vivado / Zynq-7020 实验条件核查对照表（第一阶段）

- **论文来源**：`D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf`（Section VI-A p.9、Section VI-C & Tables V–VI p.10、Section VI-G/H & Tables XI/XIII p.12–13）
- **核查原则**：论文原文明确给出的条件标明页码；未说明的条件一律标为 **未知**，并明确写明本轮替代实验条件。

| 序号 | 条件项 | 论文原文说明（页码） | 论文是否明确 | 本轮 Vivado 复测条件 |
|---:|---|---|:---:|---|
| 1 | FPGA 系列 | Xilinx Zynq-7000 SoC（p.9） | 明确 | Xilinx Zynq-7000 SoC |
| 2 | 具体器件型号 | Zynq-7020（p.9, p.10） | 部分明确（缺封装与速度等级） | 默认 `xc7z020clg400-1`（另附 `-2` 速度等级单变量对照，不挑选最接近值替代默认） |
| 3 | 封装 | 未披露 | **未知** | 默认 `clg400`（整核采用 Vivado 官方 `-mode out_of_context` 无虚 IOB；整系统 `soc_top` 124 引脚可落 `clg400`） |
| 4 | 速度等级 | 未披露 | **未知** | 默认 `-1`（商用标准最慢速档，严格不占便宜） |
| 5 | Vivado 版本 | Vivado 2022.2（p.9 Sec. VI-A） | 明确 | **Vivado ML Standard 2022.2**（完全一致） |
| 6 | 目标运行频率 | 100 MHz（10 ns，p.9–10） | 明确 | 100 MHz（`create_clock -period 10.000`），并额外开展 50/75/100/104/118 MHz 及二分收敛搜索 |
| 7 | CPU 版本 | 单核 Tinyriscv RV32IM 裸机 Machine 模式（p.9） | 明确 | 复用历史已通过回归的 `BASE_CLEAN`、`V3`、`V7` 完整 Tinyriscv RV32IM 核（并测 `ORIG`/`ORIG_ON`） |
| 8 | 完整 SoC 组成 | Table V 给出 Whole System `13,618→15,930 LUT / 4,291→6,544 FF`，但未列出外设/PS7/AXI 明细 | **未知** | 复用 `soc_top.v`（`tinyriscv + RIB + 16 KB ROM + 64 KB RAM + GPIO`，明确声明不含 Zynq PS7/AXI/UART/SPI/JTAG） |
| 9 | 流水线结构 | 3 级 Tinyriscv + 并行辅助标签检查路径（p.8–9） | 明确 | `V3`（无写回打拍）与 `V7`（写回打拍 + 33-bit 寄存乘法），严格分列不混用 |
| 10 | HAT 容量 | 默认 256 项；Table XI 扫描 `64 / 128 / 256 / 512` 项（p.9, p.12–13） | 明确 | `256` 项默认；参数化 HAT 扫描 `64 / 128 / 256 / 512` 项（`V3` 与 `V7` 各 4 档） |
| 11 | MetaCache 容量 | 默认 8 项（tag-aware LRU）；Table XIII 扫描 `4 / 8 / 16` 项（p.9, p.13） | 明确 | 复用已修复参数化 `metacache_t4.v`（`POL=4`），`V3` 与 `V7` 各测 `4 / 8 / 16` 项 |
| 12 | 隔离队列深度 | 8 项隔离队列 + 4 项 recent-free（p.9） | 明确 | 固定 8 项 FIFO 隔离队列 |
| 13 | 存储器配置 | 未说明 HAT 是否映射到 BRAM 或 FF/LUTRAM，未说明 SoC BRAM 大小 | **未知** | 保留 `V3/V7` 原始 `(* ramstyle = "M10K" *)` 直接迁移与 Xilinx `(* ram_style = "block" *)` 适配两档对照，如实报告 BRAM/LUTRAM/FF 实际映射 |
| 14 | 综合策略 | 未披露 | **未知** | 默认 `Vivado Synthesis Defaults`（第十二阶段单变量对比 `Flow_PerfOptimized_high` 等） |
| 15 | 布局布线策略 | 未披露 | **未知** | 默认 `Vivado Implementation Defaults`（`opt -> place -> phys_opt -> route`，第十二阶段单变量对比高性能策略） |
| 16 | 时序约束 | 100 MHz 目标时钟；未披露输入/输出延时约束细节 | 部分明确 | 完整 `create_clock -period 10.000`；整核使用 OOC 模式无虚 IOB 畸变，诚实记录未约束端口数 |
| 17 | 功耗工作频率 | 隐含 100 MHz（与 Table VI 同表，未单独注明低频） | 部分明确 | 统一在 **50 MHz**（全部核均收敛）与 **100 MHz**（理论无向量同频对照，与可达频率严格分列）下分别报告 |
| 18 | 电压 | 未披露（推测 Vivado 默认标称 1.0 V） | **未知** | Vivado 2022.2 `xc7z020clg400-1` 默认标称电压（`VCCINT = 1.000 V`） |
| 19 | 温度 | 未披露（推测 Vivado 默认 25°C 环境 / 自动结温） | **未知** | Vivado 2022.2 默认环境温度 `25.0°C`（自动结温求解） |
| 20 | 信号活动率 | Vectorless post-implementation estimate（p.10 Sec. VI-C） | 明确（无向量） | 第一类：Vivado 默认 Vectorless（12.5% 默认翻转率）；第二类：Vivado `xsim` 布局布线后网表真实 **SAIF** 活动文件驱动估算 |
| 21 | 功耗统计范围 | Table VI 给出 Whole core `0.145 W -> 0.177 W`（含静态+动态片上总功耗，p.10） | 明确 | 逐项拆出 Total On-Chip / Device Static / Dynamic（Clocks / Slice Logic / Signals / BRAM / DSP / I/O） |
| 22 | 是否含 PS / 外设与存储控制器 | Table VI 整核不含 PS；Table V Whole System 是否含 PS7/外设未披露 | **未知** | 本轮全为纯 PL 逻辑（不含 PS7 硬核功耗），SoC 仅含 `RIB + 16KB ROM + 64KB RAM + GPIO`，明确注明缺失外设 |

## 论文原表算术复核

- **Table V**：整核 LUT `2660 -> 5004`（`+2344`, `+88.12%`），FF `974 -> 3075`（`+2101`, `+215.71%`）；整系统 LUT `13618 -> 15930`（`+2312`, `+16.98%`），FF `4291 -> 6544`（`+2253`, `+52.51%`）。
- **Table VI**：`Fmax 118 -> 104 MHz`（`-11.86%`；按 10 ns 周期检验：`1000/(10 - 1.53) = 118.06 MHz ≈ 118`、`1000/(10 - 0.38) = 103.95 MHz ≈ 104`，与论文所述 slack-derived 估算完全一致）；功耗 `0.145 -> 0.177 W`（`+0.032 W`, `+22.07%`）；各模块增量和 `2342 LUT / 2101 FF / +0.033 W` 与整核差值 `2344 / 2101 / +0.032 W` 吻合（非严格可加与 p.10 说明一致）。
- **Table XI（HAT 容量）**：`64 -> 128 -> 256 -> 512` 整核 LUT `4514 -> 4683 (+169, 2.64/项) -> 5004 (+321, 2.51/项) -> 5631 (+627, 2.45/项)`；FF `2623 -> 2780 (+157, 2.45/项) -> 3075 (+295, 2.30/项) -> 3657 (+582, 2.27/项)`；功耗 `0.164 -> 0.169 -> 0.177 -> 0.194 W`。注意论文每增加 1 项 HAT 仅增 **`~2.5 LUT / ~2.3 FF`**（远低于 56 bit 纯 FF 存储所需 56 FF/项，强烈暗示论文 HAT 主体位于 BRAM/LUTRAM，而额外 2.3 FF/项对应位图/控制逻辑！）。
- **Table XIII（MetaCache 容量）**：`4 -> 8 -> 16` 整核 LUT `4825 -> 5004 (+179, 44.75/项) -> 5366 (+362, 45.25/项)`；FF `2873 -> 3075 (+202, 50.50/项) -> 3458 (+383, 47.88/项)`（合计 `+585 FF`, `48.75 FF/项`）；功耗 `0.171 -> 0.177 (+6 mW) -> 0.188 (+11 mW)`。
