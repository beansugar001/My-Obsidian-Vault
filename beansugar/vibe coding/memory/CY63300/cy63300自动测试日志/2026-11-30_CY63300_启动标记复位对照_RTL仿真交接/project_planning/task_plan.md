# 任务计划：CY63300 启动标记复位对照（P0 · 第 3 轮短延时收尾）

将此文件作为「启动标记复位对照」第 3 轮的持久化路线图。第 2 轮已验证 `builds\20261130_150215_409849`（`BOOT_DELAY=0x40000`）离线门禁全部 PASS 且 Page 0 烧录/恢复链路无误，仅在 `cold` 采集时因 ST-Link USB 接触松动短暂断电触发 `INVALID_CAPTURE` 止损并完整恢复 V2C 与 STM32 配置。本轮零改动复用门禁 1 产物，稳住 ST-Link 供电后完成四组对照、恢复 V2C 并归档证据。

> 历史轮次已完整只读归档：
> - 第 1 轮实物结果：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_实物结果\`（证实接线与 GPIOC0 驱动正常，标定 `0x1000000` ≈ 62 s/段，晚时点双邮箱 `entry=0x00000000`）
> - 第 2 轮离线门禁：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第2轮离线门禁\`（`builds\20261130_150215_409849` 4/4 RTL PASS + 11/11 单测 PASS）
> - 第 2 轮实物结果：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果\`（ST-Link 断电致 `cold` `INVALID_CAPTURE`，V2C 与 STM32 均完整恢复）

## 目标

零改动复用门禁 1 已验收镜像 `builds\20261130_150215_409849`（`BOOT_DELAY=0x40000`，候选页 SHA-256 `432f96d1563a6be8f16ffdfb538cd20f47b5417b3c5fec97e7951108a3af6f6e`），在保持 STM32/ST-Link 持续稳定供电前提下完成「`cold` / `no_reset_control` / `manual`（SW1）/ `srst`」四组复位对照，明确各复位路径真实重跑行为与 `entry` 地址锚点，最后恢复 V2C 并归档。

## 下一步


本轮已按止损恢复并归档，暂停实物。cold通过，无复位前置未建立恒高。下一轮需独立授权，优先连续覆盖一次邮箱会话前、中、后的GPIO/供电，定位变化起点。

## 当前阶段




阶段 5 已完成（本轮按止损闭环，四组未全部通过）

## 各阶段

### 阶段 1：复用门禁 1 离线产物与源码指纹复核（已完成）
- [x] 复核 `boot_marker.S` SHA-256 为 `652e5c4f7025e41dee20ead7cc230eba1b16d22f694d5d3f959e31fcd841085b`（仅 `BOOT_DELAY=0x40000`）
- [x] 复核 `run_boot_marker.py` SHA-256 为 `e45a427213616511c1db2e2cc134247367ed2ec6233b4196fcafa810e941d2cb`（含 `require_probe_idle(allow_stm32_capture=True)`）
- [x] 复核 `builds\20261130_150215_409849\candidate_page.bin` SHA-256 为 `432f96d1563a6be8f16ffdfb538cd20f47b5417b3c5fec97e7951108a3af6f6e`（368 B、`secondary_anchor=0x114`、4/4 RTL PASS、11/11 离线单测 PASS）
- **状态：** complete

### 阶段 2：第 3 轮全新只读预检、第 0 页烧录与全量 64 KiB 核验
- [x] 确认 0 个残留 OpenOCD 进程、无未处理 `restore_pending.json`，且三项门禁 1 指纹保持一致
- [x] 运行 `python run_boot_marker.py preflight builds\20261130_150215_409849` 生成独立的新 `board_runs\<round3_run>`（严禁复用第 1、2 轮目录），核验 V2C 64 KiB SHA-256 为 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A` 且 V2C 调用返回基线 PASS
- [x] 执行 STM32F103 只读核验（不改 Flash/外设），确认 ST-Link 接触稳固在线、`GPIOB_CRH[3:0]==4`（PB8 浮空输入）、`ADC1_CR2==0`、`PA0=1`、`PB8=1`
- [x] 执行 `python run_boot_marker.py program builds\20261130_150215_409849 board_runs\<round3_run>`，确认仅擦写 Page 0（512 B），64 KiB 独立全量读回页内匹配 `432f96d1...`、页外（`0x200–0xFFFF`）匹配本轮备份，`program_verified.json` 与 `restore_pending.json` 哈希一致
- **状态：** complete

### 阶段 3：第 3 轮四组复位路径对照采集（cold → no_reset_control → manual → srst）
- [x] cold 波形PASS，低脉冲采样宽度0.912 s与0.893 s。双邮箱一致，identity=0x42544D31、complete=0x42544D32、entry=0、secondary_anchor=0x114，启动页匹配。未使用容错重采。
- [x] no_reset_control前置观察已采完，供电RAW=3961–4095稳定，但PB8出现15个低段，MARKER_NOT_CONFIRMED。在CY63300连接动作发出前止损，未执行本组run_boot_marker.py no_reset_control及并发保护实物分支。
- SKIPPED：manual，无复位前置窗口出现低电平，按止损规则未执行。
- SKIPPED：srst，无复位前置窗口出现低电平，按止损规则未执行。
- **状态：** complete

### 阶段 4：恢复 V2C 基线与双倍核验
- [x] 无论阶段 3 结果如何，均执行 `python run_boot_marker.py restore builds\20261130_150215_409849 board_runs\<round3_run>` 恢复第 0 页 V2C
- [x] 独立读回完整 65,536 B，与本轮备份逐字节比对并核验 SHA-256 为 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A`
- [x] 重测两次 V2C 正常调用与返回基线（`ra_matches=1`、`leaf_calls=1`、`saved_ra=0xE8`），确认 `restore_pending.json` 已结案、STM32 配置为默认干净态、0 个残留 OpenOCD 进程
- **状态：** complete

### 阶段 5：四组结果定性、运行偏移对比与 Obsidian 归档
- [x] 整理第 3 轮四组对照总表（最小/最大 PA0、脉冲数与各脉冲实测宽度、尾电平、CPU 双邮箱一致性、`entry` 与 `secondary_anchor`、是否证实真实重跑）
- [x] 明确回答核心问题：① `BOOT_DELAY=0x40000` 实测单段宽度是否吻合 ~0.95–0.97 s；② SW1 与 SRST 在保持供电下是否真正触发完整重跑；③ `boot_marker` 在 `cold`/`manual`/`srst` 下 `entry` 是统一为 `0x00000000` 还是分化，并与 11-24 ECALL（`0x00080000`/`0x00100000`）清晰对照
- [x] 归档全部第 3 轮证据至全新独立目录 `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第3轮短延时实物结果\`（含 `README_目录索引.md`、完整中文报告、原始日志与逐文件 SHA-256 核验清单），并同步更新 `2026-11-30_CY63300_内存安全七项重要程度排序总表.md`
- **状态：** complete

## 关键问题

1. 在稳固 ST-Link 供电避免碰断后，`BOOT_DELAY=0x40000` 在 `cold` 下是否检出恰好 2 个 ~0.95–0.97 s 低脉冲？
2. 保持供电下按板上 `SW1`（`manual`）与 OpenOCD `assert_srst`（`srst`）是否都能触发完整双低脉冲重跑？
3. `boot_marker` 在 `cold`/`manual`/`srst` 下记录的 `entry` 是否统一为 `0x00000000`，还是随复位方式出现偏移？

## 已做决策

| 决策 | 理由 |
|------|------|
| 第 3 轮零改动复用 `builds\20261130_150215_409849` | 门禁 1 产物、源码、运行器三项 SHA-256 已验证完全未变，无需重复离线修改与构建。 |
| `cold` 若仅因 ST-Link 接触松动出现 `INVALID_CAPTURE`，允许在恢复 STM32 临时 ADC 配置后最多不重刷重采 1 次 | 避免因采集侧 USB 接触抖动而白白多消耗一次单样片 Flash 擦写周期；若采集完整但波形判为 `MARKER_NOT_CONFIRMED` 则仍立即止损恢复 V2C。 |
| 第 2/3/4 组全程零 USB 插拔 | 一旦 `cold` 结束并接回 DAPLink，后续 `no_reset_control` / `manual`（轻按 SW1）/ `srst` 均无需再碰任何 USB 线，大幅降低 ST-Link 断连风险。 |
| 在已批准的操作系统只读进程查询环境下执行 `no_reset_control` 与 `assert_srst` | 第 2 轮发现普通受限环境无法查 CIM 命令行，提前明确使用已批准的只读进程查询能力，确保 `require_probe_idle` 正常输出 `PROBE_PROCESS_SNAPSHOT` 且不绕过保护。 |

## 遇到的错误

| 错误 | 尝试次数 | 解决方案 |
|------|---------|---------|
| 2026-11-30 第 2 轮 `cold` 期间 ST-Link/STM32 因接触不良断电，SWD 读 CTRL/STAT 失败（`ADC_ERROR`、`INVALID_CAPTURE`） | 1 | 已完整恢复 V2C 与 STM32 临时 ADC/PA0 配置；第 3 轮稳固 ST-Link 侧供电，并增加仅针对 `INVALID_CAPTURE` 的最多 1 次不重刷重采容错 |
| 2026-11-30 第 1 轮 `cold` 因 `BOOT_DELAY=0x1000000` 单段 62 s 超出 170 s 采集窗未收齐双脉冲 | 1 | 已在门禁 1 缩减 64 倍至 `0x40000` 并通过 4/4 RTL 与 11/11 单测 |

## 备注
- 严禁触碰 NVR1/NVR2/NVR4。
- 严禁覆盖第 1、2 轮的任何 `builds\`、`board_runs\` 或 Obsidian 归档目录。
- 所有 CY63300 邮箱读取均在同一暂停窗口内连续 `dump_image` 两次（`mailbox_a == mailbox_b`），严禁采信 OpenOCD 横幅的 `pc`/`misa`/CSR 读数。

## 仿真交接补充

2026-11-30 已制作仿真交接，包内快照离线重编译4/4 PASS。原阶段保持结案，未重开实物。

