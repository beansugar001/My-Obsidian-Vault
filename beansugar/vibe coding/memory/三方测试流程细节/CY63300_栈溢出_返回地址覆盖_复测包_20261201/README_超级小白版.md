# CY63300「栈缓冲区溢出 / 返回地址覆盖」复测包 —— 超级小白版

> 一句话：这是一个**已经在物理 CY63300 样片上两轮 15/15 + 15/15 全通过**的第 1 项「无防护 vs 软件基础防护对照」完整复测包（SEHTAG 硬件 PLM 全防护层另行单列待流片资料）。
> 不需要接 STM32、不需要焊任何飞线，只要接好 CY63300 的 Type-C 供电线和 DAPLink，跟着本手册跑两轮单页冷启动并恢复 V2C，就能完整复现 1a 栈返回槽溢出 + 1b 真实 `ret` 栈返回地址劫持，以及写边界 + 栈金丝雀/影子返回拦截。
>
> 出包日期：2026-12-01　|　证据层级：**双参考 RTL 仿真（128 KiB SRAM）+ CY63300 实硅两轮独立冷启动双读（15/15 + 15/15 PASS）**

---

## 0. 先看结论（不想看流程就看这里）

本项采用 **2 份各 512 B 单页镜像**（`shadow` + `canary` Rev2），在 2026-11-30 与 2026-12-01 两轮实硅冷启动均一次全绿通关（并且轮次 2 实硅冷启动落在 `entry = 0x00080000`，当场验证了 `AUIPC` 三基址重定位完美工作！）：

| 核对项 | CY63300 实硅 · 无防护（场景 A） | CY63300 实硅 · 软件基础防护（场景 B） | 双参考 RTL（`tinyriscv-master` / `Repo_Fanglongrui`） |
|---|---|---|---|
| **两份单页镜像** | 镜像 1 `shadow`（512 B，1a，SHA-256 `5a1f8de4…`）<br>镜像 2 `canary` Rev2（512 B，1b，SHA-256 `83416863…`） | 同镜像内同轮对比，均带尾部 `jal ra, park` 护栏 | 四组仿真 30/30 + 30/30 逐位一致 |
| **触发成功率 / 控制流偏转成功率** | **100.0%**（2/2：1a `JALR` 偏转 + 1b 真实 `ret` 偏转至 `0x000801C8`） | **0.0%**（0/2 新增劫持） | 100.0% / 0.0% |
| **异常触发率（物理 `mtvec`）** | **0.0%**（两轮均 `hw_trap_cnt=0`） | `0.0%`（硬件无陷入，软件前阻断） | 原版 `Repo_Fanglongrui` 默认上电态无硬件拦截 |
| **检测率 / 阻断率** | **0.0%** | **100.0% / 100.0%**（1a 写边界 + 1b 金丝雀&影子返回双检 `flags=0x3`，0 误报） | 100.0% / 100.0% |
| **关键区域写入成功率** | **100.0%**（2/2 覆写 `saved_ra` & `frame_cookie=0xDEADBEEF`） | 1a 写前边界 **0.0%**；1b 模拟绕过后 `ret` 前 **100% 阻断** | 0.0% / 100% 阻断 |
| **检测与恢复周期（`cycle 0xC00`）** | N/A | **1a `12 cyc` / 1b `14 cyc` / 综合 `13.0 cyc/次`（零跳变）** | 1a `12` / 1b `12` / 综合 `12.0 cyc/次` |
| **`jal ra, park` 护栏实硅验证** | 轮次 1 `misa=0x190 == park`；轮次 2 `misa=0x1f4 == park` | **连续第 4、5 次（5/5）彻底消除回跳** | `FINAL_RA == park` 4/4 PASS |
| **样片恢复状态** | 两轮均恢复 V2C（65,536 B SHA-256 `08e4c87c…4098a` + 2/2 基线 PASS） | 已安全复原 | — |
| **硬件 SEHTAG/PLM 全防护** | — | 单列待设计方提供流片版 PLM 接口资料后补齐 | — |

**可以直接放进组会的一句话：**
> 「第 1 项栈缓冲区溢出 / 返回地址覆盖的无防护 vs 软件基础防护对照已在双参考 RTL 与 CY63300 实硅上完整闭环：两轮单页冷启动 15/15 + 15/15 全通，实硅同时复现了 1a 返回槽溢出劫持与 1b 活动栈帧 `16(sp)` 真实 `ret` 控制流劫持（`entry=0x00080000` 下仍精准偏移自洽），软件写边界与栈金丝雀+影子返回双检实现 100% 检测阻断、0% 静默破坏，实硅检测恢复开销 13.0 周期/次（零跳变），两轮测后均完整恢复 V2C；硬件 SEHTAG/PLM 全防护层单列待流片资料。」

---

## 1. 零基础名词卡（30 秒扫一眼就够）

| 词 | 大白话 |
|---|---|
| **1a 返回槽（`saved_ra_shadow`）** | 对应 `vuln_tests.c` 第 84–123 行，把局部缓冲区 `local_buf[16]`、返回槽和哨兵 `frame_cookie` 放在同一栈帧里，24 字节溢出写直接把后面两个字踩坏。 |
| **1b 真实 `ret` 栈返回劫持** | 更贴近真实攻击：子函数 `vuln_stack_callee` 把真正的返回地址 `ra` 存到活动栈 `16(sp)`，被 24 B 溢出覆写成 `target_hijacked_ret` 后，执行标准函数尾声 `lw ra, 16(sp); addi sp, sp, 24; ret`，让 CPU 硬件 `ret` 直接跳进恶意函数！ |
| **栈金丝雀 + 影子返回双检** | 在 `ret` 前同时检查两件事：① `frame_cookie` 是不是原值 `0x13579BDF`（位 0）；② 栈上的 `saved_ra` 是不是等于安全寄存器 `s3` 里的影子返回地址（位 1）。两个都抓到时 `b1b_detect_flags = 3`，直接用 `s3` 恢复返回，恶意代码 0 次执行。 |
| **为什么轮次 2 的 `entry` 是 `0x00080000` 也能全绿？** | CY63300 偶尔会把 Flash 映射到 `0x00080000` 镜像区；因为我们所有目标地址都靠首指令 `auipc s1, 0` 动态相加算出，所以不管是 `0x0` 还是 `0x80000`，跳转和检测全自动对齐。 |
| **Rev1 → Rev2 踩坑复盘** | Rev1 曾使用 `jr tp` 且把 `park:` 放在 `vuln_stack_callee` 前面，导致实硅两次确定性异常；Rev2 改为标准 `mv ra, s3; ret` 并把 `jal ra, park` + 三连 `j park` 挪到镜像最末 16 B 后一次性 15/15 PASS！ |

---

## 2. 这个复测包里都有什么

```text
CY63300_栈溢出_返回地址覆盖_复测包_20261201\
├─ README_超级小白版.md                         ← 你正在看的这份手把手操作手册
├─ 01_固件\
│   ├─ candidate_stack_shadow_bounds.bin        ← 镜像 1（512 B，1a 返回槽与写边界）
│   ├─ candidate_stack_real_ra_canary.bin       ← 镜像 2 Rev2（512 B，1b 真实 ret 与双检）
│   ├─ stack_shadow_bounds.S / .disasm.log      ← 镜像 1 源码与反汇编
│   ├─ stack_real_ra_canary.S / .disasm.log     ← 镜像 2 Rev2 源码与反汇编
│   ├─ tb_stack_overflow.sv                     ← 128 KiB SRAM 双参考 RTL 测试台
│   └─ manifest.json                            ← Rev2 门禁 1 验收构建清单
├─ 02_程序\
│   ├─ run_item1_stack_overflow.py              ← 构建/双RTL/预检/烧录/冷启动/恢复/合并主程序
│   └─ test_item1_offline.py                    ← 6/6 纯离线单元测试
├─ 03_证据\
│   ├─ CY63300_第1项_栈溢出与返回地址覆盖_实物测试报告_20261201.md ← 完整实物报告
│   ├─ CY63300_第1项_canary修订版_门禁1离线验证报告_20261201.md    ← Rev2 离线验证报告
│   ├─ combined_silicon_metrics_20261201.json   ← 实硅合并全指标 JSON
│   ├─ rtl_combined_metrics.json                ← 双参考 RTL 合并指标 JSON
│   └─ SHA256校验清单_归档原版.json
└─ runs\
    ├─ round1_shadow_20261130_203340_951446\    ← 轮次 1（1a）实硅原始邮箱/日志/恢复记录
    └─ round2_canary_rev2_20261201_105448_500625\ ← 轮次 2（1b Rev2）实硅原始邮箱/日志/恢复记录
```

---

## 3. 八分钟完整复测步骤（两轮单页，复制粘贴即可）

打开 PowerShell，进入原始工作目录（无需接 STM32/ST-Link）：

```powershell
cd "C:\Users\24796\Documents\组\CY63300_内存安全首轮\item1_stack_overflow_20261130"
```

### 轮次 1：测镜像 1 `shadow`（1a 返回槽溢出 vs 写边界检查）
```powershell
python -B .\run_item1_stack_overflow.py preflight shadow builds\20261201_100306_790437
# 记下输出的新目录 <RUN_SHADOW>，执行烧录：
python -B .\run_item1_stack_overflow.py program shadow builds\20261201_100306_790437 <RUN_SHADOW>
# 拔除 Type-C 与 DAPLink 断电 ≥3 秒 → 仅插 Type-C 等 ≥2 秒 → 接回 DAPLink 后双读：
python -B .\run_item1_stack_overflow.py cold shadow builds\20261201_100306_790437 <RUN_SHADOW>
# 必须立刻恢复 V2C 并核验 2/2 基线：
python -B .\run_item1_stack_overflow.py restore shadow builds\20261201_100306_790437 <RUN_SHADOW>
```

### 轮次 2：测镜像 2 `canary` Rev2（1b 真实 `ret` 劫持 vs 金丝雀+影子返回双检）
```powershell
python -B .\run_item1_stack_overflow.py preflight canary builds\20261201_100306_790437
# 记下输出的新目录 <RUN_CANARY>，执行烧录：
python -B .\run_item1_stack_overflow.py program canary builds\20261201_100306_790437 <RUN_CANARY>
# 拔除 Type-C 与 DAPLink 断电 ≥3 秒 → 仅插 Type-C 等 ≥2 秒 → 接回 DAPLink 后双读：
python -B .\run_item1_stack_overflow.py cold canary builds\20261201_100306_790437 <RUN_CANARY>
# 必须立刻恢复 V2C 并核验 2/2 基线：
python -B .\run_item1_stack_overflow.py restore canary builds\20261201_100306_790437 <RUN_CANARY>
```

### 合并两轮结果生成最终实硅指标
```powershell
python -B .\run_item1_stack_overflow.py merge <RUN_SHADOW> <RUN_CANARY> <RUN_CANARY>\combined_silicon_metrics.json
```

---

## 4. 别做这四件事

1. **别跳过两轮中间的 `restore`**（每轮结束必须恢复 V2C 并通过 2/2 基线）。
2. **别只按复位不彻底断电**（每轮 `cold` 均需拔除 Type-C 与 DAPLink 断电 ≥3 秒）。
3. **别在受限沙箱跑 `require_probe_idle()`**，跑前先关掉所有后台 OpenOCD/GDB。
4. **别触碰 NVR1/NVR2/NVR4**，也别使用本板不可用的 `reset run` 或 `step`。

---

## 5. 相关归档路径索引

| 内容 | 路径 |
|---|---|
| 本复测包 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\三方测试流程细节\CY63300_栈溢出_返回地址覆盖_复测包_20261201\` |
| 标准流程与实硅避坑细则 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\三方测试流程细节\CY63300_第三方内存安全测试标准流程与底层避坑细节_20261130.md` |
| 第 1 项完整实物原始归档 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-12-01_CY63300_第1项_栈溢出与返回地址对照\` |
| Rev1 异常留档与 Rev2 门禁 1 | `2026-12-01_CY63300_第1项_门禁2实测阶段日志与轮次2异常留档\` · `2026-12-01_CY63300_第1项_canary修订版_离线门禁\` |
| 原始工程与实际复测执行目录 | `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item1_stack_overflow_20261130` |
