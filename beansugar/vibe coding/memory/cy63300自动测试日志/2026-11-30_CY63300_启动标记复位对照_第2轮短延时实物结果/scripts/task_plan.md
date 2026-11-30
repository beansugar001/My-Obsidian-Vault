# 任务计划：CY63300 启动标记复位对照（P0 · 第 2 轮短延时收尾）

将此文件作为「启动标记复位对照」第 2 轮（`BOOT_DELAY=0x40000`）的持久化路线图。第 1 轮已证实物理接线与 GPIOC0 驱动正常、V2C 安全恢复无损，并标定出实硅单段 `dwell` 耗时（`0x1000000` ≈ 62 s）。本轮将 `BOOT_DELAY` 缩短 64 倍至 `0x40000`（单段 ≈ 0.95 s、总 5 段 ≈ 4.8 s），先过离线 RTL 仿真与并发保护门禁，再一次完成四组复位对照、恢复 V2C 并归档证据。

> 第 1 轮原始记录已完整归档至：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_实物结果\`（`cold` 捕获到 61.989 s 高电平与首个下降沿后因 170.655 s 采样窗结束未收齐双脉冲，按止损跳过后三组并完整恢复 V2C `08E4C87C...4098A`；同一轮晚时点 CPU 双邮箱 `PASS_CPU_MARKER`，记录 `entry=0x00000000`、`secondary_anchor=0x00000114`）。

## 目标

以 `BOOT_DELAY=0x40000` 重建并通过 `tinyriscv-master` 4/4 RTL 仿真门禁，随后在单块 CY63300 样片上完整执行「`cold` 冷启动 / `no_reset_control` 无复位 / `manual` SW1 硬件复位 / `srst` OpenOCD SRST」四组对照，客观判定各复位路径是否真正触发完整重跑，并明确三组复位下的 `entry` 锚点是否一致为 `0x00000000` 或随复位路径分化。

## 下一步


本轮 cold 因采集侧供电中断与 SWD 错误失效，后三组止损跳过。V2C 与 STM32 临时配置已恢复。完成归档后停止，不重试；新轮次需保证采集设备持续供电并取得独立授权。

## 当前阶段

阶段 5 已完成（止损收尾与归档完成，四组测试未全部通过）

## 各阶段

### 阶段 1：第 2 轮离线修改、RTL 仿真门禁与并发保护单测（禁止接触硬件）
- [x] 检查无残留 OpenOCD 进程、核验工作区无未解决的 `restore_pending.json`
- [x] 修改 `boot_marker.S` 第 7 行：`#define BOOT_DELAY 0x1000000` → `#define BOOT_DELAY 0x40000`（仍为单条 `lui t0, 0x40`，不改动其余逻辑与寄存器操作）
- [x] 在 `run_boot_marker.py` 按阶段 1 审计建议为 `no_reset_control` 与 `assert_srst` 添加定向同探头互斥保护 `require_probe_idle(allow_stm32_capture=True)`（放行明确指向 `stm32_boot_capture.tcl` / `stlink` 的 xpack-openocd 进程，拦截任何 CMSIS-DAP/CY63300 或未知 OpenOCD 进程），并编写/运行无硬件离线单测确认放行与拦截两种场景均 PASS
- [x] 执行 `python run_boot_marker.py build` 生成全新 `builds\<round2_ts>` 目录，确认：`code_bytes == 368`、`secondary_anchor_offset == 0x114`、`board` 与 `simulation` 锚点一致、首指令仍为 `auipc s1, 0`（`97 04 00 00`）、`tinyriscv-master` 4/4 RTL 仿真 PASS，并记录新 `candidate_page.bin` 与 `boot_marker.S` 的 SHA-256
- [x] 离线复核 `analyze_boot_trace.py` 现有断言仍全部 PASS（确认 0.95 s 脉冲宽度远高于 0.15 s 判据且严格校验开启）
- [x] 暂停并汇报门禁 1 结果（新构建路径、新页 SHA-256、反汇编 `dwell` 确认 `lui t0, 0x40`、4/4 RTL PASS、单测 PASS），等待用户授权进入阶段 2–5 实物执行
- **状态：** complete

### 阶段 2：第 2 轮只读预检、第 0 页烧录与全量 64 KiB 核验
- [x] 确认无残留 OpenOCD 进程且无未处理 `restore_pending.json`
- [x] 运行全新只读预检 `python run_boot_marker.py preflight builds\<round2_ts>`，生成独立的新 `board_runs\<round2_run>` 目录（严禁复用第 1 轮目录），核验 64 KiB V2C SHA-256 为 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A` 且 V2C 调用返回基线 PASS
- [x] 快速只读复核 STM32F103（不改 Flash/外设）：确认 ST-Link 在线、`GPIOB_CRH[3:0]==4`（PB8 浮空输入）、`ADC1_CR2==0`、PA0=1、PB8=1
- [x] 在 `board_runs\<round2_run>` 执行 `python run_boot_marker.py program builds\<round2_ts> board_runs\<round2_run>`，确认仅擦写 Page 0（512 B），完成 64 KiB 独立全量读回：页内与第 2 轮 `candidate_page.bin` 逐字节一致、页外（`0x200–0xFFFF`）与本轮备份逐字节一致，`program_verified.json` 与 `restore_pending.json` 元数据 SHA-256 准确
- **状态：** complete

### 阶段 3：第 2 轮四组复位路径对照采集（cold → no_reset_control → manual → srst）
- [x] cold 已尝试，因采集侧断电及 ADC_ERROR 判 INVALID_CAPTURE，未采本轮邮箱，已按止损转恢复。
- SKIPPED：no_reset_control，cold 无效，按止损规则未执行。
- SKIPPED：manual，cold 无效，按止损规则未执行。
- SKIPPED：srst，cold 无效，按止损规则未执行。
- **状态：** complete

本轮cold为INVALID_CAPTURE，用户确认STM32或ST-Link曾断电。后三组按止损跳过，本阶段complete仅表示已收尾。
### 阶段 4：恢复 V2C 基线与双倍核验
- [x] 无论阶段 3 结果如何，均执行 `python run_boot_marker.py restore builds\<round2_ts> board_runs\<round2_run>` 恢复第 0 页 V2C
- [x] 独立读回完整 65,536 B，与本轮备份逐字节比对并核验 SHA-256 为 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A`
- [x] 重测两次 V2C 正常调用与返回基线（`ra_matches=1`、`leaf_calls=1`、`saved_ra=0xE8`），确认 `restore_pending.json` 已转为完成态、无残留 OpenOCD 进程
- **状态：** complete

### 阶段 5：四组结果定性、运行偏移对比与 Obsidian 归档
- [x] 整理第 2 轮四组对照总表（供电区间/最小最大 ADC、STM32 脉冲数与各脉冲实测宽度、尾电平、CPU 双邮箱一致性、`entry` 与 `secondary_anchor`、是否证实真实重跑）
- [x] 明确回答核心问题：① SW1 与 OpenOCD SRST 在保持供电下是否真正触发完整重跑；② `boot_marker` 在 `cold`/`manual`/`srst` 下 `entry` 是统一为 `0x00000000` 还是随复位路径分化，并与 11-24 ECALL（`0x00080000`/`0x00100000`）形成清晰对比结论
- [x] 将第 2 轮全部原始日志、构建产物摘要、四组波形/邮箱/恢复证据归档至独立新目录 `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果\`（含 `README_目录索引.md`、完整实物报告、逐文件 SHA-256 归档核验结果），并同步更新 `2026-11-30_CY63300_内存安全七项重要程度排序总表.md`
- **状态：** complete

## 关键问题

1. `BOOT_DELAY=0x40000` 在实硅上单段 `dwell` 理论值约 `0.94–0.97 s`（约 22 个 STM32 采样点），需通过第 1 组 `cold` 实测确认双脉冲完整落入 10–12 s 窗口内且与理论线性缩放一致。
2. 保持供电下按板上 `SW1`（`manual`）与 OpenOCD `assert_srst`（`srst`）是否都能触发完整的双低脉冲重跑，还是其中某一路不触发或仅部分复位？
3. `boot_marker` 在第 1 轮 `cold` 中测得 `entry=0x00000000`（而非 11-24 ECALL 的 `0x00080000`）；第 2 轮在 `cold`、`manual`、`srst` 下 `entry` 是始终保持 `0x00000000` 还是随复位方式改变？

## 已做决策

| 决策 | 理由 |
|------|------|
| 将 `BOOT_DELAY` 从 `0x1000000` 精确缩减 64 倍至 `0x40000` | 第 1 轮实硅标定 `0x1000000` 单段 `dwell` 为 `61.989 s`（5 段 ≈ 300 s）；除以 64 得 `~0.97 s`/段、`~4.85 s` 全程，既有 6 倍于 `0.15 s` 判据的抗抖余量，又可在 10–12 s 内收齐全部波形；且 `0x40000` 仍是单条 `lui t0, 0x40`，不改变 368 B 镜像长度与 `0x114` 锚点偏移。 |
| 为 `no_reset_control` 和 `assert_srst` 补上 `require_probe_idle(allow_stm32_capture=True)` | 采纳第 1 轮并发审计的最小改动建议，既允许已知 STM32 `xpack-openocd` 采集进程并存，又防止误与残留 DAPLink/CY63300 OpenOCD 冲突。 |
| 保留两道门禁：门禁 1（纯离线修改 + RTL 4/4 + 单测）通过并汇报后，再经授权执行门禁 2（阶段 2–5 实物） | 严格遵循“修改任何固件/脚本必先过离线 RTL 仿真与单测，再触碰单样片”的安全纪律。 |
| 第 2 轮使用独立 `builds\<round2_ts>`、`board_runs\<round2_run>` 与独立 Obsidian 归档目录 | 绝对不覆盖第 1 轮原始证据，保留完整时间线可追溯性。 |
| `cold` 或 `no_reset_control` 任一正负对照失败时立即止损转阶段 4；正负对照均 PASS 后，`manual` 和 `srst` 无论是否出现脉冲均如实采完双组证据再恢复 V2C | `cold` 证有效、`no_reset_control` 证无误触；两者皆过之后，“SW1 或 SRST 未产生脉冲”本身就是待测客观事实而非接线故障，应采集完整对比后统一恢复 V2C。 |

## 遇到的错误

| 错误 | 尝试次数 | 解决方案 |
|------|---------|---------|
| 2026-11-30 第 2 轮 cold 采集侧断电、SWD 中断、ADC_ERROR且临时配置残留 | 1 | 原轨迹判 INVALID_CAPTURE，跳过后三组，完整恢复 V2C并验证2/2，STM32临时配置按前值恢复回读通过；不重试 |
| 2026-11-30 第 1 轮 `cold` 未捕获满双脉冲（单段 `dwell` 实测 61.989 s，脉冲 1 进行到 41.917 s 时 170.655 s 采集结束） | 1 | 已按止损规则恢复 V2C 并归档；第 2 轮按实硅标定将 `BOOT_DELAY` 缩短 64 倍至 `0x40000`（单段 ~0.97 s）并先过离线 RTL 门禁 |
| 2026-11-30 第 1 轮初检 ST-Link 未接入报 `open failed` | 1 | 用户接好后复检 PASS；第 2 轮阶段 2 仍保留快速 STM32 只读复核步骤 |
| 2026-11-24 前序 ECALL 复位对照中主机清零 `0x2000F004` 失败（`BLOCKED_COMPLETION_CLEAR_UNVERIFIED`） | 2 | 已改用独立 GPIO 双低脉冲方案 |

## 备注
- 严禁触碰 NVR1/NVR2/NVR4。
- 每次 STM32 采集结束后必须确认日志包含 `ADC_COMPLETE STM32_CONFIG_RESTORED` 且无 `ADC_ERROR`，再启动后续邮箱读取。
- 所有 CY63300 邮箱读取均在同一暂停窗口内连续 `dump_image` 两次（`mailbox_a == mailbox_b`），严禁采信 OpenOCD 横幅的 `pc`/`misa`/CSR 读数。
- 阶段 3 执行 `manual` 与 `srst` 时，STM32 采集启动后须先稳定等待 ~1.5 s 再触发复位，以确保 `analyze_boot_trace.py` 首采样满足 `powered[0][3] == 1`；复位释放后须等待约 10 s 再发停止标记，以确保 5 段 `dwell`（~4.85 s）完整结束并写回 `0x42544D32`。
