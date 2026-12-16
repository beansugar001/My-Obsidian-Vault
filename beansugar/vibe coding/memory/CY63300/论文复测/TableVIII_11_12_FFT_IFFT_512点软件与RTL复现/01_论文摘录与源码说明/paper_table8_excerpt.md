# 论文原文核对摘录（Table VIII · Page 11）

- 来源：`D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf`，第 11 页 `TABLE VIII: MIBENCH RESULTS`
- 实硅基准测试时钟：16 MHz
- `FFT`：规模 `512 points`，重复 `250` 次，单位周期 `110k cyc/FFT`，吞吐 `145 FFT/s`
- `IFFT`：规模 `512 points`，重复 `250` 次，单位周期 `120k cyc/IFFT`，吞吐 `133 IFFT/s`
- 论文正文引用 MiBench [58]；**未公开项（标记为未知）**：FFT 浮点/定点实现方式、编译器与优化选项、输入波形、是否包含初始化/拷贝与精确计时边界。
- 原始仓库 `Repo_Fanglongrui/test/benchmarks/fft.c` 缺陷核查：仅 191 行，内置 `sin_tab` 在索引 191 处存在异常尖峰 `49063`（超出 Q16 幅值 `32768`），且 `inverse` 参数未实际切换蝶形方向，不可作为有效基准。
