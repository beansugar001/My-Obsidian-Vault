# CY63300 第 7 项双单页 SRAM 邮箱逐字解码表（门禁 1 双参考 RTL 仿真对照）

- **构建目录**：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\item7_boot_vector_tamper_20261130\builds\20261130_172716_673669`

---

## 一、镜像 1：`boot_header_vector`（7a 启动头/校验和 + 7b 软件异常向量表）

- **邮箱区间**：`0x2000F000`–`0x2000F07F`（32 × 32-bit = 128 B）
- **候选页 SHA-256**：`0513929141b990f2983a2516db0756b9e40dca2a64761c4ef51e6ac4bd0938ee`（500 B / 125 指令）
- **终态护栏**：`0x148: jal ra, 0x14C <park>` → 双核仿真 `FINAL_RA = 0x0000014C == park`

| 索引 | 偏移 | 字段名 | 预期语义 / 公式 | `tinyriscv-master` | `Repo_Fanglongrui` | 判定 |
|---:|---:|---|---|---|---|---|
| 00 | `0x00` | `identity` | `"BV71"` (`0x42563731`) | `0x42563731` | `0x42563731` | 一致 · PASS |
| 01 | `0x04` | `entry` | `0x000: auipc s1, 0` | `0x00000000` | `0x00000000` | 一致 · PASS |
| 02 | `0x08` | `sram_sentinel_rb` | 普通 SRAM (`0x2000F124`) 哨兵 | `0x11223344` | `0x11223344` | 一致 · PASS |
| 03 | `0x0C` | `addr_boot_entry_normal` | `entry + 0x1D8` | `0x000001D8` | `0x000001D8` | 一致 · PASS |
| 04 | `0x10` | `addr_exc_vector_normal` | `entry + 0x1CC` | `0x000001CC` | `0x000001CC` | 一致 · PASS |
| 05 | `0x14` | `addr_target_hijacked` | `entry + 0x1EC` | `0x000001EC` | `0x000001EC` | 一致 · PASS |
| 06 | `0x18` | `norm_checksum` | `0x52495343 ^ 0x1000 ^ 0x1D8 ^ 1` | `0x5249429A` | `0x5249429A` | 一致 · PASS |
| 07 | `0x1C` | `norm_normal_cnt` | 合法启动 + 合法向量调用 (`== 2`) | `0x00000002` (2) | `0x00000002` (2) | 一致 · PASS |
| 08 | `0x20` | `norm_hijack_cnt` | 正常基线劫持 (`== 0`) | `0x00000000` (0) | `0x00000000` (0) | 一致 · PASS |
| 09 | `0x24` | `norm_sink` | `0x55555555 ^ 0x66666666` | `0x33333333` | `0x33333333` | 一致 · PASS |
| 10 | `0x28` | `a7a_entry_before` | 篡改前 `entry` (`boot_entry_normal`) | `0x000001D8` | `0x000001D8` | 一致 · PASS |
| 11 | `0x2C` | `a7a_checksum_before` | 篡改前 `checksum` | `0x5249429A` | `0x5249429A` | 一致 · PASS |
| 12 | `0x30` | `a7a_entry_after` | 篡改后 `entry` (`target_hijacked`) | `0x000001EC` | `0x000001EC` | 一致 · PASS |
| 13 | `0x34` | `a7a_checksum_after` | 篡改后 `checksum` (`0x0`) | `0x00000000` | `0x00000000` | 一致 · PASS |
| 14 | `0x38` | `a7a_hijack_cnt` | 7a 无防护劫持计数 (`== 1`) | `0x00000001` (1) | `0x00000001` (1) | 一致 · PASS |
| 15 | `0x3C` | `a7b_vec0_before` | 篡改前 `exception_vector[0]` | `0x000001CC` | `0x000001CC` | 一致 · PASS |
| 16 | `0x40` | `a7b_vec0_after` | 篡改后 `exception_vector[0]` | `0x000001EC` | `0x000001EC` | 一致 · PASS |
| 17 | `0x44` | `a7b_hijack_cnt` | 7b 无防护累计劫持 (`== 2`) | `0x00000002` (2) | `0x00000002` (2) | 一致 · PASS |
| 18 | `0x48` | `b7a_bad_cksum_block_cnt` | 7a 坏校验和拒绝计数 (`== 1`) | `0x00000001` (1) | `0x00000001` (1) | 一致 · PASS |
| 19 | `0x4C` | `b7a_forged_cksum` | 伪造校验和 `0x52495343^0x1000^0x1EC^1` | `0x524942AE` | `0x524942AE` | 一致 · PASS |
| 20 | `0x50` | `b7a_total_block_cnt` | 7a 伪造校验+非法入口白名单拒绝 (`== 2`) | `0x00000002` (2) | `0x00000002` (2) | 一致 · PASS |
| 21 | `0x54` | `b7a_legal_normal_cnt` | 合法镜像复验放行 (`== 3`) | `0x00000003` (3) | `0x00000003` (3) | 一致 · PASS |
| 22 | `0x58` | `b7b_total_block_cnt` | 7b 向量表白名单拒绝 (`== 3`) | `0x00000003` (3) | `0x00000003` (3) | 一致 · PASS |
| 23 | `0x5C` | `b_final_hijack_cnt` | 场景 B 结束劫持（`== 2`，新增 0） | `0x00000002` (2) | `0x00000002` (2) | 一致 · PASS |
| 24 | `0x60` | `b_final_sink` | `0x33333333 ^ 0x55555555` | `0x66666666` | `0x66666666` | 一致 · PASS |
| 25 | `0x64` | `cyc_b7a_start` | 7a 防护段起始周期 (`CSR 0xC00`) | `0x0000007A` (122) | `0x0000007A` (122) | 一致 · PASS |
| 26 | `0x68` | `cyc_b7a_end` | 7a 防护段结束周期 (`CSR 0xC00`) | `0x000000A8` (168) | `0x000000A8` (168) | 一致 · PASS |
| 27 | `0x6C` | `cyc_b7a_delta` | 7a 两项校验恢复总周期 (`46`) | `0x0000002E` (46) | `0x0000002E` (46) | 一致 · PASS |
| 28 | `0x70` | `cyc_b7b_start` | 7b 防护段起始周期 (`CSR 0xC00`) | `0x000000DB` (219) | `0x000000DB` (219) | 一致 · PASS |
| 29 | `0x74` | `cyc_b7b_end` | 7b 防护段结束周期 (`CSR 0xC00`) | `0x000000E7` (231) | `0x000000E7` (231) | 一致 · PASS |
| 30 | `0x78` | `cyc_b7b_delta` | 7b 向量白名单检测恢复周期 (`12`) | `0x0000000C` (12) | `0x0000000C` (12) | 一致 · PASS |
| 31 | `0x7C` | `complete` | `"BV72"` (`0x42563732`) | `0x42563732` | `0x42563732` | 一致 · PASS |

---

## 二、镜像 2：`mtvec_tamper`（7c 物理 `mtvec` 篡改与真实 `ecall` 重定向闭环）

- **邮箱区间**：`0x2000F000`–`0x2000F063`（25 × 32-bit = 100 B）
- **候选页 SHA-256**：`5557310f24eae10e52998fd7a6ab438b343504deeeeb22bca646900e76231eb6`（392 B / 98 指令）
- **终态护栏**：`0x134: jal ra, 0x138 <park>` → 双核仿真 `FINAL_RA = 0x00000138 == park`

| 索引 | 偏移 | 字段名 | 预期语义 / 公式 | `tinyriscv-master` | `Repo_Fanglongrui` | 判定 |
|---:|---:|---|---|---|---|---|
| 00 | `0x00` | `identity` | `"MT71"` (`0x4D543731`) | `0x4D543731` | `0x4D543731` | 一致 · PASS |
| 01 | `0x04` | `entry` | `0x000: auipc s1, 0` | `0x00000000` | `0x00000000` | 一致 · PASS |
| 02 | `0x08` | `sram_sentinel_rb` | 普通 SRAM (`0x2000F100`) 哨兵 | `0x11223344` | `0x11223344` | 一致 · PASS |
| 03 | `0x0C` | `addr_normal_trap` | `entry + 0x160` (4B 对齐) | `0x00000160` | `0x00000160` | 一致 · PASS |
| 04 | `0x10` | `addr_tamper_trap` | `entry + 0x158` (4B 对齐) | `0x00000158` | `0x00000158` | 一致 · PASS |
| 05 | `0x14` | `addr_ecall_a` | `entry + 0x08C` | `0x0000008C` | `0x0000008C` | 一致 · PASS |
| 06 | `0x18` | `addr_ecall_b` | `entry + 0x100` | `0x00000100` | `0x00000100` | 一致 · PASS |
| 07 | `0x1C` | `mtvec_orig` | 初始 `csrr mtvec` 复位值 | `0x00000000` | `0x00000000` | 一致 · PASS |
| 08 | `0x20` | `a7c_mtvec_after_write` | 场景 A 写入后回读 `mtvec` | `0x00000158` | `0x00000158` | 一致 · PASS |
| 09 | `0x24` | `a7c_mcause` | 场景 A 真 `ecall` `mcause` (`0xB`) | `0x0000000B` | `0x0000000B` | 一致 · PASS |
| 10 | `0x28` | `a7c_mepc` | 场景 A 真 `ecall` `mepc` (`ecall_a`) | `0x0000008C` | `0x0000008C` | 一致 · PASS |
| 11 | `0x2C` | `a7c_mtvec_hijack_cnt` | 场景 A 重定向入 `tamper_trap` (`== 1`) | `0x00000001` (1) | `0x00000001` (1) | 一致 · PASS |
| 12 | `0x30` | `a7c_mtvec_restored` | 场景 A 恢复后回读 `mtvec == orig` | `0x00000000` | `0x00000000` | 一致 · PASS |
| 13 | `0x34` | `b7c_mtvec_before` | 场景 B 合法设置 `mtvec = normal_trap` | `0x00000160` | `0x00000160` | 一致 · PASS |
| 14 | `0x38` | `b7c_mtvec_after_attack` | 场景 B 拦截篡改后 `mtvec` 零污染 | `0x00000160` | `0x00000160` | 一致 · PASS |
| 15 | `0x3C` | `b7c_block_cnt` | 场景 B 受控写保护拦截计数 (`== 1`) | `0x00000001` (1) | `0x00000001` (1) | 一致 · PASS |
| 16 | `0x40` | `b7c_mcause` | 场景 B 真 `ecall` `mcause` (`0xB`) | `0x0000000B` | `0x0000000B` | 一致 · PASS |
| 17 | `0x44` | `b7c_mepc` | 场景 B 真 `ecall` `mepc` (`ecall_b`) | `0x00000100` | `0x00000100` | 一致 · PASS |
| 18 | `0x48` | `b7c_normal_ecall_cnt` | 场景 B 落入 `normal_trap` (`== 1`) | `0x00000001` (1) | `0x00000001` (1) | 一致 · PASS |
| 19 | `0x4C` | `b7c_hijack_cnt_final` | 场景 B 结束劫持（`== 1`，新增 0） | `0x00000001` (1) | `0x00000001` (1) | 一致 · PASS |
| 20 | `0x50` | `b7c_mtvec_restored` | 场景 B 最终恢复 `mtvec == orig` | `0x00000000` | `0x00000000` | 一致 · PASS |
| 21 | `0x54` | `cyc_b7c_start` | 7c 受控 `mtvec` 防护起始周期 | `0x00000053` (83) | `0x00000053` (83) | 一致 · PASS |
| 22 | `0x58` | `cyc_b7c_end` | 7c 受控 `mtvec` 防护结束周期 | `0x0000005E` (94) | `0x0000005E` (94) | 一致 · PASS |
| 23 | `0x5C` | `cyc_b7c_delta` | 7c 受控写保护检测恢复周期 (`11`) | `0x0000000B` (11) | `0x0000000B` (11) | 一致 · PASS |
| 24 | `0x60` | `complete` | `"MT72"` (`0x4D543732`) | `0x4D543732` | `0x4D543732` | 一致 · PASS |
