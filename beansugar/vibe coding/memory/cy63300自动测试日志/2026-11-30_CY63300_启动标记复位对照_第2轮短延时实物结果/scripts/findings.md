# 发现与决策：CY63300 启动标记复位对照（P0）

## 需求
- 目的：解决 2026-11-24 ECALL 测试中暴露的两个核心问题：
  1. 同一 ECALL 候选页在 3 次独立冷启动中 CPU 执行偏移均为 `0x00080000`，而在历史 SRST 试验中为 `0x00100000`；需明确冷启动、SW1 硬件复位、OpenOCD SRST 下的真实执行偏移与重跑行为。
  2. 上轮复位对照因主机常规内存写和显式 SBA 写均未能清零 `0x2000F004` 旧完成字而止步于 `BLOCKED_COMPLETION_CLEAR_UNVERIFIED`，本次通过独立 GPIO 双低脉冲绕开主机清零依赖。

## 第 1 轮（2026-11-30 上午–14:36）实硅关键发现
- **归档位置**：
  - 阶段 1 预检：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_阶段1预检\`
  - 实物结果与恢复：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_实物结果\`（141 个文件逐一 SHA-256 核验通过）
- **物理接线与 GPIOC0 驱动已 100% 实硅证实**：
  - `H2-3→PB8`、`H2-1→PA0`、`H2-2→GND`、`DAPLink nRESET→U5-8` 已确认。
  - `cold` 采集 4074 样本（170.655 s，约 42 ms/样本），`ADC_COMPLETE STM32_CONFIG_RESTORED` 且 `adc_error=false`：
    - `14:21:44.046–14:22:09.089`：断电区间 `PA0` ADC ≤ 63（最低 0），连续 **25.043 s**；
    - `14:22:09.131–14:23:11.120`：上电后 `PB8` 稳定高电平 **61.989 s**（1480 样本），对应 `boot_marker.S` 第 1 段 `dwell`；
    - `14:23:11.159–14:23:53.076`：`PB8` **准时拉低**进入脉冲 1，低电平持续 **41.917 s** 时采集窗口结束（尚未走完 ~62 s 低电平）；
    - `14:27:05`（上电后 **296 s**）：接回 DAPLink 采得 CPU 双邮箱 `PASS_CPU_MARKER`（`identity=0x42544D31`、`complete=0x42544D32`、`snapshots_match=true`），5 段 `dwell` × ~60 s ≈ 300 s，与 296 s 完工完美吻合。
- **实硅精确时间标定**：
  - `BOOT_DELAY = 0x1000000`（16,777,216 次 `addi t0,t0,-1; bnez t0,1b` 循环）实测单段 `dwell` ≈ **60–62 s**（约 3.6–3.7 µs/次循环）。
  - 缩小 **64 倍**改为 **`BOOT_DELAY = 0x40000`**（262,144 次循环）：
    - 单段 `dwell` ≈ **0.94–0.97 s**（STM32 42 ms/点下约 22–23 个样本，是 `analyze_boot_trace.py` `0.15 s` 阈值的 6 倍以上）；
    - 全程 5 段 `dwell` ≈ **4.7–4.9 s**（10–12 s 采集窗口即可完整覆盖并保留充足尾高余量）；
    - 指令编码同为单条 `lui t0, 0x40`（4 字节），`board.bin` 长度保持 **368 B**、`secondary_anchor` 保持偏移 **`0x114`**。
- **重大意外发现：`entry = 0x00000000`**：
  - 第 1 轮 `cold/result.json` 记录 `entry = 0x00000000`、`secondary_anchor = 0x00000114`（满足 `anchor == entry + 0x114`），与 11-24 ECALL 冷启动 3/3 的 `0x00080000` 以及历史 SRST 的 `0x00100000` 不同。
  - 这证明 `0x00080000` 不是所有冷启动的恒定运行偏移；第 2 轮完成四组对照后，将明确 `boot_marker` 在 `cold`/`manual`/`srst` 下是否统一为 `0x00000000`。
- **第 1 轮已修复与待补强的脚本项**：
  - **已修复**：`run_cold_boot.program` 已改为写入 `digest(page)`；`analyze_boot_trace.py` 已补强拒绝初始低电平/额外短低段且失败仍落盘 `trace_result.json`（8 项离线断言通过）。
  - **第 2 轮待补强**：按 `05_并发互斥最小修改建议.md`，在 `run_boot_marker.py` 的 `no_reset_control` 与 `assert_srst` 前新增定向保护 `require_probe_idle(allow_stm32_capture=True)`，放行已知 STM32 `xpack-openocd` 采集进程、拦截任何 DAPLink/CY63300 或未知 OpenOCD 进程。
- **样片当前状态**：
  - V2C 已完整恢复并核验（65,536 B SHA-256 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A`，2/2 调用返回基线 `ra_matches=1, leaf_calls=1, saved_ra=0xE8` PASS），`restore_pending.json` 已结案，无残留 OpenOCD 进程。

## 第 2 轮技术决策
| 决策 | 理由 |
|------|------|
| 修改 `boot_marker.S` 第 7 行 `BOOT_DELAY` 为 `0x40000` | 基于实硅 61.989 s 精确标定，64 倍缩减后单段 ~0.97 s、全程 ~4.85 s，且保持 368 B 与 `0x114` 锚点不变 |
| 修改 `run_boot_marker.py` 增加 `require_probe_idle(allow_stm32_capture=True)` | 消除 `no_reset_control`/`assert_srst` 期间与残留 DAPLink OpenOCD 冲突的盲区，同时不误拦 STM32 采集进程 |
| 严格保留两阶段门禁（门禁 1 离线 RTL + 单测 → 门禁 2 实物四组 + V2C 恢复） | 改动固件源码后必须先过 `tinyriscv-master` 4/4 RTL 仿真并确认反汇编、大小、偏移、新哈希，再触碰硬件 |
| `manual` 与 `srst` 启动 STM32 后先静待 ~1.5 s 再触发复位，复位后等待 ~10 s 再停采 | 确保满足 `powered[0][3] == 1` 首采样要求，并留足 2 倍于 ~4.85 s 全程的尾高与邮箱写入时间 |

## 资源与路径
- 工程目录：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker`
- 核心文件：`boot_marker.S`、`tb_boot_marker.sv`、`run_boot_marker.py`、`stm32_boot_capture.tcl`、`analyze_boot_trace.py`
- 并发建议文档：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_阶段1预检\audit\05_并发互斥最小修改建议.md`
- 第 1 轮构建目录（只读保留）：`builds\20261124_185745_625206`、`builds\20261130_135852_319841`
- 第 1 轮板测目录（只读保留）：`board_runs\20261130_135930_088116`
- 参考 RTL：`D:\project\tools\tinyriscv-master\rtl`
- DAPLink OpenOCD：`D:\project\tools\tinyriscv-master\tools\openocd\openocd.exe` + `C:\Users\24796\Documents\组\CY63300_I2C_BLACKBOX\03_experiments\bbx_v76a_100k.cfg`
- STM32 OpenOCD：`D:\project\tools\xpack-openocd-0.12.0-7`
- V2C 基线 SHA-256：`08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A`
- 第 2 轮规划目标归档目录：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果\`

2026-11-30 15:00:48 第2轮门禁1开始。仅读操作系统进程，openocd=0，工作区restore_pending=0。已保存三个受保护目录的逐文件哈希及本轮源文件快照至 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\round2_gate1_20261130_150048_359。不连接调试器，只做离线修改/仿真/单测。

## 第 2 轮门禁 1 实际核验

- 时间 2026-11-30 15:05:39。纯离线。环境开始和结束均无 openocd 和未处理 restore_pending.json。
- boot_marker.S 与本轮修改前副本逐字节比较，仅 BOOT_DELAY 从0x1000000替换为0x40000；其余内容相同。新板测二进制相较第1轮只变动0x162、0x163两个字节。
- 新构建 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\builds\20261130_150215_409849。code_bytes=368，board/simulation secondary_anchor均0x114，首指令97 04 00 00。dwell为000402b7 / lui t0,0x40，其后直接是循环addi，单条指令装载0x40000。
- 页SHA-256为 432f96d1563a6be8f16ffdfb538cd20f47b5417b3c5fec97e7951108a3af6f6e，汇编源SHA-256为 652e5c4f7025e41dee20ead7cc230eba1b16d22f694d5d3f959e31fcd841085b。tinyriscv-master RTL仿真4/4通过，仿真仍使用16次短循环。
- 新require_probe_idle仅用于no_reset_control/assert_srst。按可执行路径及明确采集器或stlink参数放行STM32；CMSIS-DAP、bbx、CY63300配置及未知OpenOCD均阻断，查询失败也阻断。read_result函数源码逐字相同。
- 离线单测最终11/11通过，包含0.95秒双低脉冲cold/manual/srst、恒高no_reset_control以及异常轨迹拒绝。初版测试文件的上下文管理器换行混入加号，已在测试文件修正并重跑；初次失败日志保留，没有硬件调用。
- 原受保护三个目录的155个文件路径、大小、SHA-256均与本轮开始时相同；analyze_boot_trace.py没有修改。
- 0.97秒每段和4.85秒全程为按旧观测比例外推，尚无本轮实物脉冲结果。前轮未取得完整脉冲，不能把外推值称为已精确验证的周期。
- 证据与diff位于 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\round2_gate1_20261130_150048_359。阶段1complete，阶段2–5pending。

2026-11-30 15:11:44 用户独立授权第2轮阶段2–5。已确认候选页与汇编源固定哈希，进程和恢复残余均0。开始全新预检，不复用第1轮板测目录。前置证据 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\round2_live_20261130_151143_706。

第2轮阶段2补充：定向进程保护所用Get-CimInstance在普通执行环境被拒绝；只读进程查询在已批准权限环境可取得路径与命令行。未绕过互斥检查。后续并行控制分支需在该权限环境执行并保存PROBE_PROCESS_SNAPSHOT；这两次能力核查本身不接触硬件。

2026-11-30 15:13:58 第2轮全新预检通过，目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_151144_389817。V2C 65,536 B指纹与运行基线匹配。STM32新读数PB8浮空、GPIOB时钟开、ADC1_CR2=0、PA0/PB8均1，前后配置一致。即将执行固定候选页的program入口。

2026-11-30 15:16:15 第2轮阶段2 PASS。只替换512 B Page0，完整65,536 B页内匹配、页外逐字节保持，元数据页哈希正确。新目录 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\board_runs\20261130_151144_389817。进入阶段3 cold采集。

2026-11-30 15:19:09 第2轮cold采集中ST-Link SWD读取失败，ADC_ERROR sample=1、restore=1，退出码虽0但采集无效。用户确认STM32或ST-Link曾断电。未执行cold邮箱读回与后续三组，不对短延时波形作功能判断。DAPLink已接回，按授权进入V2C恢复。

2026-11-30 15:24:50 第2轮阶段4完成。V2C全量逐字节匹配，SHA-256匹配，2/2调用返回通过。STM32后续只读发现临时ADC配置残留，已按本轮前置状态逐项恢复并回读通过，运行状态恢复，未改STM32 Flash。原cold仍INVALID_CAPTURE。结束0个OpenOCD与restore_pending，开始阶段5报告归档。


2026-11-30T15:28:48 第2轮阶段5已按止损结果闭环。归档 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果。cold INVALID_CAPTURE，后三组SKIPPED，V2C全量恢复与2/2基线PASS，STM32临时配置恢复PASS。全部阶段complete表示收尾完成，不表示四组实测通过。未新开硬件会话。
