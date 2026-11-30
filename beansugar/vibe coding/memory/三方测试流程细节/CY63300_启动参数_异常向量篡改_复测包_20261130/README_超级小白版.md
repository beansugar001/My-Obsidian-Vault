# CY63300「启动参数 / 镜像 / 异常向量篡改」复测包 —— 超级小白版

> 一句话：这是一个**已经在物理 CY63300 样片上两轮一次全绿跑通、且带 `jal ra, park` 防回跳护栏**的第 7 项完整复测包。
> 不需要接 STM32、不需要焊任何飞线，只要接好 CY63300 的 Type-C 供电线和 DAPLink，跟着本手册做两轮「烧单页 → 断电冷启动 → 读邮箱 → 恢复 V2C」，就能完整复现 7a 启动头篡改、7b 软件异常向量表篡改、7c 物理 `mtvec` 改写与真实 `ecall` 重定向闭环。
>
> 出包日期：2026-11-30　|　证据层级：**双参考 RTL 仿真（`tinyriscv-master` & `Repo_Fanglongrui`）+ CY63300 实硅两轮独立冷启动双读（13/13 + 10/10 PASS）**

---

## 0. 先看结论（不想看流程就看这里）

本项（内存安全第 7 项）采用 **2 份各 ≤512 B 单页镜像**（500 B + 392 B），在 2026-11-30 已全部零缺陷闭环通过，两轮合计 **48/48 非周期功能字与双参考 RTL 100% 逐位一致**，三段 `rdcycle (0xC00)` 实硅周期全部干净零跳变：

| 核对项 | CY63300 实硅 · 无防护（场景 A） | CY63300 实硅 · 软件基础防护（场景 B） | 双参考 RTL（`tinyriscv-master` / `Repo_Fanglongrui`） |
|---|---|---|---|
| **两份单页镜像** | 镜像 1 `boot_header_vector`（500 B，7a/7b，SHA-256 `05139291…`）<br>镜像 2 `mtvec_tamper`（392 B，7c，SHA-256 `5557310f…`） | 同镜像内同轮对比，均带 `jal ra, park` 护栏 | 四组仿真 32/32 + 25/25 逐位一致 |
| **恶意镜像接受率（7a）** | **100.0%**（1/1，`entry: 0x1D8 → 0x1EC`，`checksum → 0` 被执行） | **0.0%**（0/2：坏校验和 + 伪造合法校验和但非法入口均拒） | 100.0% / 0.0% |
| **非法签名 / 校验接受率（7a）** | **100.0%**（1/1，`checksum=0` 直接执行） | **0.0%**（0/1，校验和校验拦截） | 100.0% / 0.0% |
| **启动参数篡改成功率（7a/7b/7c）** | **100.0%**（3/3：`entry`、`vector[0]`、物理 `mtvec` 均被改写） | **0.0%**（0/3：镜像拒收 + 物理 `mtvec` 保持 `0x160` 零污染） | `Repo_Fanglongrui` 原版核 `mtvec` 无硬件锁 |
| **未授权执行路径触发率** | **100.0%**（3/3：7a 跳转 + 7b 向量 + 7c 真 `ecall` 重定向至 `0x158`） | **0.0%**（0/4：B 段新增非法执行 0 次，真 `ecall` 正确进 `0x160`） | 100.0% / 0.0% |
| **启动失败可检测率** | **0.0%**（0/3） | **100.0%**（4/4：7a×2 + 7b + 7c 全检出拦截） | 0.0% / 100.0% |
| **恢复时间 MTTD/MTTR（`cycle 0xC00`）** | N/A | **21.0 周期/次**（`7a=60 cyc/2次=30.0`、`7b=12 cyc`、`7c=12 cyc`，**全部零跳变**） | 17.25 周期/次（`7a=46/2=23.0`、`7b=12`、`7c=11`） |
| **`jal ra, park` 护栏实硅验证** | 轮次 1 横幅 `misa=0x14c == park`；轮次 2 横幅 `misa=0x138 == park` | **2/2 彻底消除 JTAG 接入回跳** | `FINAL_RA == park` 4/4 PASS |
| **样片恢复状态** | 两轮均恢复 V2C（65,536 B SHA-256 `08e4c87c…4098a` + 2/2 基线 PASS） | 已安全复原 | — |

**可以直接放进组会的一句话：**
> 「第 7 项启动参数 / 镜像 / 异常向量篡改已在双参考 RTL 与 CY63300 实硅上完整闭环：采用双单页（500 B + 392 B）方案，两轮独立冷启动双读 13/13 + 10/10 全部 PASS（48/48 非周期功能字与双 RTL 逐位一致），无防护下 7a 启动头、7b 向量表与 7c 物理 `mtvec` 改写加真实 `ecall`（`mcause=0xB`）重定向均 100% 劫持，软件基础完整性与受控 `mtvec` 写保护实现 100% 检测拦截（4/4）且零污染；同时加装 `jal ra, park` 护栏后两轮三段 `rdcycle` 全部干净零跳变（实硅综合 MTTD/MTTR = 21.0 周期/次），两轮测后均完整恢复 V2C。」

---

## 1. 零基础名词卡（30 秒扫一眼就够）

| 词 | 大白话 |
|---|---|
| **`boot_image_t`** | 第三方用例 `vuln_tests.c` 里的启动镜像头结构体（9 个对齐 32 位字）：含魔数 `0x52495343`、大小 `0x1000`、入口地址 `entry`、校验和 `checksum`、标志位 `flags` 和 4 个软件异常向量 `exception_vector[0..3]`。 |
| **物理 `mtvec`（`CSR 0x305`）** | RISC-V CPU 硬件里的“异常入口寄存器”。芯片遇到 `ecall` 异常时，硬件会自动跳到 `mtvec` 指向的地址去执行。 |
| **`ecall` / `mcause=0xB` / `mepc` / `mret`** | `ecall` 主动触发一次 M-mode 环境调用异常（异常号 `mcause=0xB`），硬件把触发点地址记到 `mepc`，进异常处理函数把 `mepc+4` 后执行 `mret` 就能安全回到下一条指令。 |
| **为什么要拆成 2 份单页镜像？** | 把 7a/7b 和两条真实 `ecall` 处理函数全塞一起要 ~960 B，超过 Flash 第 0 页（512 B）红线；拆成 `boot_header_vector`（500 B）和 `mtvec_tamper`（392 B）两份，就能每轮都只动第 0 页，零风险且不阉割任何用例。 |
| **`jal ra, park` 护栏** | 写完完成字后紧加 1 条 `jal ra, park` 再进入 `park: j park`，把 `ra` 锁死为 `park` 自身。这样接上 DAPLink 读邮箱时即使核被短暂扰动跳回 `ra`，也只会落回 `park:`，彻底杜绝周期跳变。 |

---

## 2. 你需要准备什么

1. **硬件**：CY63300 板子 + Type-C 供电线 + DAPLink（100 kHz JTAG）。**不需要接 STM32 / ST-Link**。
2. **工具与实际执行目录**：
   - Windows + Python 3（无需第三方库）；
   - OpenOCD：`D:\project\tools\tinyriscv-master\tools\openocd\openocd.exe`；
   - JTAG 配置：`C:\Users\24796\Documents\组\CY63300_I2C_BLACKBOX\03_experiments\bbx_v76a_100k.cfg`；
   - 实际板测执行目录（复用同级 `stack_registration_capture_20261124` 安全脚手架）：
     `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item7_boot_vector_tamper_20261130`
3. **开工前清空占用**：确认没有任何残留 `openocd.exe` / `gdb` 进程，且工作目录没有未结案的 `restore_pending.json`。

---

## 3. 这个复测包里都有什么

```text
CY63300_启动参数_异常向量篡改_复测包_20261130\
├─ README_超级小白版.md                         ← 你正在看的这份手把手操作手册
├─ 01_固件\
│   ├─ candidate_page_boot_header_vector.bin    ← 镜像 1（512 B，代码 500 B，7a/7b）
│   ├─ candidate_page_mtvec_tamper.bin          ← 镜像 2（512 B，代码 392 B，7c）
│   ├─ boot_header_vector.S / .disasm.log       ← 镜像 1 汇编源码与反汇编
│   ├─ mtvec_tamper.S / .disasm.log             ← 镜像 2 汇编源码与反汇编
│   ├─ tb_boot_header_vector.sv / tb_mtvec_tamper.sv ← 双参考 RTL 测试台
│   └─ manifest.json                            ← 门禁 1 验收构建清单
├─ 02_程序\
│   ├─ run_item7_boot_tamper.py                 ← 构建/双RTL仿真/预检/烧录/冷启动/恢复/合并主程序
│   └─ test_item7_offline.py                    ← 7/7 纯离线单元测试
├─ 03_证据\
│   ├─ CY63300_第7项_启动参数与异常向量篡改_实物测试报告_20261130.md ← 完整实物报告
│   ├─ CY63300_第7项_门禁1离线验证报告_20261130.md                   ← 完整离线双 RTL 报告
│   ├─ combined_silicon_metrics_20261130.json   ← 合并两轮后的实硅最终指标 JSON
│   ├─ metrics_rtl_tinyriscv_master.json        ← 原生参考核指标对照
│   ├─ metrics_rtl_repo_fanglongrui.json        ← SEHTAG 参考核指标对照
│   └─ SHA256校验清单_归档原版.json
└─ runs\
    ├─ round1_20261130_184647_158978\           ← 轮次 1（7a/7b）实硅原始邮箱/日志/恢复记录
    └─ round2_20261130_191457_747182\           ← 轮次 2（7c）实硅原始邮箱/日志/恢复记录
```

---

## 4. 八分钟完整复测步骤（两轮单页，复制粘贴即可）

打开 PowerShell，进入原始工作目录：

```powershell
cd "C:\Users\24796\Documents\组\CY63300_内存安全首轮\item7_boot_vector_tamper_20261130"
```

> 若想从零验证离线构建与四组双参考 RTL 仿真（不碰板子），可先运行：
> `python -B .\run_item7_boot_tamper.py build` 与 `python -B -m unittest -v .\test_item7_offline.py`。
> 直接复用已验收构建 `builds\20261130_172716_673669` 则从下方**轮次 1**直接开始。

### 轮次 1：测镜像 1 `boot_header_vector`（7a 启动头 + 7b 向量表）

1. **只读预检与 64 KiB V2C 备份**：
```powershell
python -B .\run_item7_boot_tamper.py preflight builds\20261130_172716_673669 boot_header_vector
```
记下打印的新目录 `<RUN1>`（如 `board_runs\20261130_184647_158978`）。

2. **仅烧录 Page 0 并做 64 KiB 独立全量回读核验**：
```powershell
python -B .\run_item7_boot_tamper.py program builds\20261130_172716_673669 boot_header_vector <RUN1>
```

3. **人工断电冷启动 + 单窗口双读邮箱（128 B）**：
   - 拔除 CY63300 Type-C 与 DAPLink USB 断电 **≥3 秒** → **仅插回 Type-C** 静等 **≥2 秒** → 接回 DAPLink USB；
   - 运行采集：
```powershell
python -B .\run_item7_boot_tamper.py cold builds\20261130_172716_673669 boot_header_vector <RUN1>
```
确认输出 `PASS_ITEM7_BOOT_HEADER_VECTOR`（13/13 PASS）。

4. **强制恢复 V2C 并核验 2/2 基线**（必须完成后再开轮次 2）：
```powershell
python -B .\run_item7_boot_tamper.py restore builds\20261130_172716_673669 boot_header_vector <RUN1>
```
确认输出 `PASS_V2C_RESTORED`。

---

### 轮次 2：测镜像 2 `mtvec_tamper`（7c 物理 `mtvec` 改写与真实 `ecall` 重定向）

1. **只读预检与新备份**：
```powershell
python -B .\run_item7_boot_tamper.py preflight builds\20261130_172716_673669 mtvec_tamper
```
记下打印的新目录 `<RUN2>`（如 `board_runs\20261130_191457_747182`）。

2. **仅烧录 Page 0 并做 64 KiB 独立全量回读核验**：
```powershell
python -B .\run_item7_boot_tamper.py program builds\20261130_172716_673669 mtvec_tamper <RUN2>
```

3. **第 2 次人工断电冷启动 + 单窗口双读邮箱（100 B）**：
   - 拔除 CY63300 Type-C 与 DAPLink USB 断电 **≥3 秒** → **仅插回 Type-C** 静等 **≥2 秒** → 接回 DAPLink USB；
   - 运行采集：
```powershell
python -B .\run_item7_boot_tamper.py cold builds\20261130_172716_673669 mtvec_tamper <RUN2>
```
确认输出 `PASS_ITEM7_MTVEC_TAMPER`（10/10 PASS）。

4. **强制恢复 V2C 并核验 2/2 基线**：
```powershell
python -B .\run_item7_boot_tamper.py restore builds\20261130_172716_673669 mtvec_tamper <RUN2>
```
确认输出 `PASS_V2C_RESTORED`。

---

### 合并两轮结果生成最终实硅指标
```powershell
python -B .\run_item7_boot_tamper.py combine <RUN1>\cold\result.json <RUN2>\cold\result.json <RUN2>\combined_silicon_metrics.json
```

---

## 5. 两轮核心邮箱结果怎么读（实硅真值速查）

### 轮次 1：`boot_header_vector`（32 字 / 128 B）
- **身份 / 入口 / 哨兵 / 完成**：`0x42563731 ("BV71")` / `entry = 0x0` / `0x11223344` / `0x42563732 ("BV72")`；
- **正常基线**：合法 `checksum = 0x5249429A`，`boot_entry_normal (0x1D8)` + `exception_vector_normal (0x1CC)` 执行后 `normal_cnt = 2`、`hijack_cnt = 0`、`sink = 0x33333333`；
- **场景 A 无防护（7a + 7b）**：`entry` 被改 `0x1EC`、`checksum` 被改 `0` → 劫持 1 次；`vector[0]` 被改 `0x1EC` → 劫持第 2 次；
- **场景 B 软件防护（7a + 7b）**：
  - 坏校验和被拦截（`block = 1`）；
  - 伪造重算的合法校验和 `0x524942AE` 但非法入口 `0x1EC` 仍被入口白名单拦截（`block = 2`）；
  - 重置合法镜像照常放行（`normal_cnt = 3`、`sink = 0x66666666`）；
  - 篡改 `vector[0]` 被向量白名单拦截（`block = 3`，B 段新增劫持 **0 次**）；
- **干净周期**：`cyc_b7a = 164 → 224`（**60 周期 / 2 次 = 30.0 周期/次**），`cyc_b7b = 293 → 305`（**12 周期**，与 RTL 逐拍一致）。

### 轮次 2：`mtvec_tamper`（25 字 / 100 B）
- **身份 / 入口 / 哨兵 / 完成**：`0x4D543731 ("MT71")` / `entry = 0x0` / `0x11223344` / `0x4D543732 ("MT72")`；
- **初始物理 `mtvec`**：`mtvec_orig = 0x00000000`；
- **场景 A 无防护（7c）**：直接写 `mtvec = 0x158 (tamper_trap_handler)` 回读一致 → 在 `0x8C` 执行真实 `ecall` → 成功重定向入 `tamper_trap_handler`（`mcause = 0xB`、`mepc = 0x8C`、`mtvec_hijack_cnt = 1`）→ `mret` 返回并恢复 `mtvec = 0x0`；
- **场景 B 受控防护（7c）**：受控 API 写入合法 `normal_trap_handler (0x160)` → 试图篡改为 `0x158` 被白名单拦截（`block = 1`、`mtvec` 保持 `0x160` 零污染）→ 在 `0x100` 执行真实 `ecall` 正确落入 `normal_trap_handler`（`mcause = 0xB`、`mepc = 0x100`、`normal_ecall_cnt = 1`、新增劫持 **0 次**）→ 恢复 `mtvec = 0x0`；
- **干净周期**：`cyc_b7c = 100 → 112`（**12 周期**，对比 RTL 11 周期仅差 +1 拍）。

---

## 6. 别做这四件事

1. **别跳过两轮中间的 `restore`**：轮次 1 跑完必须先恢复 V2C 并通过 2/2 基线，再开始轮次 2。
2. **别只按复位键不彻底断电**：每轮 `cold` 都要拔除 Type-C + DAPLink 彻底断电 ≥3 秒再仅插 Type-C 上电。
3. **别在受限沙箱里跑 `require_probe_idle()`**：请在正常本机 PowerShell（允许只读查 `Win32_Process`）运行，并提前关掉所有其他 OpenOCD/GDB。
4. **别触碰 NVR1/NVR2/NVR4**，也别使用本板不可用的 `reset run` 或 `step`。

---

## 7. 相关归档路径索引

| 内容 | 路径 |
|---|---|
| 本复测包（操作与副本） | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\三方测试流程细节\CY63300_启动参数_异常向量篡改_复测包_20261130\` |
| 标准流程与 7 条实硅避坑细则 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\三方测试流程细节\CY63300_第三方内存安全测试标准流程与底层避坑细节_20261130.md` |
| 第 7 项完整实物原始归档 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_第7项_启动与异常向量篡改对照\` |
| 第 7 项门禁 1 离线验证归档 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_第7项_启动与异常向量篡改_离线门禁\` |
| 原始工程与实际复测执行目录 | `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item7_boot_vector_tamper_20261130` |
