# 论文原文核对摘录（Table VIII · Page 11）

- 来源：`D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf`，第 11 页 `TABLE VIII: MIBENCH RESULTS`
- 实硅基准测试时钟：16 MHz
- `GSM enc`：规模 `50 frames`，重复 `8` 轮（共 `400` 帧），单位周期 `260k cyc/frame`，吞吐 `61.5 fps`
- `GSM dec`：规模 `50 frames`，重复 `8` 轮（共 `400` 帧），单位周期 `220k cyc/frame`，吞吐 `72.7 fps`
- 论文引用 MiBench [58]；**未公开项（标记为未知）**：编译器优化等级、输入语音样本、跨轮是否复位 `gsm_state`、是否包含比特打包/解包与 µ-law 转换、精确计时边界。
- 原始仓库 `Repo_Fanglongrui/test/benchmarks/gsm.c` 缺陷核查：433 行，其中 `gsm_decode_frame` 为空壳桩函数（`signal[k] = k * 100`），编码器亦忽略输入帧且未更新 `dp` 状态，不可作为有效基准。
