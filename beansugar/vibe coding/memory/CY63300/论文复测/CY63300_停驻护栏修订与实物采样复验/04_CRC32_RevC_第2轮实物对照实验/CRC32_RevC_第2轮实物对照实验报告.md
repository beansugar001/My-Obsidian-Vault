# CRC32 RevC 第 2 轮实物对照实验报告

- **运行编号**：`20261215_100526_569361`
- **验收结论**：✅ **10/10 PASS（严格验收全部通过）**
- **单变量变更**：与第 1 轮使用**逐字节完全一致的 512 B CRC32 RevC 固件**（SHA-256 `bacb5fefd0b1e2d4e39a5eb8faedacc380d02a2e55e442c8ffa053bf016c18f4`），保持算法、32 KiB × 250 轮、编译选项、固件布局、停驻结构、芯片及接线全部不变，**仅将采样方式由旧 `OpenOCD init` 改为零 `resumereq` 的底层 Raw-DMI SBA 单次暂停双读**。

## 一、10 项正式验收核查表

| 编号 | 验收项 | 结论 | 实测证据（全部来自同一次会话 `20261215_100526_569361`） |
|---:|---|---|---|
| 1 | 实际烧录固件与第一轮RevC完全一致 | **PASS** | `candidate_sha256=bacb5fefd0b1e2d4e39a5eb8faedacc380d02a2e55e442c8ffa053bf016c18f4, startup_page_sha256=bacb5fefd0b1e2d4e39a5eb8faedacc380d02a2e55e442c8ffa053bf016c18f4` |
| 2 | 本轮启动地址有效 | **PASS** | `entry=0x00000000 (clean cold boot 0x00000000)` |
| 3 | 完成标志和镜像完成标志符合固件定义(0x43524332) | **PASS** | `magic=0x43524332, mirror_magic=0x43524332` |
| 4 | rounds_done等于250 | **PASS** | `rounds_target=250, rounds_done=250` |
| 5 | crc_result等于0xA45CBD14 | **PASS** | `crc=0xA45CBD14 (matches zlib.crc32(block_32k * 250))` |
| 6 | boot_seq等于result_seq | **PASS** | `boot_seq=0x07D54322, result_seq=0x07D54322, seq_diff=0` |
| 7 | stage等于4且终态信息正确 | **PASS** | `stage=4, park_addr=0x000001F4, raw_ra=0x000001F4, pre_park_cyc=71765805` |
| 8 | 计时起点、终点和差值一致，双读邮箱相同 | **PASS** | `cyc_start=85038, cyc_end=71765788, cyc_delta=71680750, dual_read_match=True (sha=33cb865aed9fb8f5...)` |
| 9 | 正式采样过程中未发现非预期重新运行、复位及结果覆盖并保存证据 | **PASS** | `zero_resumereq=True (dmcontrol_writes=['0x80000001'], resumereq=0), start_ra_snapshot=0x4C80688A (cold boot, non-reentry), STM32 seg_62 8224 samples continuous (1,1,1) across DAPLink+OpenOCD init/read/exit (0 gaps, mean=15.484ms, max=27.0ms)` |
| 10 | V2C完整恢复，Flash哈希一致，原始功能验证通过 | **PASS** | `{"restored_bytes": 65536, "byte_equal_to_preflight": true, "restored_sha256": "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a", "expected_v2c_sha256": "08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a", "runtime_baseline_2_of_2": true, "restore_completed_exists": true, "restore_pending_exists": false}` |

## 二、第 1 轮（旧 `OpenOCD init`）vs 第 2 轮（零 `resumereq` Raw-DMI SBA）单变量对照

| 字段 | 第 1 轮（旧 OpenOCD，存在 `resumereq`） | 第 2 轮（新 Raw-DMI SBA，零 `resumereq`） | 对照意义 |
|---|---|---|---|
| 烧录固件 SHA-256 | `bacb5fef...18f4` | `bacb5fef...18f4` | 逐字节相同 |
| `complete_magic` | `0x00000000`（被清零） | **`0x43524332`** | 完成标志完整保留 |
| `mirror_magic` | `0x00000000`（被清零） | **`0x43524332`** | 镜像标志完整保留 |
| `entry_base` | `0x00080000`（二次重入） | **`0x00000000`** | 真实首次冷启动基址 |
| `boot_seq / result_seq` | `0x67D5431E / 0x67D5431D`（`diff=1`） | **`0x07D54322 / 0x07D54322`（`diff=0`）** | 严格同一次启动闭环 |
| `stage` | `1`（第 2 轮刚起步） | **`4`** | 完整到达终态停泊 |
| `park_addr / raw_ra` | `0x000801F4` / `misa=0x1F4` | **`0x000001F4` / `RAW_RA=0x000001F4`** | 稳定停泊于 `park:` |
| `start_ra_snapshot` | `0x000001F4`（继承第 1 轮停泊 `ra`） | **`0x4C80688A`**（冷启动未初始化寄存值） | 直接证明无二次软重入 |
| `rounds_done` | `250` | **`250`** | 250 轮全部完成 |
| `crc_result` | `0xA45CBD14` | **`0xA45CBD14`** | 与标准 IEEE CRC32 一致 |
| `cyc_start / cyc_end / cyc_delta` | `85,038 / 71,765,788 / 71,680,750` | **`85,038 / 71,765,788 / 71,680,750`** | **逐拍零误差复现** |
| `pre_park_cyc` | `71,765,805` | **`71,765,805`** | 逐拍一致 |
| `DMCONTROL` 写记录 | 旧日志未开 `-d3`（单独会话抓到 `resumereq`） | **同会话实录仅 1 次 `0x80000001`，`resumereq=0`** | 消除不同会话证据混用 |

## 三、CRC32 性能数据复算（基于第 2 轮有效实物数据）

> **频率口径声明**：以下所有吞吐率与执行时间均基于论文标称 **16 MHz** 条件折算，未使用外部示波器/频率计独立实测芯片主频。

| 指标 | 数值 | 说明 / 公式 |
|---|---:|---|
| 总处理字节数 | `8,192,000 B` | `32 KiB (32,768 B) × 250` |
| 总执行周期 | **`71,680,750 cyc`** | `cyc_end (71,765,788) - cyc_start (85,038)` |
| 每字节周期 | **`8.750092 cyc/B`** | `71,680,750 / 8,192,000` |
| 每轮平均周期 | **`286,723.000000 cyc/轮`** | `71,680,750 / 250` |
| 16 MHz 折算吞吐率（MB/s，十进制） | **`1.828552 MB/s`** | `16,000,000 / 8.750092 / 10^6`（折算值） |
| 16 MHz 折算吞吐率（MiB/s，二进制） | **`1.743843 MiB/s`** | `16,000,000 / 8.750092 / 2^20`（折算值） |
| 16 MHz 折算执行时间 | **`4.480047 s`** | `71,680,750 / 16,000,000`（折算值） |
| 论文参考（Table VIII） | `8 cyc/B` / `2.0 MB/s` | `32 KB × 250`，16 MHz 折算 `2.0 MB/s`（`1.907349 MiB/s`） |
| 与论文周期/字节差值（相对误差） | **`+0.750092 cyc/B`（`+9.3761%`）** | `(8.750092 - 8) / 8 × 100%` |
| 与论文吞吐率差值（相对误差） | **`-0.171448 MB/s`（`-8.5724%`）** | `(1.828552 - 2.0) / 2.0 × 100%` |
| 与历史实验差值 | 第 1 轮 RevC：`0 cyc`；旧 VIII14：`+1 cyc` | `71,680,750` vs `71,680,750` / `71,680,749` |
| 与双参考 RTL 结果差值 | 单轮 RTL `286,723 cyc`（`8.750092 cyc/B`），差 **`0.000000 cyc/B`** | 250 轮线性外推 `71,680,750 cyc`，差 `0 cyc` |
| ISS 250 轮动态指令数 / 等效 CPI | `57,344,751 inst`（`7.000092 inst/B`），CPI `1.249997` | 对比论文 Table IX `50.384 M inst`（`6.15 inst/B`） |
