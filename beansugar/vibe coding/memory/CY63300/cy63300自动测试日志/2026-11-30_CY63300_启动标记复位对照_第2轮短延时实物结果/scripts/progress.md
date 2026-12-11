# 进度日志：CY63300 启动标记复位对照（P0）

## 第 1 轮归档摘要（2026-11-30 10:11 – 14:36）
- **结果**：按授权完整执行阶段 1–5 并在 `cold` 波形未达标后安全止损。
  - 阶段 1 预检与并发审查 PASS（归档：`2026-11-30_CY63300_启动标记复位对照_阶段1预检`）。
  - 阶段 2 Page 0 烧录与 64 KiB 校验 PASS（`97EFA38B...`），修复 `run_cold_boot.program` 元数据哈希与 `analyze_boot_trace.py` 严格校验（8 断言 PASS）。
  - 阶段 3 `cold`：`PA0` 掉电 25.043 s、`PB8` 上电高电平 61.989 s 后准时拉低，41.917 s 后因 170.655 s 采样结束未收齐 2 脉冲（`MARKER_NOT_CONFIRMED`）；跳过 `no_reset_control`/`manual`/`srst`；296 s 后晚时点 CPU 双邮箱 `PASS_CPU_MARKER`（`entry=0x00000000`、`secondary_anchor=0x00000114`）。
  - 阶段 4 V2C 恢复 PASS（65,536 B SHA-256 `08E4C87C...4098A` 逐字节一致 + 2/2 调用返回基线 PASS）。
  - 阶段 5 归档 PASS（141 个文件校验通过，归档：`2026-11-30_CY63300_启动标记复位对照_实物结果`）。

---

## 第 2 轮会话（`BOOT_DELAY=0x40000` 短延时收尾）：2026-11-30 14:43

### 阶段 1：第 2 轮离线修改、RTL 仿真门禁与并发保护单测
- **状态：** complete
- **准备动作（14:43）**：
  - 复盘第 1 轮 `cold_signal_segments.json` 与 `cold/result.json`，完成实硅延时标定（`0x1000000` ≈ 62 s/段 → `0x40000` ≈ 0.97 s/段、总 5 段 ≈ 4.85 s）。
  - 更新 `task_plan.md`、`findings.md`、`progress.md` 为第 2 轮收尾路线图，准备交付 Codex 执行门禁 1。

### 阶段 2：第 2 轮只读预检、第 0 页烧录与全量 64 KiB 核验
- **状态：** complete

### 阶段 3：第 2 轮四组复位路径对照采集
- **状态：** complete

### 阶段 4：恢复 V2C 基线与双倍核验
- **状态：** complete

### 阶段 5：四组结果定性、运行偏移对比与 Obsidian 归档
- **状态：** complete

## 第 2 轮测试矩阵
| 测试 | 输入 / 条件 | 预期结果 | 实际结果 | 状态 |
|------|------|---------|---------|------|
| 门禁 1：离线构建 + RTL 4/4 | `BOOT_DELAY=0x40000` + `tinyriscv-master` | 368 B、`secondary_anchor=0x114`、`lui t0, 0x40`、4/4 PASS | 368 B / 0x114 / lui t0,0x40 / 4/4 PASS | PASS |
| 门禁 1：并发保护离线单测 | `require_probe_idle(allow_stm32_capture=True)` | 放行已知 STM32 采集进程、拦截 DAPLink/未知 openocd | 离线单测11/11 PASS，包含探针保护和轨迹回归 | PASS |
| 阶段 2：第 2 轮只读预检 + 烧录 | 全新 `board_runs\<round2_run>` + STM32 只读复核 | V2C 64 KiB SHA-256 匹配、PB8 浮空/ADC 空闲、Page 0 烧录 64 KiB 回读 PASS | 新预检、STM32只读与64 KiB页内/页外核验通过 | PASS |
| 第 1 组 `cold` | 断电 PA0≤63 ≥3 s 后仅插 Type-C 等 ~10–12 s | 检出恰好 2 个低脉冲（~0.9–1.0 s ≥0.15 s）+ 尾高；双邮箱 PASS；记录 `entry` | 采集侧曾断电，SWD/ADC_ERROR，758个前置样本，未采邮箱 | INVALID_CAPTURE |
| 第 2 组 `no_reset_control` | 保持供电，STM32 采集期间连接/关闭 DAPLink OpenOCD | 全程 PA0≥3500、≥3 s 无任何低脉冲、尾高 | cold无效后止损跳过 | SKIPPED |
| 第 3 组 `manual` | 保持供电，STM32 稳采 ~1.5 s 后按 SW1，再等 ~10 s | 如实记录脉冲数/宽度与双邮箱 `entry`（若重跑则 2 脉冲 ~0.95 s + 尾高） | cold无效后止损跳过 | SKIPPED |
| 第 4 组 `srst` | 保持供电，STM32 稳采 ~1.5 s 后执行 `assert_srst`，再等 ~10 s | 如实记录脉冲数/宽度与双邮箱 `entry`（若重跑则 2 脉冲 ~0.95 s + 尾高） | cold无效后止损跳过 | SKIPPED |
| 阶段 4：V2C 恢复核验 | 恢复第 0 页 + 全量 64 KiB + 2 次基线 | 逐字节一致、SHA-256=`08E4C87C...`、2/2 调用返回 PASS、无残留进程 | 65,536 B逐字节及哈希匹配，2/2调用返回，STM32临时配置恢复 | PASS |

## 五问重启检查
| 问题 | 答案 |
|------|------|
| 我在哪里？ | 第2轮cold采集无效，已完成强制恢复，阶段5归档中 |
| 我要去哪里？ | 阶段 1（离线门禁）→ 用户放行 → 阶段 2（新预检与烧录）→ 阶段 3（四组复位对照）→ 阶段 4（V2C 恢复核验）→ 阶段 5（Obsidian 归档） |
| 目标是什么？ | 用 `BOOT_DELAY=0x40000` 完成 `cold`/`no_reset_control`/`manual`/`srst` 四组完整对照，实锤 SW1/SRST 重跑能力并查清 `entry` 偏移 |
| 我学到了什么？ | 第 1 轮已证实接线和 GPIOC0 驱动完全正常，标定 `0x1000000` 单段 ≈ 62 s，且 `boot_marker` 冷启动记录 `entry=0x00000000` |
| 我做了什么？ | 完成新预检与512 B烧录核验，cold失效后跳过后三组，恢复V2C及采集侧临时配置 |

2026-11-30 15:00:48 第2轮门禁1开始。仅读操作系统进程，openocd=0，工作区restore_pending=0。已保存三个受保护目录的逐文件哈希及本轮源文件快照至 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\round2_gate1_20261130_150048_359。不连接调试器，只做离线修改/仿真/单测。

## 第 2 轮门禁 1 执行记录

- 完成环境检查、唯一固件常数改动、两个分支并发保护、全新构建、反汇编核对、RTL 4/4和离线单测11/11。未启动任何OpenOCD。
- 新构建 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\builds\20261130_150215_409849。候选页 432f96d1563a6be8f16ffdfb538cd20f47b5417b3c5fec97e7951108a3af6f6e。
- 初次离线测试报3个替身代码格式错误，已修正测试文件；原日志offline_tests.log保留，最终结果见offline_tests_recheck.log。
- 核验脚本末尾Get-Process无进程时曾使PowerShell返回1，实际gate1_result.json已全部通过。本次用数组采集无进程结果并显式完成核对，未重复执行硬件动作。
- 旧构建与旧板测目录155文件未变。阶段1complete，阶段2–5pending。证据 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\round2_gate1_20261130_150048_359。

2026-11-30 15:11:44 用户独立授权第2轮阶段2–5。已确认候选页与汇编源固定哈希，进程和恢复残余均0。开始全新预检，不复用第1轮板测目录。前置证据 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\round2_live_20261130_151143_706。

第2轮阶段2补充：定向进程保护所用Get-CimInstance在普通执行环境被拒绝；只读进程查询在已批准权限环境可取得路径与命令行。未绕过互斥检查。后续并行控制分支需在该权限环境执行并保存PROBE_PROCESS_SNAPSHOT；这两次能力核查本身不接触硬件。

2026-11-30 15:13:58 第2轮全新预检通过，目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_151144_389817。V2C 65,536 B指纹与运行基线匹配。STM32新读数PB8浮空、GPIOB时钟开、ADC1_CR2=0、PA0/PB8均1，前后配置一致。即将执行固定候选页的program入口。

2026-11-30 15:16:15 第2轮阶段2 PASS。只替换512 B Page0，完整65,536 B页内匹配、页外逐字节保持，元数据页哈希正确。新目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_151144_389817。进入阶段3 cold采集。

2026-11-30 15:19:09 第2轮cold采集中ST-Link SWD读取失败，ADC_ERROR sample=1、restore=1，退出码虽0但采集无效。用户确认STM32或ST-Link曾断电。未执行cold邮箱读回与后续三组，不对短延时波形作功能判断。DAPLink已接回，按授权进入V2C恢复。

2026-11-30 15:24:50 第2轮阶段4完成。V2C全量逐字节匹配，SHA-256匹配，2/2调用返回通过。STM32后续只读发现临时ADC配置残留，已按本轮前置状态逐项恢复并回读通过，运行状态恢复，未改STM32 Flash。原cold仍INVALID_CAPTURE。结束0个OpenOCD与restore_pending，开始阶段5报告归档。


2026-11-30T15:28:48 第2轮阶段5已按止损结果闭环。归档 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果。cold INVALID_CAPTURE，后三组SKIPPED，V2C全量恢复与2/2基线PASS，STM32临时配置恢复PASS。全部阶段complete表示收尾完成，不表示四组实测通过。未新开硬件会话。
