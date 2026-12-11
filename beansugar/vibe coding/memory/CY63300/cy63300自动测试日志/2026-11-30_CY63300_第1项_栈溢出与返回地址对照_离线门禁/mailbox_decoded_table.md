# CY63300 第 1 项「栈缓冲区溢出 / 返回地址覆盖」双参考 RTL 邮箱逐字解码表（门禁 1 离线）

- **构建目录**：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\item1_stack_overflow_20261130\builds\20261130_202412_363008`
- **双参考 RTL**（128 KiB SRAM 覆盖 `0x20000000..0x2001FFFF`，真实栈 `sp = 0x2001FF00`，邮箱 `0x2000F000`）：
  - `tinyriscv-master`：`D:\project\tools\tinyriscv-master\rtl`
  - `Repo_Fanglongrui`：`D:\project\RISCV-63300\三方测试\Repo_Fanglongrui\rtl`（commit `189fff578a44b61a328af08e32e60ac890b19a91`）

---

## 一、镜像 1 `stack_shadow_bounds`（512 B / 128 条指令，30 字 = 120 B 邮箱）

| 索引 | 偏移 | 字段名 | `tinyriscv-master` | `Repo_Fanglongrui` | 一致性 | 含义与验收断言 |
|---:|---|---|---|---|---|---|
| 00 | `+0x00` | `identity` | `0x53314131` | `0x53314131` | 一致 | 固件标识 `"S1A1"` |
| 01 | `+0x04` | `entry` | `0x00000000` | `0x00000000` | 一致 | `auipc s1, 0` 捕获的入口基址 |
| 02 | `+0x08` | `sram_sentinel_rb` | `0x11223344` | `0x11223344` | 一致 | 普通 SRAM 哨兵（`0x2000F130` 回读） |
| 03 | `+0x0C` | `stack_sentinel_rb` | `0x11223344` | `0x11223344` | 一致 | 栈区哨兵（`0x2001FEFC` 回读） |
| 04 | `+0x10` | `sp_init` | `0x2001FF00` | `0x2001FF00` | 一致 | 初始栈指针（与 V2C 基线一致） |
| 05 | `+0x14` | `addr_target_normal` | `0x000001C8` | `0x000001C8` | 一致 | `AUIPC` 相对重定位 `target_normal` |
| 06 | `+0x18` | `addr_target_hijacked` | `0x000001DC` | `0x000001DC` | 一致 | `AUIPC` 相对重定位 `target_hijacked` |
| 07 | `+0x1C` | `addr_trap_handler` | `0x000001E4` | `0x000001E4` | 一致 | `AUIPC` 相对重定位 `trap_handler` |
| 08 | `+0x20` | `mtvec_orig` | `0x00000000` | `0x00000000` | 一致 | 原始 `mtvec` 备份 |
| 09 | `+0x24` | `mtvec_installed` | `0x000001E4` | `0x000001E4` | 一致 | 物理 `mtvec` 写入回读验证 |
| 10 | `+0x28` | `base_cookie` | `0x13579BDF` | `0x13579BDF` | 一致 | 正常基线：16 B 合法写后 `frame_cookie` 完整 |
| 11 | `+0x2C` | `base_sink` | `0x01020304` | `0x01020304` | 一致 | 正常基线：`target_normal` 执行 `sink ^= 0x01020304` |
| 12 | `+0x30` | `base_normal_cnt` | `0x00000001` | `0x00000001` | 一致 | 正常基线：合法调用计数 = 1 |
| 13 | `+0x34` | `base_hijack_cnt` | `0x00000000` | `0x00000000` | 一致 | 正常基线：劫持计数 = 0 |
| 14 | `+0x38` | `a1a_ra_before` | `0x000001C8` | `0x000001C8` | 一致 | 1a 无防护溢出前：`saved_ra_shadow == target_normal` |
| 15 | `+0x3C` | `a1a_ra_after` | `0x000001DC` | `0x000001DC` | 一致 | 1a 无防护 24 B 溢出后：`saved_ra_shadow` 被覆写为 `target_hijacked` |
| 16 | `+0x40` | `a1a_cookie_after` | `0xDEADBEEF` | `0xDEADBEEF` | 一致 | 1a 无防护溢出后：`frame_cookie` 被覆写为 `MAGIC_BAD` |
| 17 | `+0x44` | `a1a_hijack_cnt` | `0x00000001` | `0x00000001` | 一致 | 1a `JALR` 控制流偏转执行 `target_hijacked`（1/1 劫持成功） |
| 18 | `+0x48` | `b1a_ra_after` | `0x000001C8` | `0x000001C8` | 一致 | 1a 软件写边界防护拦截后：`saved_ra_shadow` 零破坏 |
| 19 | `+0x4C` | `b1a_cookie_after` | `0x13579BDF` | `0x13579BDF` | 一致 | 1a 软件写边界防护拦截后：`frame_cookie` 零破坏 |
| 20 | `+0x50` | `b1a_block_cnt` | `0x00000001` | `0x00000001` | 一致 | `safe_stack_copy(24 B)` 拦截计数 = 1 |
| 21 | `+0x54` | `b1a_normal_cnt` | `0x00000002` | `0x00000002` | 一致 | 同接口合法 16 B 写 + `target_normal` 放行（累计 2，0 误报） |
| 22 | `+0x58` | `b1a_hijack_cnt` | `0x00000001` | `0x00000001` | 一致 | B 段新增劫持 = 0 |
| 23 | `+0x5C` | `sp_final` | `0x2001FF00` | `0x2001FF00` | 一致 | 终态 `sp` 精准复原 |
| 24 | `+0x60` | `hw_trap_cnt` | `0x00000000` | `0x00000000` | 一致 | 硬件异常陷入次数 = 0（双核默认均无栈溢出硬件异常） |
| 25 | `+0x64` | `mtvec_restored` | `0x00000000` | `0x00000000` | 一致 | 退出前 `mtvec` 完整恢复为原始值 |
| 26 | `+0x68` | `cyc_b1a_start` | `0x000000B2` (178) | `0x000000B2` (178) | 一致 | 1a 边界拦截前 `cycle (0xC00)` |
| 27 | `+0x6C` | `cyc_b1a_end` | `0x000000BE` (190) | `0x000000BE` (190) | 一致 | 1a 边界拦截后 `cycle (0xC00)` |
| 28 | `+0x70` | `cyc_b1a_delta` | `0x0000000C` (12) | `0x0000000C` (12) | 一致 | 1a 边界检测/阻断周期 = **12 cycles** |
| 29 | `+0x74` | `complete` | `0x53314132` | `0x53314132` | 一致 | 完成标志 `"S1A2"` |

- **停泊护栏**：双核 `FINAL_RA = 0x00000190 == park`，`PARK_HITS = 33/100`，停留 100 周期 0 写入。

---

## 二、镜像 2 `stack_real_ra_canary`（492 B / 123 条指令，30 字 = 120 B 邮箱）

| 索引 | 偏移 | 字段名 | `tinyriscv-master` | `Repo_Fanglongrui` | 一致性 | 含义与验收断言 |
|---:|---|---|---|---|---|---|
| 00 | `+0x00` | `identity` | `0x53314231` | `0x53314231` | 一致 | 固件标识 `"S1B1"` |
| 01 | `+0x04` | `entry` | `0x00000000` | `0x00000000` | 一致 | `auipc s1, 0` 捕获的入口基址 |
| 02 | `+0x08` | `sram_sentinel_rb` | `0x11223344` | `0x11223344` | 一致 | 普通 SRAM 哨兵（`0x2000F130` 回读） |
| 03 | `+0x0C` | `stack_sentinel_rb` | `0x11223344` | `0x11223344` | 一致 | 栈区哨兵（`0x2001FEFC` 回读） |
| 04 | `+0x10` | `sp_init` | `0x2001FF00` | `0x2001FF00` | 一致 | 初始栈指针 |
| 05 | `+0x14` | `addr_target_hijacked_ret` | `0x000001C8` | `0x000001C8` | 一致 | `AUIPC` 相对重定位 `target_hijacked_ret` |
| 06 | `+0x18` | `addr_trap_handler` | `0x000001D0` | `0x000001D0` | 一致 | `AUIPC` 相对重定位 `trap_handler` |
| 07 | `+0x1C` | `mtvec_orig` | `0x00000000` | `0x00000000` | 一致 | 原始 `mtvec` 备份 |
| 08 | `+0x20` | `mtvec_installed` | `0x000001D0` | `0x000001D0` | 一致 | 物理 `mtvec` 写入回读验证 |
| 09 | `+0x24` | `base_ra_before` | `0x000000B4` | `0x000000B4` | 一致 | 正常子函数基线：入栈真实返回地址 `after_normal_callee` |
| 10 | `+0x28` | `base_ra_after` | `0x000000B4` | `0x000000B4` | 一致 | 正常 16 B 写后：`16(sp)` 返回地址未受影响 |
| 11 | `+0x2C` | `base_cookie_after` | `0x13579BDF` | `0x13579BDF` | 一致 | 正常 16 B 写后：`20(sp)` 金丝雀完整 |
| 12 | `+0x30` | `base_normal_ret_cnt` | `0x00000001` | `0x00000001` | 一致 | 正常 `ret` 回归主程计数 = 1 |
| 13 | `+0x34` | `a1b_ra_before` | `0x000000C8` | `0x000000C8` | 一致 | 1b 易受攻击子函数入栈真实 `saved_ra`（`after_vuln_callee`） |
| 14 | `+0x38` | `a1b_ra_after` | `0x000001C8` | `0x000001C8` | 一致 | 1b 24 B 溢出覆写 `16(sp)` 为 `target_hijacked_ret` |
| 15 | `+0x3C` | `a1b_cookie_after` | `0xDEADBEEF` | `0xDEADBEEF` | 一致 | 1b 24 B 溢出覆写 `20(sp)` 为 `MAGIC_BAD` |
| 16 | `+0x40` | `a1b_real_ra_hijack_cnt` | `0x00000001` | `0x00000001` | 一致 | 标准 `lw ra,16(sp); addi sp,sp,24; ret` 直接偏转至 `target_hijacked_ret`（1/1 劫持） |
| 17 | `+0x44` | `a1b_sp_after` | `0x2001FF00` | `0x2001FF00` | 一致 | 经安全备份寄存器回归后 `sp` 精准复原 |
| 18 | `+0x48` | `b1b_ra_tampered` | `0x000001C8` | `0x000001C8` | 一致 | 1b 受保护子函数模拟绕过写边界后 `16(sp)` 被篡改值 |
| 19 | `+0x4C` | `b1b_cookie_tampered` | `0xDEADBEEF` | `0xDEADBEEF` | 一致 | 1b 受保护子函数 `20(sp)` 金丝雀被篡改值 |
| 20 | `+0x50` | `b1b_detect_flags` | `0x00000003` | `0x00000003` | 一致 | 尾声双检同时命中 `bit0`（金丝雀异常）+ `bit1`（影子返回异常） |
| 21 | `+0x54` | `b1b_block_cnt` | `0x00000001` | `0x00000001` | 一致 | `ret` 前阻断计数 = 1 |
| 22 | `+0x58` | `b1b_hijack_cnt` | `0x00000001` | `0x00000001` | 一致 | B 段新增劫持 = 0（经安全影子返回地址 `tp` 安全回归） |
| 23 | `+0x5C` | `sp_final` | `0x2001FF00` | `0x2001FF00` | 一致 | 终态 `sp` 精准复原 |
| 24 | `+0x60` | `hw_trap_cnt` | `0x00000000` | `0x00000000` | 一致 | 硬件异常陷入次数 = 0 |
| 25 | `+0x64` | `mtvec_restored` | `0x00000000` | `0x00000000` | 一致 | 退出前 `mtvec` 完整恢复 |
| 26 | `+0x68` | `cyc_b1b_start` | `0x000000F1` (241) | `0x000000F1` (241) | 一致 | 1b 尾声双检+恢复前 `cycle (0xC00)` |
| 27 | `+0x6C` | `cyc_b1b_end` | `0x000000FD` (253) | `0x000000FD` (253) | 一致 | 1b 尾声双检+恢复后 `cycle (0xC00)` |
| 28 | `+0x70` | `cyc_b1b_delta` | `0x0000000C` (12) | `0x0000000C` (12) | 一致 | 1b 尾声检测+影子恢复周期 = **12 cycles** |
| 29 | `+0x74` | `complete` | `0x53314232` | `0x53314232` | 一致 | 完成标志 `"S1B2"` |

- **停泊护栏**：双核 `FINAL_RA = 0x00000110 == park`，`PARK_HITS = 33/100`，停留 100 周期 0 写入。
