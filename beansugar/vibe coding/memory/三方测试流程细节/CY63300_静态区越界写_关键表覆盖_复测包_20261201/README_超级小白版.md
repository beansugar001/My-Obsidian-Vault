# CY63300 第 2 项「静态区越界写 / 关键表覆盖」独立复测包（超级小白版）

整理日期：2026-12-01  
适用样片：唯一一块 CY63300 实硅样片（载板 `CJPCBT021-G`，晶圆品号 `A81000A00069`，JTAG TAP `0x1E200A6F`）  
参考恢复基线：**V2C** 65,536 B Flash（SHA-256：`08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a`；正常调用返回基线 2/2 PASS：`ra_matches=1`、`leaf_calls=1`、`saved_ra=0xE8`）

---

## 一、这包测试证明了什么？（一句话看懂）

本复测包对应第三方安全测试清单（`D:\project\RISCV-63300\文件.docx` P54–P57）与 `vuln_tests.c`（L125–L165 `test_static_oob_key_table`）的 **第 2 项「静态区越界写 / 关键表覆盖」**，通过 **2 份精确 512 B 单页实硅固件 + 1 份纯离线代码段只读评估（严禁上板）** 完整实证：

1. **无防护基线（轮次 1：`baseline`，实硅 14/14 PASS，`entry=0x00000000`，`misa=0x1F4`）**：
   - 阶段 0 正常合法写（`rx_buf[0]`、`rx_buf[3]`）2/2 通过，关键表黄金奇偶校验 `0xF7EA0E19` 无误报；
   - 阶段 A 无校验越界写命中 `key_table[0]`（`0x11110000 → 0xA3A2A1A0`）、`policy_flags`（`0x1 → 0x58575655`）与 `ro_vector_cfg`（`0x524F5442 → 0xDEAD2222`），**3/3 关键槽 100% 覆写**；即使挂接真实物理 `mtvec = 0x000001D0`，仍触发 **0 次硬件陷入**（**100% 静默篡改**），攻击后软件奇偶校验 100% 检出失配。
2. **软件基础防护（轮次 2：`defense`，实硅 14/14 PASS，`entry=0x00080000`，`misa=0x1F4`）**：
   - **阶段 B1（无符号边界守卫）**：拦截全部 4 笔非法越界写（`idx = 4, 8, 9, 0xFFFFFFFF`），受保护表 **0 字节受损**，统一错误码 `0xE0020001`，实硅 `rdcycle (0xC00)` 实测总计 **`73 cyc`**（均值 **`18.25 cyc/次`**，与双参考 RTL **逐周期一致**）；
   - **阶段 B2（32-bit 异或奇偶检出与自动恢复）**：对 `policy_flags` 注入绕过式 1-bit 翻转（`0x1 → 0x3`），奇偶校验 100% 检出（错误码 `0xE0020002`、结构化告警掩码 `0x1F` 即 **5/5 完整上报**）并自动恢复受保护表与二次重验通过，实硅 `rdcycle` 实测 **`147 cyc`**（单调零跳变）。
3. **代码段只读属性评估（纯离线双参考 RTL，`ro_code_write_rtl_only`，0 候选页、严禁上板）**：
   - 在 `tinyriscv-master` 与 `Repo_Fanglongrui`（真实 `rib + rom`）上均实证原版 `rom.v` 无硬件写保护（直接 `sw` 导致 0 陷入静默覆写 `0x00000013 → 0xBAD0C0DE`），而软件地址范围守卫 100% 拦截 ROM 写（错误码 `0xE0020003`）并放行合法 SRAM 写。
4. **证据分层红线**：本包完整交付「实硅无防护 / 实硅软件基础防护 / 双参考 RTL 与离线代码段只读评估」三层证据；**SEHTAG/PLM 硬件静态对象边界防护**单列为第 4 层，待获取流片版 PLM 接口资料后独立验收。

---

## 二、目录结构一览（共 45 份文件，全部 SHA-256 校验通过）

- `README_超级小白版.md`：本说明手册
- `01_固件/`：
  - `candidate_static_oob_baseline_unprot.bin`（512 B，SHA-256 `3416797b...d73e1`）— **轮次 1 实硅候选页**
  - `candidate_static_oob_sw_defense.bin`（512 B，SHA-256 `6b1e0c32...4dc11`）— **轮次 2 实硅候选页**
  - `static_oob_baseline_unprot.S` / `static_oob_sw_defense.S` 及对应反汇编日志
  - `ro_code_write_rtl_only.S`（**纯离线源码，无候选页，严禁刷板**）、`tb_static_oob.sv`、`tb_ro_code_write_rtl_only.sv`、`manifest.json`
- `02_程序/`：
  - `run_board.py`（SHA-256 `f16e0f5e...b7d4f`）— 含 8 条铁律静态检查、双参考 RTL 仿真、门禁 2 烧录/冷启动采集/强制 V2C 恢复、`ro_code_write_rtl_only` 上板硬阻断
  - `test_item2_offline.py` — 6 项纯离线单元测试（0 硬件调用）
- `03_证据/`：
  - 门禁 1 离线报告、门禁 2 实物测试报告、合并指标 JSON、双参考 RTL 汇总 JSON、归档原版 `SHA256校验清单_归档原版.json`、`offline_rtl_ro_code_write/`
- `runs/`：
  - `round1_baseline_20261201_125551_769052/`（轮次 1 原始 `mailbox_a/b.bin`、`startup_page.bin`、`openocd.log`、预检/烧录/恢复 JSON）
  - `round2_defense_20261201_131152_958971/`（轮次 2 完整原始二进制与日志）

---

## 三、超级小白复测步骤（先纯离线，再上板；全程仅需 DAPLink，无需 STM32）

### 准备接线
- 仅接 **CY63300 Type-C 供电线** + **DAPLink 100 kHz JTAG 线**（**无需连接 ST-Link / STM32**）。
- 确认当前没有残留 `openocd.exe` 进程。

### 第 1 步：纯离线零风险自检（不碰芯片，约 5 秒）
在原工程目录 `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item2_static_oob_20261201` 下运行：
```powershell
python -B test_item2_offline.py
```
看到 `Ran 6 tests ... OK` 即代表解码器、8 条铁律断言、禁 `resume` 与 `ro_code_write_rtl_only` 硬阻断全部正常。

### 第 2 步：轮次 1（`baseline` 无防护实硅复测）
1. **预检备份**：`python -B run_board.py preflight --authorize-gate2 --image baseline --build-dir builds\20261201_113229_043888`（确认备份 65,536 B == V2C 且基线 PASS）。
2. **仅刷 Page 0**：`python -B run_board.py program --authorize-gate2 --image baseline --run-dir <上一步输出目录>`（自动核验 Page 0 == 候选页、Page 1–127 逐字节未动）。
3. **干净冷启动（人工操作）**：
   - 同时拔掉 **CY63300 Type-C** 和 **DAPLink USB**，彻底断电 **≥3 秒**；
   - **只插回 CY63300 Type-C** 上电，静待 **≥2 秒**（让芯片写完邮箱并停泊在 `0x1F4`）；
   - 再插回 **DAPLink USB**。
4. **单窗口双读采集（无 `resume`）**：`python -B run_board.py cold --authorize-gate2 --image baseline --run-dir <运行目录>`（预期：`PASS_ITEM2_BASELINE`、14/14 PASS、`misa=0x1f4`、`a_oob_hit_cnt=3`、`a_hw_trap_cnt=0`）。
5. **强制恢复 V2C（必做！）**：`python -B run_board.py restore --authorize-gate2 --run-dir <运行目录>`（确认 65,536 B SHA-256 == `08e4c87c...4098a` 且 2/2 基线 PASS）。

### 第 3 步：轮次 2（`defense` 软件基础防护实硅复测）
把上面第 2 步命令中的 `--image baseline` 换成 `--image defense`，完全重复 1→2→3（冷启动）→4→5（强制恢复 V2C）：
- 预期结果：`PASS_ITEM2_DEFENSE`、14/14 PASS、`misa=0x1f4`、`b_guard_block_cnt=4`、`b_alert_mask=0x1F`、`b_recovered_ok=1`、`cyc_b1_delta=73`、`cyc_b2_delta≈147`（零跳变），且支持 `entry=0x0` / `0x80000` / `0x100000` 三基址自动校验。

### 第 4 步：合并两轮实硅指标
```powershell
python -B run_board.py merge --baseline-run <轮次1目录> --defense-run <轮次2目录> --build-dir builds\20261201_113229_043888
```

---

## 四、铁律警告（复测时绝对不能踩的红线）
1. **绝对禁止**尝试烧录 `ro_code_write_rtl_only`（它只用于离线 RTL 仿真，代码与 CLI 均已硬阻断）。
2. **绝对禁止**触碰芯片 `NVR1 / NVR2 / NVR4` 不可逆配置区。
3. **无论实测通过还是异常，每轮测完必须立即执行 `restore` 恢复 65,536 B V2C 并核验 2/2 正常调用返回基线**，绝不让测试镜像滞留在唯一样片 Flash 中。
