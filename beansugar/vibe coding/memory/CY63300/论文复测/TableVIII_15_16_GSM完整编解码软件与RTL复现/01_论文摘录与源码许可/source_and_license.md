# 源码来源、许可与裸机移植说明

1. **正式测试对象 — 官方 UMich MiBench `telecomm/gsm`（`gsm-1.0-pl10`）**：
   - 上游压缩包：`mibench_telecomm.tar.gz`（33,614,854 B，SHA-256 `cdcdc9bfa8ef7c78a91b9b682ad611ce762920e06a3b39140c22ded0e2e634aa`），作者 Jutta Degener & Carsten Bormann (TU Berlin, 宽松开源许可，附 `COPYRIGHT`)。
   - 裸机移植补丁：`02_源码补丁与脚本/mibench_gsm_baremetal.diff`（仅移除 `<stdio.h>/<stdlib.h>/<string.h>`、`assert()` 依赖，并将 `memcpy/memset` 映射到裸机 `gsm_bm_memcpy/gsm_bm_memset`，提供 `gsm_state_init()`；**算法逻辑、表项与算术宏 `SASR` 零修改**）。
   - 全部官方语音输入与参考输出取自 MiBench `telecomm/gsm/data/`：`small.au`（133 帧 8 kHz µ-law）、`correct_small.au.gsm`（4,389 B）、`correct_small.au.run`（21,312 B）。
2. **独立参考交叉验证 — 上游 `libgsm 1.0.22`**：
   - 上游压缩包：`gsm-1.0.22.tar.gz`（66,583 B，SHA-256 `f0072e91f6bb85a878b2f6dbf4a0b7c850c4deb8049d554c65340b3bf69df0ac`），用于全量 133 帧语音 + 6 类 30 帧合成/边界输入独立比对，以及官方 ETSI `add_test` 16 位饱和算术全检。
3. **分阶段剖析副本（`libgsm_prof`）**：严格独立于正式版 `libgsm_port`，仅在独立目录中插入 `cy_read_cycle64()` 阶段打点，正式性能数据全部来自未插桩的 `libgsm_port`。
