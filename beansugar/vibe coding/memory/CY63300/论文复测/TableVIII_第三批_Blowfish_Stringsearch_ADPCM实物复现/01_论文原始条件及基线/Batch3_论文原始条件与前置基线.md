# Table VIII 第三批论文原始条件与前置基线

## 一、论文原文核对（`TDSC-2026-05-2160_Main_Manuscript.pdf`, P9 & P11）

- **实验平台说明（P9, P11）**：55 nm 流片芯片（CY63300），Table VIII 声明为 `16-MHz silicon test clock`，通用软件编译选项为 `-O2`（未给出五项具体源码、输入数据文件或 KB/KiB 精确定义）。
- **第三批五项论文目标（Table VIII, P11）**：

| 编号 | 论文程序名 | 论文工作负载 | 论文单位周期 | 论文吞吐量 (@16 MHz) | 历史精简 RTL 基线 | 论文未明确项（标注未知） |
|---|---|---|---|---|---|---|
| **VIII-04** | Blowfish enc | `16KB × 120` | `40 cyc/byte` | `0.40 MB/s` | `128 B`, `10,164` cyc (`79.41 cyc/B`) | KB vs KiB、工作模式(ECB/CBC)、是否含密钥扩展、具体密钥与输入内容 |
| **VIII-05** | Blowfish dec | `16KB × 120` | `42 cyc/byte` | `0.38 MB/s` | `128 B`, `10,180` cyc (`79.53 cyc/B`) | 同上 |
| **VIII-08** | Stringsearch | `32KB + 32B × 250` | `10 cyc/byte` | `1.6 MB/s` | `1024 B`, `21,622` cyc (`21.12 cyc/B`) | 搜索算法(BMH/KMP/朴素)、首匹配还是全匹配、文本与模式串内容、预处理是否计入 |
| **VIII-13** | ADPCM enc | `8000 samples × 80` | `45 cyc/sample` | `356 ksps` | `128` 样本, `7,441` cyc (`58.13 cyc/sample`) | 样本位宽(16-bit PCM)、输入波形、每轮是否重置状态、打包方式 |
| **VIII-14** | ADPCM dec | `8000 samples × 80` | `42 cyc/sample` | `381 ksps` | `128` 样本, `6,690` cyc (`52.27 cyc/sample`) | 同上 |

## 二、前两批已独立验证基线（只读参考）

- **裸机默认 `cycle` 计数频率**：`1,082,649.80 Hz ± 108.8 Hz`（`1.082650 MHz ± 0.0101%`, $k=2$，15 区间 `125,000,366` 周期 / `115.457802 s`，Batch 2 `20261215_120345_243263`）。
- **已 10/10 严格实物验收 5/18 项**：
  - `VIII-01 CRC32`：`8.750092 cyc/B` (`+9.38%`)
  - `VIII-02 AES-128 enc`：`77.562745 cyc/B` (`+223.18%`)
  - `VIII-03 AES-128 dec`：`77.562745 cyc/B` (`+198.32%`)
  - `VIII-07 Bitcount`：`17.000488 cyc/word` (`+142.86%`)
  - `VIII-06 SHA-1`：`42.662018 cyc/B` (`-11.12%`)
- **样片原始 V2C 64 KiB 主 Flash 基线**：
  - SHA-256 = `08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a`
  - 页面分布：仅 Page 0 (`0x0000..0x01FF`, 512 B) 非空，**Pages 1–127 (`0x0200..0xFFFF`, 63.5 KiB) 全部为空白 `0xFF`**。
