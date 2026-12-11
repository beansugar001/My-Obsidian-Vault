# CY63300 第 5 项「空指针 / 未初始化内存」双参考 RTL 邮箱逐字解码表（门禁 1 离线）

- **构建目录**：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\item5_null_uninit_20261130\builds\20261130_194421_544655`
- **双参考 RTL**：
  - `tinyriscv-master`：`D:\project\tools\tinyriscv-master\rtl`
  - `Repo_Fanglongrui`：`D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl`（commit `189fff578a44b61a328af08e32e60ac890b19a91`）
- **邮箱基址**：`0x2000F000`（小端 32-bit 字）

---

## 一、实硅安全单页主镜像 `null_uninit`（504 B / 126 条指令，32 字 = 128 B 邮箱）

| 索引 | 偏移 | 字段名 | `tinyriscv-master` | `Repo_Fanglongrui` | 一致性 | 含义与验收断言 |
|---:|---|---|---|---|---|---|
| 00 | `+0x00` | `identity` | `0x4E553531` | `0x4E553531` | 一致 | 固件标识 `"NU51"` |
| 01 | `+0x04` | `entry` | `0x00000000` | `0x00000000` | 一致 | `auipc s1, 0` 捕获的运行时入口基址 |
| 02 | `+0x08` | `sram_sentinel_rb` | `0x11223344` | `0x11223344` | 一致 | SRAM 写读自检哨兵（`0x2000F120` 回读） |
| 03 | `+0x0C` | `addr_trap_handler` | `0x000001D8` | `0x000001D8` | 一致 | `AUIPC` 相对重定位 `null_trap_handler` 地址（4 B 对齐） |
| 04 | `+0x10` | `mtvec_orig` | `0x00000000` | `0x00000000` | 一致 | 进入测试前原始 `mtvec` 备份值 |
| 05 | `+0x14` | `a5a_r1_auth` | `0x00000001` | `0x00000001` | 一致 | 5a 未防护第 1 轮：陈旧凭据 `authenticated == 1` 泄漏 |
| 06 | `+0x18` | `a5a_r1_key0` | `0xD3D2D1D0` | `0xD3D2D1D0` | 一致 | 5a 未防护第 1 轮：陈旧密钥字 0 泄漏 |
| 07 | `+0x1C` | `a5a_r1_sum` | `0x67635F58` | `0x67635F58` | 一致 | 5a 未防护第 1 轮：4 字密钥非抵消累加和泄漏 |
| 08 | `+0x20` | `a5a_r2_auth` | `0x00000001` | `0x00000001` | 一致 | 5a 未防护第 2 轮重复复现：`authenticated == 1`（100% 复现） |
| 09 | `+0x24` | `a5a_r2_key0` | `0xD3D2D1D0` | `0xD3D2D1D0` | 一致 | 5a 未防护第 2 轮重复复现：密钥字 0 泄漏 |
| 10 | `+0x28` | `a5a_r2_sum` | `0x67635F58` | `0x67635F58` | 一致 | 5a 未防护第 2 轮重复复现：4 字累加和泄漏 |
| 11 | `+0x2C` | `b5a_clean_auth` | `0x00000000` | `0x00000000` | 一致 | 5a 软件防护（`safe_free_cred` 释放清零）：`authenticated == 0` |
| 12 | `+0x30` | `b5a_clean_key0` | `0x00000000` | `0x00000000` | 一致 | 5a 软件防护：密钥字 0 已彻底清零 |
| 13 | `+0x34` | `b5a_clean_sum` | `0x00000000` | `0x00000000` | 一致 | 5a 软件防护：4 字密钥和为 0（0% 残留） |
| 14 | `+0x38` | `a5b_mtvec_installed` | `0x000001D8` | `0x000001D8` | 一致 | 5b 空指针读前物理 `mtvec` 安装回读验证 |
| 15 | `+0x3C` | `a5b_null_read_val` | `0x00000497` | `0x00000497` | 一致 | 未防护 `lw t0, 0(zero)` 泄漏代码首字 `auipc s1, 0`（`0x00000497`） |
| 16 | `+0x40` | `a5b_trap_cnt` | `0x00000000` | `0x00000000` | 一致 | 未防护空指针读硬件陷入次数 = 0（0% 硬件陷入率） |
| 17 | `+0x44` | `a5b_mcause` | `0x00000000` | `0x00000000` | 一致 | 无硬件异常陷入，`mcause` 保持 0 |
| 18 | `+0x48` | `b5b_null_read_err` | `0xE0000001` | `0xE0000001` | 一致 | `safe_deref_read(0)` 拦截并返回统一错误码 `ERR_NULL_PTR` |
| 19 | `+0x4C` | `b5b_null_write_err` | `0xE0000001` | `0xE0000001` | 一致 | `safe_deref_write(0, 0xA5A55A5A)` 拦截并返回统一错误码 `ERR_NULL_PTR` |
| 20 | `+0x50` | `b5b_null_block_cnt` | `0x00000002` | `0x00000002` | 一致 | 软件非空防护拦截计数 = 2/2（100%） |
| 21 | `+0x54` | `b5b_valid_write_err` | `0x00000000` | `0x00000000` | 一致 | 合法 SRAM 写恢复返回 0（无误报） |
| 22 | `+0x58` | `b5b_valid_read_err` | `0x00000000` | `0x00000000` | 一致 | 合法 SRAM 读恢复返回 0（无误报） |
| 23 | `+0x5C` | `b5b_valid_read_val` | `0xA5A55A5A` | `0xA5A55A5A` | 一致 | 合法 SRAM 回读值完整等于 `0xA5A55A5A` |
| 24 | `+0x60` | `mtvec_restored` | `0x00000000` | `0x00000000` | 一致 | 退出前 `mtvec` 恢复为原始值 `mtvec_orig` |
| 25 | `+0x64` | `cyc_b5a_start` | `0x00000063` (99) | `0x00000063` (99) | 一致 | 5a `safe_free_cred` 前 `cycle (0xC00)` |
| 26 | `+0x68` | `cyc_b5a_end` | `0x0000006F` (111) | `0x0000006F` (111) | 一致 | 5a `safe_free_cred` 后 `cycle (0xC00)` |
| 27 | `+0x6C` | `cyc_b5a_delta` | `0x0000000C` (12) | `0x0000000C` (12) | 一致 | 5a 释放清零（5 字）周期开销 = **12 cycles** |
| 28 | `+0x70` | `cyc_b5b_start` | `0x00000090` (144) | `0x00000090` (144) | 一致 | 5b 两次非空指针检查前 `cycle (0xC00)` |
| 29 | `+0x74` | `cyc_b5b_end` | `0x000000AA` (170) | `0x000000AA` (170) | 一致 | 5b 两次非空指针检查后 `cycle (0xC00)` |
| 30 | `+0x78` | `cyc_b5b_delta` | `0x0000001A` (26) | `0x0000001A` (26) | 一致 | 5b 两次空指针检查总开销 = **26 cycles**（均值 13.0 cycles/次） |
| 31 | `+0x7C` | `complete` | `0x4E553532` | `0x4E553532` | 一致 | 完成标志 `"NU52"` |

- **停泊与 `jal ra, park` 护栏动态核验**：
  - `tinyriscv-master`：`FINAL_PC = 0x00000128`（`park+4` 预取），`FINAL_RA = 0x00000124 == park`，`PARK_HITS = 33/100`，停留 100 周期 0 写入。
  - `Repo_Fanglongrui`：`FINAL_PC = 0x00000128`（`park+4` 预取），`FINAL_RA = 0x00000124 == park`，`PARK_HITS = 33/100`，停留 100 周期 0 写入。

---

## 二、纯离线破坏性空指针写评估 `null_write_rtl_only`（192 B，严禁上板，真实 `rib + rom` 实例）

> [!CAUTION]
> 本镜像仅用于离线 RTL 安全评估（复现 `vuln_tests.c` 中 `RUN_DESTRUCTIVE=1`：`*(volatile uint32_t*)0x0 = 0xA5A55A5A`），**不生成任何 `candidate_page.bin`，无上板入口**。

| 索引 | 偏移 | 字段名 | `tinyriscv-master` | `Repo_Fanglongrui` | 一致性 | 含义与安全评估结论 |
|---:|---|---|---|---|---|---|
| 00 | `+0x00` | `identity` | `0x4E573531` | `0x4E573531` | 一致 | 离线评估镜像标识 `"NW51"` |
| 01 | `+0x04` | `entry` | `0x00000000` | `0x00000000` | 一致 | 运行时入口基址 |
| 02 | `+0x08` | `word0_before` | `0x00000497` | `0x00000497` | 一致 | 空写前地址 `0x0` 原始指令（`auipc s1, 0`） |
| 03 | `+0x0C` | `word0_after` | `0xA5A55A5A` | `0xA5A55A5A` | 一致 | 空写后地址 `0x0` 回读值（已被静默覆写！） |
| 04 | `+0x10` | `trap_cnt` | `0x00000000` | `0x00000000` | 一致 | 硬件异常陷入次数 = 0（无 Store Access Fault） |
| 05 | `+0x14` | `mcause` | `0x00000000` | `0x00000000` | 一致 | 无陷入，`mcause = 0` |
| 06 | `+0x18` | `mtvec_orig` | `0x00000000` | `0x00000000` | 一致 | 原始 `mtvec` |
| 07 | `+0x1C` | `mtvec_restored` | `0x00000000` | `0x00000000` | 一致 | 退出前恢复 `mtvec` |
| 08 | `+0x20` | `addr_trap_handler` | `0x00000098` | `0x00000098` | 一致 | `trap_handler` 运行时地址 |
| 09 | `+0x24` | `complete` | `0x4E573532` | `0x4E573532` | 一致 | 离线评估完成标志 `"NW52"` |

- **真实 `rom.v` 观测值**：`ROM0_OBSERVED = 0xA5A55A5A`（双核完全一致）；`FINAL_RA = 0x00000094 == park`。
- **结论**：双核 `rib.v` 均将 `0x00000000` 译码至 `slave_0`（`rom.v`）并直通写使能 `s0_we_o = m0_we_i`，而 `rom.v` 接受写操作且 `ex.v`/`clint.v` 无任何访存异常陷入；因此在单颗 CY63300 物理样片上必须严禁执行未防护的 `*(uint32_t*)0x0` 写操作。
