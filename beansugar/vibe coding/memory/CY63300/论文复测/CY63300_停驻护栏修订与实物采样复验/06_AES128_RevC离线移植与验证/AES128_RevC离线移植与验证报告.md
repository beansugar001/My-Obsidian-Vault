# AES-128 RevC 离线移植与验证报告

- **正式候选固件**：`aes128_revC_r140_s16384.bin`（精确 **1,536 B = 3 Flash 页**，Page 0–2）
- **固件 SHA-256**：`886adce61376020f4845a69e0d904b875d7f64753a6e1b11c5f0a86c041d1b30`
- **独立软件参考完整密文 (`b140.bin`, 16,384 B) SHA-256**：`4f9c58ff16c27b52d833c7f3e1784678ed03e45bd59ff9a492cb5815e4e1b02d`（已用独立纯 Python FIPS-197 参考实现逐字节核实 `keys.bin / b0 / b1 / b2 / b3 / b140` 全部一致）

## 一、相对历史 `AES14` 的三项关键修复（保持核心加密循环逐拍不变）
1. **修正三基址 ROM 常量寻址缺陷**：原 `AES14/aes.S` 使用 `li t2,%lo(keys)` / `li t1,%lo(sbox)` 未加运行基址 `s1`；RevC 全部修正为 `s1 + %lo(keys/sbox)`，并通过 `0x00000000 / 0x00080000 / 0x00100000` 三基址 ISS 与双参考 RTL 验证。
2. **移植 RevC 统一黑匣子与末尾 16 B 三连停泊护栏**：在 `0x2000F000` 统一部署 80 B（20 字）RevC 邮箱（含 `complete_magic=0x41455332`、`mirror_magic=0x41455332`、`boot_seq/result_seq`、`stage`、`park_addr`、`start_ra_snapshot`、`pre_park_cyc` 与首块 16 B 密文），将 `keys/sbox` 置于代码与停泊区之间，并将 `park_entry: jal ra,park` + `3×0x0000006F` 固定在 **`0x5F0..0x5FC`**（1,536 B 内 0 个 `0xFFFFFFFF` 字）。
3. **严格保持算法、工作负载与计时核心不变**：16 KiB（1,024 分组）× 140 轮原地 FIPS-197 AES-128 加密；主计时区（`rdcycle s9` 至 `rdcycle t6`）与原 `AES14` 完全一致（不含建表、不含预扩展密钥拷贝、不含造数与收尾写邮箱）。

## 二、静态审计与仿真验证结果
- **静态审计**：`image_bytes=1536`, `pre_park_bytes=1444`, `nop_pad_words=19`, `keys=0x3F4`, `sbox=0x4A4`, `park=0x5F4`, `subword_cnt=0`, `tp_cnt=0`, `mcycle_cnt=0`, `bad_jalr_cnt=0`, `ff_words_count=0`, `strict_revc_tail_pass=True`。
- **完整 140 轮 × 16 KiB ISS（三基址 + 扰动）**：
```text
ISS_AES_NORMAL base=0x00000000 pass=1 magic=0x41455332 rounds=140 delta=142070321 ra=0x000005F4 cipher_words=4096/4096 boot_seq=0xAAAAAAAB res_seq=0xAAAAAAAB stage=4 start_ra=0x12345678
ISS_AES_SLIP off=+4 addr=0x5F8 safe_loop=1 ill=0
ISS_AES_SLIP off=+8 addr=0x5FC safe_loop=1 ill=0
ISS_AES_RESTART magic=0x00000000 mirror=0x00000000 boot_seq=0xAAAAAAAC res_seq=0xAAAAAAAB seq_diff=1 stage=1 start_ra=0x000005F4 delta_preserved=142070321
ISS_AES_NORMAL base=0x00080000 pass=1 magic=0x41455332 rounds=140 delta=142070321 ra=0x000805F4 cipher_words=4096/4096 boot_seq=0xAAAAAAAB res_seq=0xAAAAAAAB stage=4 start_ra=0x12345678
ISS_AES_NORMAL base=0x00100000 pass=1 magic=0x41455332 rounds=140 delta=142070321 ra=0x001005F4 cipher_words=4096/4096 boot_seq=0xAAAAAAAB res_seq=0xAAAAAAAB stage=4 start_ra=0x12345678
```
- **双参考 RTL 回归（`tinyriscv-master` + `Repo_Fanglongrui`，共 14 组全部 PASS）**：

| 核心 | 基址 | 轮数 | 数据量 | 实测周期 | 摘要 |
|---|---|---:|---:|---:|---|
| `tinyriscv_std` | `0x00000000` | 1 | 128 B | `9933` | `RTL_AES_PASS base=0x00000000 rounds=1 bytes=128 cycles=9933 c_start=19432 c_end=29365 pre_park=29397 ra=0x000005f4 pc=0x000005f4 wr=2190` |
| `tinyriscv_std` | `0x00080000` | 1 | 128 B | `9933` | `RTL_AES_PASS base=0x00080000 rounds=1 bytes=128 cycles=9933 c_start=19433 c_end=29366 pre_park=29398 ra=0x000805f4 pc=0x000805f4 wr=2190` |
| `tinyriscv_std` | `0x00100000` | 1 | 128 B | `9933` | `RTL_AES_PASS base=0x00100000 rounds=1 bytes=128 cycles=9933 c_start=19433 c_end=29366 pre_park=29398 ra=0x001005f4 pc=0x001005f4 wr=2190` |
| `tinyriscv_std` | `0x00000000` | 1 | 16 B | `1246` | `RTL_AES_PASS base=0x00000000 rounds=1 bytes=16 cycles=1246 c_start=19208 c_end=20454 pre_park=20486 ra=0x000005f4 pc=0x000005f4 wr=2134` |
| `tinyriscv_std` | `0x00000000` | 1 | 16384 B | `1270789` | `RTL_AES_PASS base=0x00000000 rounds=1 bytes=16384 cycles=1270789 c_start=51944 c_end=1322733 pre_park=1322765 ra=0x000005f4 pc=0x000005f4 wr=10318` |
| `tinyriscv_std` | `0x00000000` | 2 | 16384 B | `2541577` | `RTL_AES_PASS base=0x00000000 rounds=2 bytes=16384 cycles=2541577 c_start=51944 c_end=2593521 pre_park=2593553 ra=0x000005f4 pc=0x000005f4 wr=14415` |
| `tinyriscv_std` | `0x00000000` | 3 | 16384 B | `3812365` | `RTL_AES_PASS base=0x00000000 rounds=3 bytes=16384 cycles=3812365 c_start=51944 c_end=3864309 pre_park=3864341 ra=0x000005f4 pc=0x000005f4 wr=18512` |
| `fanglongrui_tag` | `0x00000000` | 1 | 128 B | `9933` | `RTL_AES_PASS base=0x00000000 rounds=1 bytes=128 cycles=9933 c_start=19432 c_end=29365 pre_park=29397 ra=0x000005f4 pc=0x000005f4 wr=2190` |
| `fanglongrui_tag` | `0x00080000` | 1 | 128 B | `9933` | `RTL_AES_PASS base=0x00080000 rounds=1 bytes=128 cycles=9933 c_start=19433 c_end=29366 pre_park=29398 ra=0x000805f4 pc=0x000805f4 wr=2190` |
| `fanglongrui_tag` | `0x00100000` | 1 | 128 B | `9933` | `RTL_AES_PASS base=0x00100000 rounds=1 bytes=128 cycles=9933 c_start=19433 c_end=29366 pre_park=29398 ra=0x001005f4 pc=0x001005f4 wr=2190` |
| `fanglongrui_tag` | `0x00000000` | 1 | 16 B | `1246` | `RTL_AES_PASS base=0x00000000 rounds=1 bytes=16 cycles=1246 c_start=19208 c_end=20454 pre_park=20486 ra=0x000005f4 pc=0x000005f4 wr=2134` |
| `fanglongrui_tag` | `0x00000000` | 1 | 16384 B | `1270789` | `RTL_AES_PASS base=0x00000000 rounds=1 bytes=16384 cycles=1270789 c_start=51944 c_end=1322733 pre_park=1322765 ra=0x000005f4 pc=0x000005f4 wr=10318` |
| `fanglongrui_tag` | `0x00000000` | 2 | 16384 B | `2541577` | `RTL_AES_PASS base=0x00000000 rounds=2 bytes=16384 cycles=2541577 c_start=51944 c_end=2593521 pre_park=2593553 ra=0x000005f4 pc=0x000005f4 wr=14415` |
| `fanglongrui_tag` | `0x00000000` | 3 | 16384 B | `3812365` | `RTL_AES_PASS base=0x00000000 rounds=3 bytes=16384 cycles=3812365 c_start=51944 c_end=3864309 pre_park=3864341 ra=0x000005f4 pc=0x000005f4 wr=18512` |

- **等差外推核对**：两套 RTL 上 16 KiB 的 1 / 2 / 3 轮均为 `1,270,789 / 2,541,577 / 3,812,365` 周期（每增加 1 轮精确增加 `1,270,788` 周期），140 轮外推值 **`177,910,321` 周期（`77.562745 cyc/B`）**，与历史 `AES14` 保留值逐拍一致；按 16 MHz 折算耗时约 **`11.12 s`**。
