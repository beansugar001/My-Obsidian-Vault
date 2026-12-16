# 源码来源、许可与修改说明

1. **官方 UMich MiBench `telecomm/FFT`**（`fourierf.c` / `fftmisc.c` / `main.c`，Don Cross Public Domain）：
   - 上游压缩包：`mibench_telecomm.tar.gz`（33,614,854 B，SHA-256 `cdcdc9bfa8ef7c78a91b9b682ad611ce762920e06a3b39140c22ded0e2e634aa`）。
   - 作为 **V2 官方软浮点对照版**（`fft512_v2_mibench_float.c`）移植至裸机 RV32IM（移除 `stdio/malloc`，使用静态 512 点数组与 newlib `-lm`）。
2. **V1 未优化定点扩展版（`fft512_v1_q14.h`）**：将历史 64 点 Q14 `fft_common.h` 直接扩展至 512 点（`int64_t` Q14、运行时 9 位反转、蝶形内层循环、全字 `int32_t` 访问 `sb=0, sh=0`）。
3. **V3 优化纯 C 定点版（`fft512_v3_opt.h`）**：纯 C 无手写汇编（`sb=0, sh=0`），采用 240 对预计算位反转表、无乘法 Stage 1/2、旋转因子外置 + `j=0` 剥离，以及无偏 Q31 `mulh` 乘法（`nwi = -wi` 消除截断直流偏置）。
4. **只读原仓 `Repo_Fanglongrui`**：全程未作任何修改。
