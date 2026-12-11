# 发现与决策：CY63300 启动标记复位对照（P0）

## 需求
- 目的：在单块 CY63300 样片上以独立 GPIO 双低脉冲 + CPU 双 AUIPC 锚点完成 `cold` / `no_reset_control` / `manual`（SW1） / `srst` 四组复位对照，明确各复位路径是否真正触发完整重跑，并厘清 `boot_marker` 的 `entry` 与 2026-11-24 ECALL（`0x00080000` / `0x00100000`）运行偏移的对应关系。

## 历史轮次实硅与门禁关键发现

### 第 1 轮（`BOOT_DELAY=0x1000000`，2026-11-30 14:14–14:36）
- 归档：`2026-11-30_CY63300_启动标记复位对照_阶段1预检`、`2026-11-30_CY63300_启动标记复位对照_实物结果`
- **实锤接线与 GPIOC0 驱动正常**：`PA0` 断电归零 25.043 s；上电后 `PB8` 高电平持续 **61.989 s**（第 1 段 `dwell`）随后准时拉低，低电平持续 41.917 s 时 170.655 s 采集结束；上电 296 s 后双邮箱 `PASS_CPU_MARKER`（`0x42544D31` / `0x42544D32`），5 段 `dwell` × ~60 s 吻合 296 s。
- **意外测得 `entry = 0x00000000`、`secondary_anchor = 0x00000114`**（不同于 11-24 ECALL 冷启动的 `0x00080000`）。
- 标定 `BOOT_DELAY = 0x40000`（缩小 64 倍）：理论单段 ~0.97 s、总 5 段 ~4.85 s，保持单条 `lui t0, 0x40`、368 B 镜像、`0x114` 锚点。

### 第 2 轮门禁 1（离线，2026-11-30 15:02–15:08）
- 归档：`2026-11-30_CY63300_启动标记复位对照_第2轮离线门禁`
- 构建目录：`builds\20261130_150215_409849`
- 已验证三项不可变指纹（第 3 轮开始前已二次核对一致）：
  - `boot_marker.S`：`652e5c4f7025e41dee20ead7cc230eba1b16d22f694d5d3f959e31fcd841085b`
  - `run_boot_marker.py`：`e45a427213616511c1db2e2cc134247367ed2ec6233b4196fcafa810e941d2cb`
  - `candidate_page.bin`：`432f96d1563a6be8f16ffdfb538cd20f47b5417b3c5fec97e7951108a3af6f6e`
- 与第 1 轮二进制仅 `0x162`、`0x163` 两字节不同（`lui t0, 0x40`）；`tinyriscv-master` 4/4 RTL PASS；离线单测 11/11 PASS。

### 第 2 轮实物尝试（2026-11-30 15:11–15:29）
- 归档：`2026-11-30_CY63300_启动标记复位对照_第2轮短延时实物结果`（`board_runs\20261130_151144_389817`）
- 阶段 2 预检与 Page 0 烧录 64 KiB 核验全绿。
- 阶段 3 `cold` 在 `15:16:51`（采集 34.431 s 后）因 ST-Link 接触松动导致 STM32/ST-Link 断电，SWD 读 CTRL/STAT 失败（`ADC_ERROR sample=1 restore=1`、`INVALID_CAPTURE`），后三组按止损跳过。
- **已完整清理恢复**：CY63300 V2C 65,536 B SHA-256 `08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A` + 2/2 基线 PASS；STM32 临时滞留的 `ADC1_CR2=3` 与 `PA0` 模拟输入已按采集前保存值逐项恢复并回读核验（`STM32_CAPTURE_CONFIG_RECOVERED`）。
- **环境发现**：`require_probe_idle` 使用 PowerShell `Get-CimInstance Win32_Process` 查命令行，需在已批准的操作系统只读权限环境下执行（普通受限沙箱查不到命令行）。

## 第 3 轮改进决策
| 决策 | 理由 |
|------|------|
| 零改动复用 `builds\20261130_150215_409849` | 门禁 1 产物未变，省去重复构建且保持单变量复测 |
| 仅对 `cold` 的 `INVALID_CAPTURE`（ST-Link 瞬断）放开最多 1 次不重刷重采 | 保护单样片 Flash 不因采集侧接触问题反复擦写，同时保留完整波形判定 `MARKER_NOT_CONFIRMED` 即刻止损的严格科学标准 |
| 明确操作防抖要点：ST-Link/STM32 固定独立一侧，仅插拔 CY63300 的 Type-C/DAPLink | 从源头消除第 2 轮的接触断电根因；`cold` 完成后第 2/3/4 组全程零 USB 插拔 |

## 资源与路径
- 工程目录：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker`
- 指定复用构建：`builds\20261130_150215_409849`
- V2C 基线 SHA-256：`08E4C87C985E56CE9BEB09FD967DD7B4AD3B602DCD62F3A4A1002C64DDB4098A`
- 第 3 轮目标归档目录：`D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第3轮短延时实物结果\`


2026-11-30T15:35:14 第3轮授权开始。三项固定指纹匹配，OpenOCD与未处理恢复标记均0。零源码改动，开始全新预检。证据 C:\Users\24796\Documents\组\CY63300_内存安全首轮\stack_registration_capture_20261124\ecall_baseline\boot_marker\round3_live_20261130_153513_978。



第3轮新预检及STM32只读核验通过，board_runs/20261130_153514_431303，V2C完整指纹与调用返回通过，PB8浮空、ADC空闲、PA0/PB8=1，准备执行固定候选Page0烧录。


2026-11-30T15:39:57 第3轮阶段2 PASS。Page0固定候选、64KiB页内页外逐字节匹配，恢复标记已建立。开始cold，STM32/ST-Link必须持续供电，只插拔CY63300侧USB。


2026-11-30T15:41:49 第3轮cold独立波形PASS。2044样本，断电RAW≤63持续12.182 s，检出两低脉冲采样宽度0.912 s、0.893 s，末态高。ADC_COMPLETE STM32_CONFIG_RESTORED存在，无ADC_ERROR，STM32采集进程已退出。短延时双脉冲首次取得有效实物记录。当前等待接回DAPLink后采同暂停窗口双邮箱；不以波形替代CPU锚点验证。


2026-11-30T15:43:26 cold双邮箱与候选页核验PASS。entry=0x00000000，secondary_anchor=0x00000114，两次邮箱一致。即将进行保持供电的无复位负对照，之后不再插拔USB。记录文本阶段2的restore_pending.json引用已纠正，未改动任何实际marker、固件或执行脚本。


2026-11-30T15:44:27 第3轮no_reset_control前置采样完整、ADC正常恢复，697样本/29.358 s，供电RAW=3961–4095，PB8出现15个完整低段（0.889–0.958 s）。此时本组CY63300连接与关闭尚未执行，不能把低段归因于本组连接。按任何低脉冲即止损的规则跳过SW1/SRST，转V2C恢复。本轮cold波形和双邮箱PASS仍独立保留；无复位恒高条件未建立，后续重跑判据不具备。


2026-11-30T15:49:23 第3轮阶段4完成。V2C 65,536 B逐字节与哈希匹配，调用返回2/2通过；末次STM32临时配置只读比对通过。cold PASS，无复位前置MARKER_NOT_CONFIRMED，SW1/SRST跳过。阶段5报告归档开始。


2026-11-30T15:49:36 第3轮阶段5完成。归档 D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_第3轮短延时实物结果。cold波形与双邮箱PASS，无复位前置恒高失败，后两组SKIPPED；V2C与STM32均恢复。各阶段complete表示按止损结案，不表示四组通过。后续未另开实验。


2026-11-30T16:07:58 按用户要求制作RTL仿真交接。仅查询工具版本、整理文件、包内RTL快照离线重编译，4/4 PASS。明确模型不含真实JTAG/DM/SBA/退出流程。交接路径：D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_启动标记复位对照_RTL仿真交接。未新增硬件操作。

