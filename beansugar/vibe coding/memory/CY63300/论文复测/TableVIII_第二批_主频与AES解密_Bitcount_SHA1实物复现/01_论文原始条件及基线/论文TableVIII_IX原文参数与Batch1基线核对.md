# 论文 Table VIII / Table IX 原文参数与 Batch 1 基线核对

- **论文来源**：`D:\论文\TDSC-2026-05-2160_Main_Manuscript.pdf`（第 11–12 页）
- **芯片平台口径**：论文标注 "The cycle/performance pairs correspond to the 16-MHz silicon test clock"（16 MHz 标称硅片测试时钟）。

| 项目 | 论文数据规模 | 论文重复次数 | 论文单位周期 | 论文标称吞吐（16 MHz） | 当前 Batch 1 / 2 状态 |
|---|---|---:|---:|---:|---|
| CRC32 | 32 KB (32 KiB) | 250 | `8 cyc/byte` | `2.0 MB/s` | Batch 1 已 10/10 PASS：`71,680,750` 周期 (`8.750092 cyc/B`, `+9.38%`) |
| AES-128 enc | 16 KB (16 KiB) | 140 | `24 cyc/byte` | `0.67 MB/s` | Batch 1 已 10/10 PASS：`177,910,321` 周期 (`77.562745 cyc/B`, `+223.18%`) |
| **AES-128 dec** | **16 KB (16 KiB)** | **140** | **`26 cyc/byte`** | **`0.62 MB/s`** | Batch 2 离线 100% PASS，待授权上板 |
| **Bitcount** | **8192 words (32-bit)** | **1200** | **`7 cyc/word`** | **`2.29 Mword/s`** | Batch 2 离线 100% PASS，待授权上板 |
| **SHA-1** | **32 KB (32 KiB)** | **70** | **`48 cyc/byte`** | **`0.33 MB/s`** | Batch 2 离线 100% PASS，待授权上板 |

> Table IX 退休指令对照：`MiBench-CRC32` `50.384 M`、`MiBench-AES enc` `43.216 M`（折合 `18.84 inst/B`）。
