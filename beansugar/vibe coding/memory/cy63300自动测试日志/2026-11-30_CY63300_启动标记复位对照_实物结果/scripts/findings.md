# 发现与决策：CY63300 启动标记复位对照（P0）

## 需求
- 目的：解决 2026-11-24 ECALL 测试中暴露的两个核心问题：
  1. 同一 ECALL 候选页在 3 次独立冷启动中 CPU 执行偏移均为 `0x00080000`，而在历史 SRST 试验中为 `0x00100000`；需明确冷启动、SW1 硬件复位、OpenOCD SRST 下的真实执行偏移与重跑行为。
  2. 上轮复位对照因主机常规内存写和显式 SBA 写均未能清零 `0x2000F004` 旧完成字而止步于 `BLOCKED_COMPLETION_CLEAR_UNVERIFIED`，本次通过独立 GPIO 双低脉冲绕开主机清零依赖。

## 研究发现
- **固件机制（`boot_marker.S`，368 B，512 B 候选页）**：
  - `_start`（偏移 `0x0`）：`auipc s1, 0` 写入 `0x2000F004`（`entry`）；清零 `0x2000F00C`；写入身份字 `0x42544D31` 到 `0x2000F000`。
  - 开启 GPIOC 时钟（`0x4002180C |= 1`），配置 `GPIOC0`（H2-3）为开漏输出 + 内部上拉（保持 `GPIOC1`/H2-4 原状不变）。
  - `secondary_anchor`（偏移 `0x114` = 276 B）：`auipc s3, 0` 写入 `0x2000F008`（要求 `secondary_anchor == entry + 0x114`）。
  - 先保持高电平等待一个 `dwell`（`BOOT_DELAY = 0x1000000`），再发出 **2 次低脉冲**（低→`dwell`→高→`dwell` 循环两次），结束后保持高电平并向 `0x2000F00C` 写入完成字 `0x42544D32`，停驻于 `j park`。
- **已有离线产物（`builds\20261124_185745_625206`）**：
  - `page_sha256`：`97efa38bf852a42e0145c693bdf9844040973c1a960ad77683049d9797087fba`
  - `source_sha256`：`120a90f06c4cc3a7c1393b302570a006d82ffa201f3a658c4177ea168ac37e25`
  - `testbench_sha256`：`6675b0ab7d53b9ad3e074f50f133a97c978721b10179cfa2b0a91c23a8e84878`
  - 参考 RTL：`D:\project\tools\tinyriscv-master\rtl`，仿真状态 `PASS`（4/4：冷启动、暂停继续、外部复位、参考核调试复位）。
- **STM32 独立采集与判据（`stm32_boot_capture.tcl` + `analyze_boot_trace.py`）**：
  - 工具：`D:\project\tools\xpack-openocd-0.12.0-7`（ST-Link/SWD），通过环境变量 `STM32_RAIL_STOP` 指向停止标记文件控制优雅结束，并在退出前自动恢复 STM32 ADC/GPIO/时钟配置（日志输出 `ADC_COMPLETE STM32_CONFIG_RESTORED`）。
  - 前置检查：要求 `GPIOB_CRH[3:0] == 4`（PB8 浮空输入）且 `ADC1_CR2 == 0`（ADC 空闲）。
  - `analyze_boot_trace.py` 严格判据：
    - `cold`：须有连续 ≥2 s 的 `RAW <= 63` 掉电区间，恢复供电（`RAW >= 3500`）后先见高电平，再检出 **恰好 2 个宽度 ≥0.15 s 的低脉冲** 且末尾回到高电平；
    - `no_reset_control`：全程 `RAW >= 3500`，持续 ≥3 s，全程无低电平且末尾高电平；
    - `manual` / `srst`：全程 `RAW >= 3500`，检出 **恰好 2 个宽度 ≥0.15 s 的低脉冲** 且末尾高电平。
- **脚本协作与需注意的细节**：
  - `run_boot_marker.py` 的 `read_result()` 在采邮箱前检查 `debug_process_running()`，因此每组须先结束 STM32 采集、确认 `STM32_CONFIG_RESTORED` 后再调用 `run_boot_marker.py <stage>` 补读 CY63300 双邮箱；
  - `no_reset_control` 和 `assert_srst` 两个分支需在 STM32 正在采集期间触发 DAPLink OpenOCD，阶段 1 须核实 `cold.board.run_ocd` 是否会被 `debug_process_running()` 拦截，避免误触发互斥报错；
  - `run_cold_boot.py` 的 `program()` 函数在写入 `program_started.json`/`restore_pending.json` 元数据时引用了其模块常量 `PAGE_SHA`（实际烧录和校验使用的是 `run_boot_marker.py` 传入的 `page` 字节），记录日志时需以 `manifest.json` 的 `97efa38b...` 为准。

## 技术决策
| 决策 | 理由 |
|------|------|
| 保留现有 368 B 离线构建并复核哈希，不改动汇编源码 | 已有 4/4 RTL 仿真证据链完整，零改动风险最低 |
| 四组顺序固定为 `cold` → `no_reset_control` → `manual` → `srst` | 先用 `cold` 证实端到端物理接线与脉冲可检出，再用 `no_reset_control` 排除调试器误触发，最后再测 SW1 与 SRST 才有分辨力 |
| 阶段 1 完成后强制暂停，等人工现场核对 3 根跳线后再进入阶段 2 烧录 | 防止 H2-3 冲突驱动损坏引脚或悬空导致无效烧录 |

## 遇到的问题
| 问题 | 解决方案 |
|------|---------|
| 今日 STM32 open failed，PB8/PA0/ADC 状态未知；其余结果见本轮汇总 | 暂停等待 ST-Link 与接线确认；已核查 `no_reset_control`/`assert_srst` 与 STM32 采集进程是否受 `debug_process_running()` 互斥影响 |

## 资源
- 工程目录：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker`
- 脚本：`run_boot_marker.py`、`boot_marker.S`、`tb_boot_marker.sv`、`stm32_boot_capture.tcl`、`analyze_boot_trace.py`
- 已有构建：`builds\20261124_185745_625206`
- DAPLink OpenOCD：`D:\project\tools\tinyriscv-master\tools\openocd\openocd.exe` + `C:\Users\24796\Documents\组\CY63300_I2C_BLACKBOX\03_experiments\bbx_v76a_100k.cfg`
- STM32 OpenOCD：`D:\project\tools\xpack-openocd-0.12.0-7`
- V2C 基线 SHA-256：`08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A`
- 交接参考：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_样片验证交接.md`

## 2026-11-30 阶段 1 核对记录

- 步骤 1 通过。现场进程查询为 0 个 openocd，内存安全首轮目录下未发现 restore_pending.json。证据为 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095\01_environment.json。
- git diff --stat 已尝试，项目目录未识别为 Git 工作区，输出保留于 git_diff_stat.log。后续以实际文件哈希复核。

- 步骤 2 PASS。旧目录全部指定产物存在，candidate_page.bin 512 B 固定哈希、源文件与测试台哈希均匹配。旧 manifest 没有 RTL 文件指纹，本轮额外记录实际 core/utils RTL 哈希，并离线重建 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\builds\20261130_135852_319841，4/4 PASS 且候选页完全相同。旧构建和汇编未改。
- 对步骤 3 的调用链已审查：snapshot 分支读取目标 Flash；V2C 基线读取现有自检邮箱/栈帧，并调用现有 halt/resume 控制，不等同于零调试干预。无目标 MMIO、SRAM 或 Flash/NVR 写入。将按用户明确指定的 preflight 入口执行。

- 步骤 3 PASS。今天新建 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_135930_088116。独立读取 65,536 B，SHA-256=08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A；V2C ra_matches=1、leaf_calls=1、saved_ra=0xE8，自检区双快照一致。未产生编程或恢复 marker。
- 入口按既有流程发生 CPU halt 和末尾 resume。目标内存操作限于读取，未发出 Flash/NVR/MMIO/SRAM 写命令。

- 步骤 4 BLOCKED。xpack OpenOCD/ST-Link 唯一一次尝试报 Error: open failed，未执行 Tcl 的 init 后寄存器采样。当前 PB8、PA0、ADC1 均 UNKNOWN，不能沿用 11 月 24 日值。没有外设配置写入，也没有临时 ADC/GPIO 配置需要恢复。
- OS 连接设备清单是否含 ST-Link V2 (VID_0483&PID_3748)：False。此为只读 OS 调查，无重连重试；日志见 04_stm32_openocd.log、04_usb_connected.log。

- 步骤 5 审查完成。no_reset_control/assert_srst 直接调用 qualify_gpr.run_ocd，无 debug_process_running() 调用；不会因 STM32 同名进程触发此误拦截。但 run_ocd 也缺少同 CMSIS-DAP 客户端冲突检查。read_result/run_phase 则会阻断任何名为 openocd 的进程。
- 已保存真实调用源码、文件哈希及无硬件的替身验证。建议仅对这两个分支增加识别已知 ST-Link 采集器的窄范围 guard。未改动任何原运行器或固件。
- 阶段 2 前另需修正元数据 PAGE_SHA：run_cold_boot.program 两处仍引用旧 ECALL 页哈希，建议改为 digest(page)。仅交付建议，未实施。完整方案见 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095\05_并发互斥最小修改建议.md。

### 本轮阶段 1 汇总

| 检查 | 结果 | 原始证据 |
| --- | --- | --- |
| 环境及恢复残余 | PASS，开始与结束均无 OpenOCD 和未处理恢复记录 | 01_environment.json / 06_final_environment.json |
| 原离线构建及今日重建 | PASS，4/4，原页与新页哈希一致 | 02_offline_existing.json / 02_rebuild_result.json |
| 今日 CY63300 | PASS，V2C 65,536 B 指纹和调用返回基线匹配 | C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_135930_088116 |
| 今日 STM32 | BLOCKED，ST-Link open failed；PB8/ADC/PA0 UNKNOWN | 04_result.json / 04_usb_summary.json |
| 并发审查 | 完成，未实施修改；两个并行入口缺少同探针检测 | 05_concurrency_audit.json / 05_并发互斥最小修改建议.md |

- 步骤 6 在阶段 1 停止。待用户确认 ST-Link 供电/连接及 PB8、PA0、GND、DAPLink nRESET 四项接线。新的 STM32 预检须另取得当前读数。
- 计划格式已由指定校验器通过。原运行器、汇编与测试台最终哈希均未改。

阶段 1 证据已归档并逐文件校验至 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_阶段1预检。当前仍等待 STM32/ST-Link 与物理接线确认。

2026-11-30 14:11:21 用户报告已接好，记录为本次四项现场接线及 ST-Link 确认。阶段 1 继续，创建新的 STM32 只读预检目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095\stm32_after_connection_141120_035。保留前次失败记录，不复用旧寄存器值。

本次 STM32 接入后，执行前审查发现只读 Tcl 的 STM32_PINS 输出行混入加号。保留前次原文件，在新目录生成修正版，仅修正日志格式，无新增硬件动作。

### 接线确认后的阶段 1 最终结果

- 用户已现场确认 H2-3→PB8、H2-1→PA0、H2-2→STM32 GND、DAPLink nRESET→U5-8，并确认 H2-3 无 OLED/其他驱动。
- 新 STM32 原始记录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\stage1_audit_20261130_135654_095\stm32_after_connection_141120_035\openocd.log。RCC_APB2ENR=0x0000400D，GPIOB_CRH=0x48824444，PB8 低四位=4；ADC1_CR2=0。GPIOA_CRL=0x44444444，PA0 当前为浮空数字输入，正式采集时才按已审查采集器配置模拟输入。
- 两次 PA0=1、PB8=1，为数字电平读数，本轮未做电压换算。九项配置前后相同。检查只读，无 STM32 halt/resume、ADC/GPIO 配置写入或 Flash 修改。
- 阶段 1 complete，阶段 2–5 pending。并发检测及 PAGE_SHA 元数据建议尚未实现，等待审查；本次未连接 CY63300 或执行新目标动作。

本次 STM32 接线后复核已通过，最新原始日志归档至 D:/obsidianvaults/笔记/beansugar/vibe coding/memory/cy63300自动测试日志/2026-11-30_CY63300_启动标记复位对照_阶段1预检/audit/stm32_after_connection_141120_035。阶段 1 已完成，后续独立授权待取得。

2026-11-30 14:14:52 用户已现场确认接线，并授权阶段 2–5，包括止损后恢复。使用阶段 1 目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_135930_088116；本轮执行证据 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_135930_088116\execution_20261130_141451_941。先修正两个 program 元数据哈希字段以匹配实际 page，汇编与候选页保持原哈希。

2026-11-30 14:18:34 阶段 2 PASS。候选页 512 B 指纹 97EFA38BF852A42E0145C693BDF9844040973C1A960AD77683049D9797087FBA，64 KiB 页内匹配、页外保持本轮备份。program 元数据已采用实际 digest(page)，独立离线验证通过。轨迹判据另补拒绝初始低电平或额外短低段，失败亦生成 trace_result.json，8 个离线断言通过。进入阶段 3，先做 cold，待用户动作。

2026-11-30 14:27:06 阶段 3 因 cold 失败收尾。STM32 4074 样本、25.043 s 连续低电源区间、结尾 PB8=0、未检出完整低脉冲。ADC_COMPLETE 且无 ADC_ERROR。无复位/SW1/SRST 分支跳过，按用户授权恢复 V2C。DAPLink USB 已由用户接回，恢复前保存同一轮 CPU 双邮箱，exit=0。

cold 时间线复核：上电供电恢复为 14:22:09.131，PB8 首次低电平为 14:23:11.159，采集于 14:23:53.123 停止。14:27:05 的后续邮箱双读显示 PASS_CPU_MARKER，entry=0、secondary_anchor=0x114、complete=0x42544D32。两种观测不同时间，不能声称同一瞬间冲突。真实 dwell=0x1000000，离线仿真采用16次循环，仅验证流程，不证明样片脉冲时间。分钟级等待与长软件延时相容，当前未捕获完整周期。

2026-11-30 14:34:22 阶段 4 PASS。恢复后 65,536 B 与阶段 1 备份逐字节相同，V2C SHA-256 匹配，调用返回基线 2/2。恢复待处理记录转完成，无残留 OpenOCD 或 restore_pending。进入阶段 5 归档，试验结果仍为 cold 波形未验收，后三组跳过。

2026-11-30 14:35:32 阶段 5 正在整理。实物报告及机器结果表已形成，cold=MARKER_NOT_CONFIRMED，no_reset_control/manual/srst=SKIPPED，恢复=PASS。历史 0x00080000 与 0x00100000 的原因未解决。本镜像晚时点保存 entry=0 不代表同一 ECALL 的映射改变。

2026-11-30 14:36:46 阶段 5 完成。全部原始数据与恢复证据归档 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_实物结果，P0 行已同步。所有阶段标 complete 只表示本轮授权执行和止损收尾完成：cold失败，后三组SKIPPED，运行偏移归因未解决，V2C已恢复。后续未授权实验不执行。
