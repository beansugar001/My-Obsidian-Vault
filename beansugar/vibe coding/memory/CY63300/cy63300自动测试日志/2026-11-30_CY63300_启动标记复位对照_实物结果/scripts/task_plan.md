# 任务计划：CY63300 启动标记复位对照（P0）

将此文件作为「启动标记复位对照」任务的持久化路线图。先复核离线 RTL 仿真产物、完成当前只读预检与物理接线人工确认，再烧录候选页依次执行四组复位对照，最后恢复 V2C 并归档证据。

## 目标

通过独立 STM32 电源/GPIO 采集与 CY63300 CPU 自写 AUIPC 地址锚点，在单块 CY63300 样片上完成「冷启动 / 无复位对照 / SW1 硬件复位 / OpenOCD SRST」四组对照，明确各复位路径是否真正触发程序重跑以及 `0x00080000` 与 `0x00100000` 运行地址偏移的对应关系。

## 下一步

本轮已按授权止损并恢复 V2C。cold 波形未验收，后三组跳过。所有阶段已按真实结果关闭，不追加板测。下一轮需先离线重新评估 dwell 与采样窗口，再经独立授权。

## 当前阶段

阶段 5（已收尾，cold 失败后恢复归档完成）

## 各阶段

### 阶段 1：离线复核、全新只读预检与接线核验（禁止擦写 Flash）
- [x] 检查无残留 OpenOCD 进程、核验工作区无未解决的 `restore_pending.json`
- [x] 复核已有离线构建 `builds\20261124_185745_625206`（368 B 固件、512 B 候选页 SHA-256 `97EFA38BF852A42E0145C693BDF9844040973C1A960AD77683049D9797087FBA`、4/4 RTL 仿真日志与源码哈希一致；若任一项有变动则重新运行 `run_boot_marker.py build` 验证 4/4 PASS）
- [x] 运行今日全新只读预检 `run_boot_marker.py preflight`（生成新 `board_runs\<timestamp>` 目录，确认 64 KiB V2C SHA-256 为 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A` 且 V2C 调用返回基线通过）
- [x] 只读核验 STM32F103（`xpack-openocd-0.12.0-7` ST-Link）当前 PB8 为浮空高阻输入（`GPIOB_CRH[3:0]==4`）、ADC1 空闲（`ADC1_CR2==0`），不改 STM32 Flash
- [x] 代码审查确认 `no_reset_control` 与 `assert_srst` 期间 STM32 OpenOCD（ST-Link）与 CY63300 OpenOCD（DAPLink）是否会触发 `debug_process_running()` 互斥冲突，给出清晰处置方案
- [x] 暂停并汇报预检结果，等待用户现场确认物理接线：`H2-3→STM32 PB8`、`H2-1→STM32 PA0`、`H2-2→STM32 GND`、H2-3 无其他外部驱动、DAPLink nRESET→U5-8/RST
- 接线确认后的新 STM32 只读预检通过，PB8 浮空输入，ADC1_CR2=0，PA0/PB8 均为高，前后配置一致。前次 open failed 记录保留。用户现已授权阶段 2–5。
- **状态：** complete

### 阶段 2：备份与烧录第 0 页候选镜像
- [x] 收到用户现场接线确认与烧录授权后，在阶段 1 生成的 `board_runs\<run>` 目录执行 `run_boot_marker.py program`
- [x] 确认仅擦写 Flash 第 0 页（512 B），并完成 64 KiB 独立全量读回：页内与 `candidate_page.bin` 逐字节一致，页外（`0x200–0xFFFF`）与本轮备份逐字节一致
- [x] 核验 `program_verified.json` 与 `restore_pending.json` 已正确落盘
- **状态：** complete

### 阶段 3：四组复位路径对照采集（冷启动 → 无复位 → SW1 → SRST）
- [x] **第 1 组（`cold` 冷启动正对照）**：启动 STM32 采集（`stm32_boot_capture.tcl`）→ 用户完全断电（拔除 Type-C 与 DAPLink USB）至 PA0 ADC ≤63 持续 ≥2 s → 仅接 Type-C 上电等待完整双低脉冲并恢复高电平 → 停止 STM32 并确认 `ADC_COMPLETE STM32_CONFIG_RESTORED` → 运行 `analyze_boot_trace.py <log> cold`（须 PASS，2 个低脉冲宽度 ≥0.15 s，尾高）→ 接回 DAPLink 运行 `run_boot_marker.py cold` 采双邮箱（`0x42544D31`/`0x42544D32`、双读一致、`anchor == entry + 0x114`）并记录冷启动运行偏移
- **SKIPPED（cold 失败后未执行）** **第 2 组（`no_reset_control` 无复位对照）**：保持供电（PA0 ≥3500）→ 启动 STM32 采集 → 运行 `no_reset_control`（单纯连接并关闭 DAPLink OpenOCD）→ 停止 STM32 并运行 `analyze_boot_trace.py <log> no_reset_control`（须 PASS：全程 ≥3 s 无低脉冲、尾高）。若出现误脉冲则立即停止后续分支并排查调试介入
- **SKIPPED（cold 失败后未执行）** **第 3 组（`manual` SW1 复位对照）**：保持供电（PA0 ≥3500）→ 启动 STM32 采集 → 用户按板上 SW1 复位并等待脉冲完成 → 停止 STM32 并运行 `analyze_boot_trace.py <log> manual` → 运行 `run_boot_marker.py manual` 采双邮箱并记录 SW1 运行偏移
- **SKIPPED（cold 失败后未执行）** **第 4 组（`srst` OpenOCD SRST 对照）**：保持供电（PA0 ≥3500）→ 启动 STM32 采集 → 运行 `assert_srst`（`reset_config srst_only srst_nogate` + `reset run`）→ 等待脉冲完成 → 停止 STM32 并运行 `analyze_boot_trace.py <log> srst` → 运行 `run_boot_marker.py srst` 采双邮箱并记录 SRST 运行偏移
- **状态：** complete

本轮 cold 脉冲判据失败，四组顺序已按止损规则结束。complete 表示本阶段已收尾，不表示四组通过；no_reset_control/manual/srst 全部跳过。
### 阶段 4：恢复 V2C 基线与双倍核验
- [x] 无论阶段 3 全部通过还是中途触发停机条件，均按授权执行 `run_boot_marker.py restore` 恢复第 0 页 V2C
- [x] 独立读回完整 65,536 B，与阶段 1 本轮备份逐字节比对并核验 SHA-256 为 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A`
- [x] 重测两次 V2C 正常调用与返回基线（`ra_matches=1`、`leaf_calls=1`、`saved_ra=0xE8`），确认 `restore_pending.json` 已清理、无残留 OpenOCD 进程
- **状态：** complete

### 阶段 5：结论定性与 Obsidian 证据归档
- [x] 整理四组对照总表（供电区间/稳定性、STM32 捕获脉冲数与宽度、CPU 双邮箱一致性、入口锚点 `entry` 与第二锚点 `entry+0x114`、运行偏移对比）
- [x] 明确回答核心问题：① SW1 与 SRST 在保持供电下是否真正触发完整重跑；② `0x00080000` 与 `0x00100000` 偏移差异是否由复位方式决定
- [x] 更新 `progress.md`、`findings.md` 及 Obsidian 归档目录 `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_实物结果\`（含 `README_目录索引.md`、详细报告、原始日志与 SHA-256 清单），并同步更新 `2026-11-30_CY63300_内存安全七项重要程度排序总表.md`
- **状态：** complete

## 关键问题

1. 在 `no_reset_control` 和 `assert_srst` 两个保持供电分支中，STM32 ST-Link 采集进程（`xpack-openocd`）与 CY63300 DAPLink 进程（`tinyriscv-master\tools\openocd\openocd.exe`）需要短时并存；需在阶段 1 核实 `board.run_ocd` 是否调用 `debug_process_running()` 拦截所有名为 `openocd.exe` 的进程，以免在阶段 3 中途误报错。
2. 现场 `H2-3`（GPIOC0）是否已完全脱离 OLED 或其他外部驱动，且 `H2-3→PB8`、`H2-1→PA0`、`H2-2→GND` 跳线接触可靠？必须在阶段 1 结束时由操作人现场确认。
3. 冷启动、SW1 和 SRST 各自记录的 `entry` 锚点是统一落在 `0x00080000`、统一落在 `0x00100000`，还是随复位路径分化？

## 已做决策

| 决策 | 理由 |
|------|------|
| 使用独立 GPIO 双低脉冲 + CPU 双 AUIPC 锚点替代主机清零 SRAM | 11-24 `ECALL复位路径对照` 已证实常规 OpenOCD 写与显式 SBA 写均无法清零旧完成字 `0x45434131`（`BLOCKED_COMPLETION_CLEAR_UNVERIFIED`），独立 GPIO 脉冲可客观证明“发生了一次新启动”。 |
| 不复用 11-24 的旧 `preflight` 目录，阶段 1 必须重跑全新只读预检 | 距上次板测已隔数日且重启过环境，按 11-30 交接要求不得把旧接线与旧板态当成当前状态。 |
| 复用已验证的 368 B `boot_marker.S` 与 `builds\20261124_185745_625206`（不改固件源码） | 该镜像已完成 `tinyriscv-master` 4/4 RTL 仿真（冷启动、暂停继续、外部复位、参考核调试复位），且只用已校准的 H2-3/GPIOC0 开漏输出、保留 H2-4 不动。 |
| 任何分支出现供电跌落、脉冲不完整、无复位对照误发脉冲或双邮箱不一致时立即止损 | 保护原始现场证据，不盲目重跑覆盖状态，保留日志后进入安全恢复。 |

## 遇到的错误

| 错误 | 尝试次数 | 解决方案 |
|------|---------|---------|
| 2026-11-30 cold 未取得完整双脉冲，首个低沿约在上电62秒后出现，结束仍低 | 1 | 按止损规则跳过后三组并恢复 V2C；不变更候选镜像重试 |
| 2026-11-30 STM32/ST-Link 预检 open failed，已连接设备未发现 ST-Link V2 | 1 | 保留原始日志，未重试；待用户恢复连接后取得新只读样本 |
| 2026-11-24 前序 ECALL 复位对照中主机清零 `0x2000F004` 失败（`BLOCKED_COMPLETION_CLEAR_UNVERIFIED`） | 2 | 已放弃主机清零旧完成字路径，改用本任务的独立 GPIO 双低脉冲方案 |

## 备注
- 严禁触碰 NVR1/NVR2/NVR4。
- 每一步 STM32 采集结束后必须确认日志包含 `ADC_COMPLETE STM32_CONFIG_RESTORED` 且无 `ADC_ERROR`，保证 STM32 临时 ADC 配置恢复原状。
- 所有 CY63300 邮箱读取均在同一暂停窗口内连续 `dump_image` 两次（`mailbox_a == mailbox_b`），严禁采信 OpenOCD 横幅的 `pc`/`misa`/CSR 读数。

阶段 1 证据已归档并逐文件校验至 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_阶段1预检。当前仍等待 STM32/ST-Link 与物理接线确认。

本次 STM32 接入后，执行前审查发现只读 Tcl 的 STM32_PINS 输出行混入加号。保留前次原文件，在新目录生成修正版，仅修正日志格式，无新增硬件动作。

本次 STM32 接线后复核已通过，最新原始日志归档至 D:/obsidianvaults/笔记/beansugar/vibe coding/memory/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_阶段1预检/audit/stm32_after_connection_141120_035。阶段 1 已完成，后续独立授权待取得。
