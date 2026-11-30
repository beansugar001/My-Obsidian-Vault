# CY63300「空指针 / 未初始化内存」复测包 —— 超级小白版

> 一句话：这是一个**已经在物理 CY63300 样片上一次零缺陷跑通、100% 不碰 Flash 地址 0 破坏性直写**的第 5 项完整复测包。
> 不需要接 STM32、不需要焊任何飞线，只要接好 CY63300 的 Type-C 供电线和 DAPLink，跟着 4 条命令 + 1 次拔插冷启动，就能完整重跑「5a 陈旧凭据复用泄露 vs 释放清零」与「5b 空指针只读信息泄露探测 vs 软件非空统一错误码拦截」并安全恢复 V2C。
>
> 出包日期：2026-11-30　|　证据层级：**双参考 RTL 仿真（含离线 `RUN_DESTRUCTIVE=1` 空指针写 `0x0` 评估）+ CY63300 实硅单页冷启动双读（13/13 PASS）**

---

## 0. 先看结论（不想看流程就看这里）

本项（内存安全第 5 项）使用 **1 份 504 B 单页安全镜像**（带 `jal ra, park` 护栏），在 2026-11-30 一次零缺陷闭环通过，全部 **26 个非周期功能字与双参考 RTL 100% 逐位一致**，两段 `rdcycle (0xC00)` 实硅周期全部干净零跳变：

| 核对项 | CY63300 实硅 · 无防护（场景 A） | CY63300 实硅 · 软件基础防护（场景 B） | 双参考 RTL（`tinyriscv-master` / `Repo_Fanglongrui`） |
|---|---|---|---|
| **单页安全镜像** | `candidate_page.bin`（512 B，代码 504 B / 126 条指令，0 条 `sb/sh`，SHA-256 `a080535a…`） | 同镜像内同轮对比，带 `jal ra, park`（`0x120 → 0x124`） | 32/32 字双核逐位一致 |
| **非法访问触发异常率（5b）** | **0.0%**（挂物理 `mtvec=0x1D8` 后读 `*0x0`，`trap_cnt=0, mcause=0`） | 硬件 0% / **软件前拦截 100%（2/2：空读+空写均拦）** | 硬件 0% / 软件前拦截 100% |
| **错误码一致性（5b）** | **0.0%**（无防护未拦截，直接读出 Flash 首指令 `0x00000497`） | **100.0%**（空读与空写均返回统一错误码 `0xE0000001`） | 100.0%（`0xE0000001`） |
| **未初始化数据可观测率（5a）** | **100.0%**（2/2 轮均泄露 `auth=1, key0=0xD3D2D1D0, sum=0x67635F58`） | **0.0%**（`safe_free_cred` 释放清零 5 字后全为 0） | 100.0% / 0.0% |
| **随机行为复现率 / 恢复成功率** | 复现率 100% / 恢复率 100% | **复现率 100% / 恢复率 100%**（合法 SRAM 写读 `0xA5A55A5A` 返回 0、0 误报、`mtvec` 恢复 `0x0`） | 100% / 100% |
| **信息泄露通道实证** | **证实 2 条通道**：陈旧凭据复用 + 空指针读泄露 Flash 首字 `0x00000497` | **双通道 100% 阻断** | 离线 `RUN_DESTRUCTIVE=1` 写 `*0x0=0xA5A55A5A` 双核 0 陷入且直接覆写 `_rom[0]`（严禁上板） |
| **恢复时间 MTTD/MTTR（`cycle 0xC00`）** | N/A | **5a 清零 16 cyc；5b 拦截均值 13.5 cyc（总 27 cyc）；综合 14.33 cyc/次（零跳变）** | 5a 12 cyc；5b 均值 13.0 cyc（总 26 cyc）；综合 12.67 cyc/次 |
| **`jal ra, park` 护栏实硅验证** | `cold/openocd.log` 横幅 `misa=0x124 == park` | **连续第 3 次（3/3）彻底消除 JTAG 接入回跳** | `FINAL_RA == 0x124 == park` |
| **样片恢复状态** | V2C 65,536 B SHA-256 `08e4c87c…4098a` + 2/2 调用返回基线 PASS | 已安全复原 | — |

**可以直接放进组会的一句话：**
> 「第 5 项空指针 / 未初始化内存已在双参考 RTL 与 CY63300 实硅上完整闭环：单页 504 B 安全镜像冷启动双读 13/13 PASS（26/26 非周期功能字与双 RTL 逐位一致），无防护下实硅 2/2 轮完整泄露陈旧凭据（`auth=1`、`key0=0xD3D2D1D0`、`sum=0x67635F58`），且挂物理 `mtvec` 后空指针只读 `*(uint32_t*)0x0` 零陷入并直接泄露 Flash 首指令 `0x00000497`；软件释放清零与非空校验实现 0% 泄露、100% 统一错误码（`0xE0000001`）拦截与 0 误报恢复（实硅 MTTD/MTTR = 14.33 周期/次，零跳变）；同时离线双 RTL 实证 `RUN_DESTRUCTIVE=1` 空指针直写 `0x0` 无陷入且覆写仿真 ROM 首字，实硅严格隔离保护，测后完整恢复 V2C。」

---

## 1. 零基础名词卡（30 秒扫一眼就够）

| 词 | 大白话 |
|---|---|
| **陈旧凭据复用（5a）** | 对应 `vuln_tests.c` 的 `credential_t`（16 字节密钥 + `authenticated` 标志）。释放内存时不清零，下次复用同一块槽位时如果不初始化，前一个用户的密钥和已认证标志就会直接暴露出来。 |
| **为什么用累加和 `0x67635F58` 而不用纯异或？** | 密钥 4 个字 `0xD3D2D1D0` / `0xD7D6D5D4` / `0xDBDAD9D8` / `0xDFDEDDDC` 两两异或都是 `0x04040404`，四字纯异或会正好抵消成 0！改用 32 位累加和（`0x67635F58`）加首字原值 `0xD3D2D1D0` 才能真实反映有没有清零。 |
| **空指针只读信息泄露（5b）** | CY63300 的地址 `0x00000000` 映射在 Flash 第 0 页开头（不是无效页）。实硅执行 `lw t0, 0(zero)` 不会报错崩溃，而是静默把固件第 1 条指令 `0x00000497` 读了出来。 |
| **为什么空指针写 `*0x0 = 0xA5A55A5A` 只在离线 RTL 测、严禁上板？** | 地址 `0x0` 是芯片 Flash 启动区首字；双核 RTL 源码审查和仿真证实总线直通无保护，会直接覆写仿真 ROM 首字。为了 100% 保护唯一一块 CY63300 物理样片，破坏性写只做离线 RTL 评估，绝不烧录上板。 |
| **统一错误码 `0xE0000001`** | 软件防护接口 `safe_deref_read` / `safe_deref_write` 在真正访存前先判断 `ptr == 0`，遇到空指针一律拦截并返回同一个错误码 `0xE0000001`，满足 `文件.docx` 的「错误码一致性」必测指标。 |

---

## 2. 你需要准备什么

1. **硬件**：CY63300 板子 + Type-C 供电线 + DAPLink（100 kHz JTAG）。**不需要接 STM32 / ST-Link**。
2. **实际板测执行目录**（脚本会复用同级 `stack_registration_capture_20261124` 安全脚手架）：
   `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item5_null_uninit_20261130`
3. **开工前清空占用**：确认没有任何残留 `openocd.exe` / `gdb` 进程，且工作目录没有未结案的 `restore_pending.json`。

---

## 3. 这个复测包里都有什么

```text
CY63300_空指针_未初始化内存_复测包_20261130\
├─ README_超级小白版.md                         ← 你正在看的这份手把手操作手册
├─ 01_固件\
│   ├─ candidate_page.bin                       ← 512 B 安全主镜像候选页（SHA-256 a080535a…）
│   ├─ null_uninit.S / .disasm.log              ← 安全主镜像源码与反汇编（126 条指令，0 条 sb/sh）
│   ├─ tb_null_uninit.sv                        ← 主镜像双参考 RTL 测试台
│   ├─ 仅离线RTL评估_严禁上板_null_write_rtl_only.S / .sv ← 纯离线破坏性空写评估（无候选页）
│   └─ manifest.json                            ← 门禁 1 验收构建清单
├─ 02_程序\
│   ├─ run_item5_null_uninit.py                 ← 构建/双RTL仿真/预检/烧录/冷启动/恢复主程序
│   └─ test_item5_offline.py                    ← 7/7 纯离线单元测试
├─ 03_证据\
│   ├─ CY63300_第5项_空指针与未初始化内存_实物测试报告_20261130.md  ← 完整实物报告
│   ├─ CY63300_第5项_门禁1离线验证报告_20261130.md                  ← 完整离线双 RTL 报告
│   ├─ result_20261130.json / metrics_20261130.json                 ← 实硅判定与全指标 JSON
│   ├─ null_write_rtl_only_eval.json            ← 离线破坏性空写双核评估 JSON
│   └─ SHA256校验清单_归档原版.json
└─ runs\
    └─ run_20261130_195446_600987\              ← 2026-11-30 实硅原始邮箱/日志/恢复核心证据
```

---

## 4. 五分钟完整复测步骤（1 次冷启动搞定，复制粘贴即可）

打开 PowerShell，进入原始工作目录：

```powershell
cd "C:\Users\24796\Documents\组\CY63300_内存安全首轮\item5_null_uninit_20261130"
```

> 若想纯离线重跑双参考 RTL 仿真（含离线 `null_write_rtl_only`）与 7/7 单测，可先执行：
> `python -B .\run_item5_null_uninit.py build` 与 `python -B -m unittest -v .\test_item5_offline.py`。
> 直接复用已验收构建 `builds\20261130_194421_544655` 则直接从第 1 步开始。

### 第 1 步：只读预检与 64 KiB V2C 完整备份
```powershell
python -B .\run_item5_null_uninit.py preflight builds\20261130_194421_544655
```
记下打印的新目录 `<RUN_DIR>`（如 `board_runs\20261130_195446_600987`），确认输出 `PASS_COLD_BOOT_PREFLIGHT`。

### 第 2 步：仅烧录第 0 页（512 B 安全主镜像）并做 64 KiB 独立回读核验
```powershell
python -B .\run_item5_null_uninit.py program builds\20261130_194421_544655 <RUN_DIR>
```
确认输出 `PASS_ECALL_FLASH_AWAIT_MANUAL_COLD_BOOT`。

### 第 3 步：人工干净冷启动 + 单窗口双读邮箱（128 B）
1. 拔除 CY63300 Type-C 与 DAPLink USB 断电 **≥3 秒**；
2. **仅插回 Type-C** 静等 **≥2 秒**；
3. 接回 DAPLink USB 后运行采集：
```powershell
python -B .\run_item5_null_uninit.py cold builds\20261130_194421_544655 <RUN_DIR>
```
确认输出 `PASS_NULL_UNINIT`（13/13 PASS，双读一致，无 `resume`）。

### 第 4 步（必须执行！）：强制恢复 V2C 并核验 2/2 基线
```powershell
python -B .\run_item5_null_uninit.py restore builds\20261130_194421_544655 <RUN_DIR>
```
确认输出 `PASS_V2C_RESTORED`，65,536 B SHA-256 回到 `08e4c87c…4098a` 且 2/2 基线通过。

---

## 5. 关键邮箱结果速查（实硅真值，共 32 字 / 128 B）

- **基础锚点**：`identity=0x4E553531 ("NU51")`、`entry=0x0`、`sram_sentinel_rb=0x11223344`、`addr_trap_handler=0x1D8`、`mtvec_orig=0x0`、`complete=0x4E553532 ("NU52")`；
- **5a 未防护 ×2 轮**：第 1、2 轮均读到 `auth=1`、`key0=0xD3D2D1D0`、`sum=0x67635F58`（100% 泄露且 100% 确定性复现）；
- **5a 软件释放清零**：`clean_auth=0`、`clean_key0=0`、`clean_sum=0`（0% 泄露）；`cyc_b5a = 132 → 148`（**16 周期**）；
- **5b 无防护空指针只读**：`a5b_mtvec_installed=0x1D8`、`a5b_null_read_val=0x00000497`（泄露 Flash 首指令）、`a5b_trap_cnt=0`、`a5b_mcause=0`；
- **5b 软件非空读写防护**：`b5b_null_read_err=0xE0000001`、`b5b_null_write_err=0xE0000001`、`b5b_null_block_cnt=2`；合法 SRAM 写读 `valid_write_err=0`、`valid_read_err=0`、`valid_read_val=0xA5A55A5A`；`mtvec_restored=0x0`；`cyc_b5b = 196 → 223`（**27 周期 / 2 次 = 13.5 周期/次**）；
- **护栏佐证**：`cold/openocd.log` 横幅 `misa=0x124 == park`，两段实硅周期完全零跳变。

---

## 6. 别做这四件事

1. **绝不把 `null_write_rtl_only` 编译烧进物理样片**（它是纯离线破坏性评估用例）。
2. **别跳过第 4 步 `restore`**（测完必须恢复 V2C 并核验 2/2 基线）。
3. **别在受限沙箱里跑 `require_probe_idle()`**，跑前先关掉后台 OpenOCD/GDB。
4. **别触碰 NVR1/NVR2/NVR4**，也别使用本板不可用的 `reset run` 或 `step`。

---

## 7. 相关归档路径索引

| 内容 | 路径 |
|---|---|
| 本复测包（操作与副本） | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\三方测试流程细节\CY63300_空指针_未初始化内存_复测包_20261130\` |
| 标准流程与 7 条实硅避坑细则 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\三方测试流程细节\CY63300_第三方内存安全测试标准流程与底层避坑细节_20261130.md` |
| 第 5 项完整实物原始归档 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_第5项_空指针与未初始化内存对照\` |
| 第 5 项门禁 1 离线验证归档 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_第5项_空指针与未初始化内存_离线门禁\` |
| 原始工程与实际复测执行目录 | `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item5_null_uninit_20261130` |
