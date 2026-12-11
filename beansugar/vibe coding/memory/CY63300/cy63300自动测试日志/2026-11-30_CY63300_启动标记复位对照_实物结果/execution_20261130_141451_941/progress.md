# 进度日志：CY63300 启动标记复位对照（P0）

## 会话：2026-11-30

### 阶段 1：离线复核、全新只读预检与接线核验
- **状态：** in_progress
- **开始时间：** 2026-11-30 10:11
- 执行的操作：
  - 完成全量历史日志（11-10 至 11-30）复盘并将重要程度排序总表归档至 `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_内存安全七项重要程度排序总表.md`
  - 通读 `boot_marker` 全部脚本（`boot_marker.S`、`run_boot_marker.py`、`stm32_boot_capture.tcl`、`analyze_boot_trace.py`）及前序 `run_cold_boot.py`
  - 使用 `planning-with-files-zh` 在 `boot_marker\` 初始化并落盘 `task_plan.md`、`findings.md`、`progress.md`
  - 待交付 Codex 执行阶段 1 只读预检与进程互斥核查
- 创建/修改的文件：
  - `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_内存安全七项重要程度排序总表.md`
  - `C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\task_plan.md`
  - `C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\findings.md`
  - `C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\progress.md`

### 阶段 2：备份与烧录第 0 页候选镜像
- **状态：** pending

### 阶段 3：四组复位路径对照采集
- **状态：** pending

### 阶段 4：恢复 V2C 基线与双倍核验
- **状态：** pending

### 阶段 5：结论定性与 Obsidian 证据归档
- **状态：** pending

## 测试结果
| 测试 | 输入 / 条件 | 预期结果 | 实际结果 | 状态 |
|------|------|---------|---------|------|
| 离线 RTL 仿真（4 项） | `builds\20261124_185745_625206`（`tinyriscv-master`） | 冷启动/暂停继续/外部复位/调试复位 4/4 PASS | 今日哈希复核及重建 4/4 PASS，候选页一致 | PASS |
| 今日只读预检 | V2C 64 KiB + V2C 基线 + STM32 PB8/ADC | SHA-256=`08E4C87C...`、`ra_matches=1`、PB8 浮空、ADC 空闲 | CY63300 V2C 全量及运行基线 PASS；STM32/ST-Link open failed，PB8/ADC 未测 | BLOCKED |
| 第 1 组 `cold` | 断电 PA0≤63 ≥2 s 后仅 Type-C 上电 | STM32 检出 2 低脉冲（≥0.15 s）+ 尾高；双邮箱 PASS；记录偏移 | 待执行 | pending |
| 第 2 组 `no_reset_control` | 保持供电，仅连接/关闭 DAPLink OpenOCD | 全程 PA0≥3500、PB8 恒高 ≥3 s、0 个低脉冲 | 待执行 | pending |
| 第 3 组 `manual` | 保持供电，按板上 SW1 复位 | 全程 PA0≥3500、检出 2 低脉冲 + 尾高；双邮箱 PASS；记录偏移 | 待执行 | pending |
| 第 4 组 `srst` | 保持供电，OpenOCD `assert_srst` | 全程 PA0≥3500、检出 2 低脉冲 + 尾高；双邮箱 PASS；记录偏移 | 待执行 | pending |
| V2C 恢复核验 | 恢复第 0 页 + 全量 64 KiB + 2 次基线 | 逐字节一致、SHA-256=`08E4C87C...`、2/2 调用返回 PASS | 待执行 | pending |

## 错误日志
| 时间戳 | 错误 | 尝试次数 | 解决方案 |
|--------|------|---------|---------|
| 2026-11-30 | 暂无 | 0 | — |

## 五问重启检查
| 问题 | 答案 |
|------|------|
| 我在哪里？ | 阶段 1，离线/CY63300 预检/并发审查完成，STM32 预检受阻，等待现场确认 |
| 我要去哪里？ | 阶段 1 只读预检与接线确认 → 阶段 2 烧录第 0 页校验 → 阶段 3 四组复位对照 → 阶段 4 V2C 恢复核验 → 阶段 5 归档交付 |
| 目标是什么？ | 用 STM32 独立双低脉冲 + CPU 双 AUIPC 锚点完成冷启动/无复位/SW1/SRST 四组对照，查清重跑行为与 `0x00080000`/`0x00100000` 偏移差异 |
| 我学到了什么？ | 见 `findings.md`（固件 368 B 脉冲逻辑、STM32 判据阈值、进程互斥注意点） |
| 我做了什么？ | 归档重要程度排序总表，完成 `boot_marker` 规划三文件并准备 Codex 提示词 |

### 本轮接手步骤 1

- 时间 2026-11-30 13:56:54。已读三个规划文件和 planning-with-files-zh 说明。
- 环境残余检查 PASS。证据目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095。
- 阶段仍为 1，后续阶段 pending。本次仅执行阶段 1。

### 本轮接手步骤 2

- 时间 2026-11-30 13:59:15。离线产物检查通过，额外重建 4/4 通过，旧候选页 SHA-256 与新候选页相同。
- 原始哈希与构建日志见 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095\02_*。后续预检仍选用户指定的旧构建目录。

### 本轮接手步骤 3

- 时间 2026-11-30 14:01:39。全新 CY63300 预检 PASS。
- 新目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_135930_088116；汇总 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095\03_preflight_summary.json。
- 完整 Flash 指纹及 ra_matches/leaf_calls/saved_ra 全部匹配；后续仍停阶段 1。

### 本轮接手步骤 4

- 时间 2026-11-30 14:02:18。STM32 预检 BLOCKED，唯一一次访问报 open failed，未取得寄存器值。
- 未修改 STM32 外设或 Flash；不把历史浮空输入及 ADC 空闲记录视为当前状态。
- 继续完成独立的步骤 5 代码审查，阶段 1 保持 in_progress。

### 本轮接手步骤 5

- 时间 2026-11-30 14:04:45。并发调用链审查完成，两个离线替身断言通过，硬件启动数 0。
- 结论：指定触发入口没有通用互斥误拦截，但需要补同探针检测；串行读回入口的全局互斥与现有停采后补读流程兼容。
- 最小方案已交付，未修改已验证运行器/汇编。

### 本轮接手步骤 6

- 时间 2026-11-30 14:06:18。计划格式有效（5 阶段），阶段 1 等待现场连接及接线确认；阶段 2–5 pending。
- 结束检查为 0 个 OpenOCD、0 个 restore_pending.json，运行器、固件及测试台哈希未变。
- 本轮新增审计资料 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095；未发出目标地址写命令、复位或 Flash/NVR 操作。指定预检自带的 halt/resume 如步骤 3 所记。
- 接手五问中的“我在哪里”应以本段为准。当前位置为阶段 1 的 STM32 预检受阻，下一步先确认 ST-Link 和四项物理接线；V2C 今日读取正常。

阶段 1 证据已归档并逐文件校验至 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_阶段1预检。当前仍等待 STM32/ST-Link 与物理接线确认。

2026-11-30 14:11:21 用户报告已接好，记录为本次四项现场接线及 ST-Link 确认。阶段 1 继续，创建新的 STM32 只读预检目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095\stm32_after_connection_141120_035。保留前次失败记录，不复用旧寄存器值。

本次 STM32 接入后，执行前审查发现只读 Tcl 的 STM32_PINS 输出行混入加号。保留前次原文件，在新目录生成修正版，仅修正日志格式，无新增硬件动作。

### 用户接线确认后的 STM32 新预检

- 时间 2026-11-30 14:12:34。ST-Link 已重新出现在 Windows 连接清单，用户现场接线确认已记录。
- 执行前发现原只读 Tcl 输出行混入加号，保留原件，在本次目录修正后先用 Tcl 替身验证，再连接实物。替身数据与真实日志分别保存。
- 实物 PASS：PB8 浮空高阻输入，GPIOB 时钟开启，ADC1_CR2=0，PA0/PB8 两次均高，前后配置一致。
- 结束时 OpenOCD 进程数 0，未处理恢复记录 0。阶段 1 complete；阶段 2–5 pending，等待后续方案审查与独立授权。
- 证据目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095\stm32_after_connection_141120_035。

本次 STM32 接线后复核已通过，最新原始日志归档至 D:/obsidianvaults/笔记/beansugar/vibe coding/memory/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_阶段1预检/audit/stm32_after_connection_141120_035。阶段 1 已完成，后续独立授权待取得。

2026-11-30 14:14:52 用户已现场确认接线，并授权阶段 2–5，包括止损后恢复。使用阶段 1 目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_135930_088116；本轮执行证据 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_135930_088116\execution_20261130_141451_941。先修正两个 program 元数据哈希字段以匹配实际 page，汇编与候选页保持原哈希。

2026-11-30 14:18:34 阶段 2 PASS。候选页 512 B 指纹 97EFA38BF852A42E0145C693BDF9844040973C1A960AD77683049D9797087FBA，64 KiB 页内匹配、页外保持本轮备份。program 元数据已采用实际 digest(page)，独立离线验证通过。轨迹判据另补拒绝初始低电平或额外短低段，失败亦生成 trace_result.json，8 个离线断言通过。进入阶段 3，先做 cold，待用户动作。

2026-11-30 14:27:06 阶段 3 因 cold 失败收尾。STM32 4074 样本、25.043 s 连续低电源区间、结尾 PB8=0、未检出完整低脉冲。ADC_COMPLETE 且无 ADC_ERROR。无复位/SW1/SRST 分支跳过，按用户授权恢复 V2C。DAPLink USB 已由用户接回，恢复前保存同一轮 CPU 双邮箱，exit=0。

cold 时间线复核：上电供电恢复为 14:22:09.131，PB8 首次低电平为 14:23:11.159，采集于 14:23:53.123 停止。14:27:05 的后续邮箱双读显示 PASS_CPU_MARKER，entry=0、secondary_anchor=0x114、complete=0x42544D32。两种观测不同时间，不能声称同一瞬间冲突。真实 dwell=0x1000000，离线仿真采用16次循环，仅验证流程，不证明样片脉冲时间。分钟级等待与长软件延时相容，当前未捕获完整周期。

2026-11-30 14:34:22 阶段 4 PASS。恢复后 65,536 B 与阶段 1 备份逐字节相同，V2C SHA-256 匹配，调用返回基线 2/2。恢复待处理记录转完成，无残留 OpenOCD 或 restore_pending。进入阶段 5 归档，试验结果仍为 cold 波形未验收，后三组跳过。

2026-11-30 14:35:32 阶段 5 正在整理。实物报告及机器结果表已形成，cold=MARKER_NOT_CONFIRMED，no_reset_control/manual/srst=SKIPPED，恢复=PASS。历史 0x00080000 与 0x00100000 的原因未解决。本镜像晚时点保存 entry=0 不代表同一 ECALL 的映射改变。

2026-11-30 14:36:46 阶段 5 完成。全部原始数据与恢复证据归档 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_实物结果，P0 行已同步。所有阶段标 complete 只表示本轮授权执行和止损收尾完成：cold失败，后三组SKIPPED，运行偏移归因未解决，V2C已恢复。后续未授权实验不执行。
