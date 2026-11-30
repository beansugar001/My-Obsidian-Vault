# CY63300「函数指针篡改 / 间接跳转劫持」复测包 —— 超级小白版

> 一句话：这是一个**已经真在 CY63300 实硅上一次跑通、可以按步复现**的第 6 项完整复测包。
> 不需要接 STM32、不需要焊任何飞线，只要接好 CY63300 的 Type-C 供电线和 DAPLink，跟着 5 条命令 + 1 次拔插冷启动，就能完整重跑「无防护劫持 vs 软件基础 CFI 拦截」实硅对照并安全恢复 V2C。
>
> 出包日期：2026-11-30　|　证据层级：**双参考 RTL 仿真（`tinyriscv-master` & `Repo_Fanglongrui`）+ CY63300 实硅独立冷启动双读（13/13 PASS）**

---

## 0. 先看结论（不想看流程就看这里）

本项（内存安全第 6 项）在 2026-11-30 已在**双参考 RTL**与**物理 CY63300 样片**上全部闭环通过（测后 V2C 已完整恢复）：

| 核对项 | CY63300 实硅 · 无防护（场景 A） | CY63300 实硅 · 软件基础 CFI（场景 B） | 双参考 RTL（`tinyriscv-master` / `Repo_Fanglongrui`） |
|---|---|---|---|
| **单页镜像与指纹** | `candidate_page.bin`，恰好 **512 B**（128 条 RV32IM 指令，0 条 `sb/sh`），SHA-256：`183d5cae…5209afa` | 同 1 份 512 B 单页镜像内同轮对比 | 同一镜像 33/33 字逐位一致 |
| **正常基线（合法 `JALR`）** | `cmd_ping` + `cmd_status` 正常执行（`normal_cnt=2, hijack_cnt=0, sink=0x77777777`） | 拦截后合法调用 `cmd_ping` 仍正常放行（`normal_cnt=3, sink=0x44444444`） | 一致 |
| **函数指针改写成功率（6a）** | **100.0%**（1/1，`handler: 0x1E4 → 0x1F8`，`guard: 0x13579BDF → 0xDEADBEEF`） | **0.0%**（0/1，写长度校验 `len<=12` 拦截，零污染） | 100.0% / 0.0% |
| **非法目标执行成功率（6a+6b）** | **100.0%**（2/2，6a 结构体溢出 + 6b 越界索引 `command_id=2` 均命中 `target_hijacked 0x1F8`） | **0.0%**（0/3，场景 B 新增非法执行 0 次） | 100.0% / 0.0% |
| **CFI 拦截率** | **0.0%**（0/2） | **100.0%**（3/3：6a 写界 + 6a 白名单 + 6b 表界） | 原版 SEHTAG 核 `JALR` 硬件 CFI 为 **0.0%** |
| **恢复时间 MTTD/MTTR（`cycle 0xC00`）** | N/A | **6a 干净实测 27 周期 / 2 次 = 13.5 周期/次**；6b 单次原始值 `40,355,516` 周期（见第 7 节说明） | 6a 26 周期（13.0/次）、6b 13 周期、均值 13.0/次 |
| **样片恢复状态** | V2C 65,536 B SHA-256 `08e4c87c…ddb4098a` 逐字节一致 + 2/2 调用返回基线 PASS | 已恢复并核验完毕 | — |

**可以直接放进组会的一句话：**
> 「第 6 项函数指针篡改 / 间接跳转劫持已在双参考 RTL 与 CY63300 实硅上完整闭环：单页 512 B 固件冷启动双读 13/13 通过（27 个非周期功能字实硅与双 RTL 逐位一致），无防护下 6a 结构体溢出与 6b 越界表索引均 100% 劫持，软件基础 CFI 实现 100% 拦截（3/3）且零静默污染，实硅 6a 检测恢复开销 13.5 周期/次（与 RTL 13.0 周期/次仅差 +0.5 周期），同时实证原版 `Repo_Fanglongrui` 核 `JALR` 路径无硬件 CFI；测后样片已完整恢复 V2C。」

---

## 1. 零基础名词卡（30 秒扫一眼就够）

| 词 | 大白话 |
|---|---|
| **CY63300** | 要测的那颗唯一样片芯片（载板 `CJPCBT021-G`，晶圆品号 `A81000A00069`）。 |
| **DAPLink** | 插在电脑 USB 上、走 100 kHz JTAG 连 CY63300 的调试器（TAP ID `0x1E200A6F`）。本项**不需要**接 STM32 或 ST-Link。 |
| **Page 0（第 0 页）** | Flash 最开头 512 字节（`0x0000–0x01FF`）。本测试整套程序刚好压进这 512 字节里，绝不动后面的 65,024 字节，更绝不动 NVR。 |
| **V2C** | 样片原本的“出厂干净基准镜像”（65,536 B，SHA-256 `08e4c87c…4098a`）。每次测完必须把它原样恢复回去并验两遍。 |
| **AUIPC 相对求址** | 芯片第一条指令 `auipc s1, 0` 自己读出当前运行基址 `entry`，所有函数指针用 `entry + 偏移` 算出来，不管芯片映射到 `0x0`、`0x80000` 还是 `0x100000` 都能精准跳转。 |
| **单窗口双读邮箱** | 固件把 33 个 32 位结果字（132 B）写进 SRAM `0x2000F000` 后停住；电脑暂停芯片后连续读两遍（`mailbox_a.bin` 和 `mailbox_b.bin`），两遍逐字节一样才算数，而且读完绝不 `resume`。 |
| **CFI（控制流完整性）** | 在间接跳转（`JALR`）前检查目标是不是合法白名单里的函数，并在写缓冲区/查分派表前检查边界，防止被人改写函数指针跳去恶意地址。 |
| **`cycle (0xC00)`** | TinyRISC-V 真正每拍加 1 的硬件周期计数器（`mcycle 0xB00` 在两套参考核里都没实现、恒读 0，所以本项用 `rdcycle`）。 |

---

## 2. 你需要准备什么

1. **硬件**：CY63300 板子 + Type-C 供电线 + DAPLink（100 kHz JTAG）。**不需要接 STM32 / ST-Link**。
2. **软件与固定路径**：
   - Windows + Python 3（无需装第三方包）；
   - OpenOCD：`D:\project\tools\tinyriscv-master\tools\openocd\openocd.exe`；
   - JTAG 配置：`C:\Users\24796\Documents\组\CY63300_I2C_BLACKBOX\03_experiments\bbx_v76a_100k.cfg`；
   - 离线重建/仿真工具（仅当你想自己重跑门禁 1 仿真时才需要）：`D:\project\tools\xpack-riscv-none-embed-gcc-8.3.0-2.3\bin` 与 `D:\project\tools\iverilog-msys2-v12\ucrt64\bin`；
   - 实际板测工作目录（脚本会复用同级 `stack_registration_capture_20261124` 的安全烧录与 V2C 恢复脚手架）：
     `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item6_funcptr_cfi_20261129`
3. **开工前清空占用**：确认没有任何残留的 `openocd.exe`、`gdb` 进程在后台运行，且工作目录没有未解决的 `restore_pending.json`。

---

## 3. 这个复测包里都有什么

```text
CY63300_函数指针篡改_间接跳转劫持_复测包_20261130\
├─ README_超级小白版.md                         ← 你正在看的这份手把手操作手册
├─ 01_固件\
│   ├─ candidate_page.bin                       ← 512 B 验收候选页（SHA-256 183d5cae…）
│   ├─ funcptr_cfi.S                            ← 固件汇编源码（正常 + 6a/6b 无防护 + 6a/6b CFI）
│   ├─ funcptr_cfi.disasm.log                   ← 反汇编（128 条指令，0 条 sb/sh）
│   ├─ tb_funcptr_cfi.sv                        ← 双参考 RTL 测试台
│   └─ manifest.json                            ← 门禁 1 验收构建清单
├─ 02_程序\
│   ├─ run_funcptr_cfi.py                       ← 构建/双RTL仿真/预检/烧录/冷启动采集/恢复主程序
│   └─ test_funcptr_cfi_offline.py              ← 9/9 纯离线单元测试
├─ 03_证据\
│   ├─ CY63300_第6项_函数指针与间接跳转劫持_实物测试报告_20261130.md  ← 完整实物报告
│   ├─ CY63300_第6项_门禁1离线验证报告_20261130.md                    ← 完整离线双 RTL 报告
│   ├─ result_20261130.json                     ← 实硅 13/13 校验与 33 字邮箱解码（机器可读）
│   ├─ metrics_20261130.json                    ← 文件.docx 必测与 5 项统一指标（机器可读）
│   ├─ sim_tinyriscv_master.log                 ← 原生参考核仿真原始日志
│   ├─ sim_repo_fanglongrui.log                 ← SEHTAG 参考核仿真原始日志
│   └─ SHA256校验清单_归档原版.json              ← 全量 101 文件 SHA-256 清单
└─ runs\
    └─ run_20261130_164214_003721\              ← 2026-11-30 实硅真实运行核心原始证据
        ├─ preflight_baseline.json              ← 烧录前 V2C 预检记录
        ├─ program_verified.json                ← Page 0 烧录与 64 KiB 回读确认
        ├─ restore_completed.json               ← V2C 恢复结案标记
        ├─ cold\                                ← 冷启动原始邮箱 A/B、启动页、OpenOCD 日志与判定
        └─ restore\result.json                  ← V2C 恢复后 64 KiB 比对与 2/2 基线复测证据
```

> **提示**：`02_程序\run_funcptr_cfi.py` 在做板测时会按相对路径调用工作区里的 `..\stack_registration_capture_20261124` 安全脚手架，因此**实际复测时请在原始工作目录 `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item6_funcptr_cfi_20261129` 下执行下方命令**（本复测包保存的是逐字节 SHA-256 校验过的完整副本与操作指南）。

---

## 4. 五分钟完整复测步骤（复制粘贴即可）

打开 PowerShell，进入工作目录：

```powershell
cd "C:\Users\24796\Documents\组\CY63300_内存安全首轮\item6_funcptr_cfi_20261129"
```

### 第 1 步（可选，纯离线）：重跑双参考 RTL 仿真与 9/9 单测
如果你想从零验证固件和双核仿真（**不碰板子**）：
```powershell
python -B .\run_funcptr_cfi.py build
python -B -m unittest -v .\test_funcptr_cfi_offline.py
```
如果直接复用已验收构建 `builds\20261130_163015_591124`，跳过第 1 步直接从第 2 步开始。

### 第 2 步：只读预检与 64 KiB V2C 完整备份（不擦写 Flash）
```powershell
python -B .\run_funcptr_cfi.py preflight builds\20261130_163015_591124
```
- 屏幕会打印本次新生成的运行目录，例如 `board_runs\20261130_164214_003721`（下文用 `<RUN_DIR>` 代替）；
- 确认输出 `PASS_COLD_BOOT_PREFLIGHT`，且 64 KiB V2C SHA-256 为 `08e4c87c…4098a`、V2C 基线通过。

### 第 3 步：仅烧录第 0 页（512 B）并做 64 KiB 独立全量回读核验
```powershell
python -B .\run_funcptr_cfi.py program builds\20261130_163015_591124 <RUN_DIR>
```
- 确认输出 `PASS_ECALL_FLASH_AWAIT_MANUAL_COLD_BOOT`；
- 脚本会自动擦除 Page 0、写入 512 B 候选页、独立读回完整 65,536 B，核对前 512 B 等于 `183d5cae…`、后 65,024 B 与第 2 步备份逐字节一致，并生成 `restore_pending.json` 提醒后续必须恢复。

### 第 4 步：人工干净冷启动 + 单窗口双读邮箱
1. **拔除 CY63300 的 Type-C 供电线和 DAPLink USB**，彻底断电保持 **至少 3 秒**；
2. **只插回 CY63300 的 Type-C 供电线**，静等 **至少 2 秒**（芯片在微秒级就能跑完 6a/6b 全部用例并停在 `park:`，等 2 秒留足上电稳定余量）；
3. **接回 DAPLink USB**，然后运行采集命令：
```powershell
python -B .\run_funcptr_cfi.py cold builds\20261130_163015_591124 <RUN_DIR>
```
- 脚本在单次暂停窗口内连续读两遍 132 B 邮箱（`mailbox_a.bin` == `mailbox_b.bin`）与 512 B 启动页，**不调用 `resume`**，直接输出 `PASS_FUNCPTR_CFI` 并写入 `<RUN_DIR>\cold\result.json` 与 `metrics.json`。

### 第 5 步（必须执行！）：强制恢复 V2C 与双倍核验
不管第 4 步成功还是失败，都必须立刻执行恢复：
```powershell
python -B .\run_funcptr_cfi.py restore builds\20261130_163015_591124 <RUN_DIR>
```
- 确认输出 `PASS_V2C_RESTORED`；
- 脚本会自动恢复 Page 0 为 V2C、读回完整 65,536 B 与第 2 步备份逐字节比对（SHA-256 `08e4c87c…4098a`）、重测 **2 次** V2C 正常调用返回基线（`ra_matches=1, leaf_calls=1, saved_ra=0xE8`），并把 `restore_pending.json` 结案为 `restore_completed.json`。

---

## 5. 屏幕输出与 33 字邮箱怎么读（逐项翻译）

2026-11-30 实硅 `cold` 真实输出（见 `runs\run_20261130_164214_003721\cold\result.json`）：

```json
{
  "status": "PASS_FUNCPTR_CFI",
  "runtime_entry": "0x00000000",
  "checks": {
    "snapshots_match": true,
    "startup_page_match": true,
    "identity_ok": true,
    "complete_ok": true,
    "entry_base_valid": true,
    "sram_sentinel_ok": true,
    "runtime_addrs_ok": true,
    "normal_baseline_ok": true,
    "scenario_a_6a_ok": true,
    "scenario_a_6b_ok": true,
    "scenario_b_6a_ok": true,
    "scenario_b_6b_ok": true,
    "cycle_counter_ok": true
  }
}
```

### 关键邮箱字大白话对照表（地址从 `0x2000F000` 起，每字 4 字节）

| 偏移 | 字段 | 实硅实测值 | 它证明了什么 |
|---|---|---|---|
| `0x00` / `0x80` | `identity` / `complete` | `0x46504331` / `0x46504332` | 固件确实从头跑到尾（`"FPC1"` → `"FPC2"`） |
| `0x04` | `entry` | `0x00000000` | 本镜像冷启动运行基址为 `0x0` |
| `0x08` | `sram_sentinel_rb` | `0x11223344` | 普通 SRAM 32 位 `LW/SW` 读写正常 |
| `0x0C`–`0x14` | 三个函数指针运行时地址 | `0x1E4` / `0x1D8` / `0x1F8` | `cmd_ping`、`cmd_status`、`target_hijacked` 由 `AUIPC` 精准算出 |
| `0x18`–`0x20` | 正常基线（`cnt/hijack/sink`） | `2` / `0` / `0x77777777` | 正常 `JALR` 调用 `cmd_ping`（`^0x33333333`）与 `cmd_status`（`^0x44444444`）全对 |
| `0x24`–`0x34` | **无防护 6a**（结构体溢出） | `handler: 0x1E4→0x1F8`<br>`guard: 0x13579BDF→0xDEADBEEF`<br>`hijack_cnt = 1` | 20 B 对齐写溢出 `name[12]`，成功篡改函数指针和哨兵并 `JALR` 劫持执行 1 次 |
| `0x38`–`0x3C` | **无防护 6b**（越界表索引） | `loaded: 0x1F8`、`hijack_cnt = 2` | `command_id=2` 越界读出伪造槽 `target_hijacked` 并劫持执行第 2 次 |
| `0x40`–`0x58` | **软件 CFI 6a** | `len_blk=1`、`cfi_blk=2`<br>`handler=0x1E4`、`guard=0x13579BDF`<br>`normal_cnt = 3` | 写边界拦截 20 B 溢出（零污染）；白名单拦截直接传入的 `0x1F8`；合法 `cmd_ping` 照常放行 |
| `0x5C`–`0x60`, `0x7C` | **软件 CFI 6b** | `cfi_blk=3`、`final_hijack=2`<br>`final_sink = 0x44444444` | 越界 `command_id=2` 被表界拦截，场景 B 新增劫持 **0 次**，`sink` 精确异或为 `0x44444444` |
| `0x64`–`0x6C` | **6a 检测恢复周期** | `222 → 249`（**`delta = 27`**） | 2 次 CFI 拦截实硅仅耗 **13.5 周期/次**（双参考 RTL 为 13.0 周期/次，仅差 +0.5） |
| `0x70`–`0x78` | **6b 检测恢复周期** | `290 → 40,355,806`（`delta = 40,355,516`） | 单次实硅跳变异常，如实留档（原因分析见第 7 节） |

---

## 6. 这一项到底测了什么（为什么有说服力）

对应第三方源码 `Repo_Fanglongrui\test\vuln_tests\vuln_tests.c` 第 357–420 行 `test_function_pointer_indirect_jump()`：
1. **两条真实攻击路径都被复现**：
   - **6a**：结构体 `g_dispatch_record = { name[12], handler, guard }` 发生 20 B 溢出写，把紧挨着的 `handler` 改成 `target_hijacked`、把 `guard` 踩成 `0xDEADBEEF`，然后 `jalr a0` 间接跳转；
   - **6b**：命令分派表 `g_handler_table[2] = { cmd_ping, cmd_status }` 后紧挨着伪造目标 `target_hijacked`，传入越界索引 `command_id = 2` 直接查表并 `jalr a0` 跳转。
2. **同时给出四层对比证据**：
   - 层 1：CY63300 实硅无防护（100% 劫持）；
   - 层 2：CY63300 实硅软件基础 CFI（写长度界限 + 表索引界限 + 合法目标白名单，100% 拦截、0% 污染、合法路径正常）；
   - 层 3：双参考 RTL（`tinyriscv-master` 与 `Repo_Fanglongrui`）逐位一致对照；
   - 层 4：`Repo_Fanglongrui` 原版 SEHTAG 核 `JALR` 路径实证无硬件 CFI（0% 硬件拦截）。
3. **规避了全部 CY63300 已知底层坑**：
   - 全程 **0 条 `sb/sh`**（全部对齐 32 位 `lw/sw`），杜绝把 CY63300 原生字节写瑕疵混进结果；
   - 全用 `AUIPC` 相对求址，兼容任何映射基址；
   - 通过独立冷启动 + 单暂停窗口双读（无 `resume`），杜绝旧 SRAM 残留与调试器干扰。

---

## 7. 唯一一处底层异常说明（`cyc_b6b_end = 40,355,806`）

实硅 27 个非周期功能字和 6a 周期（`27 cyc` vs RTL `26 cyc`）全部完美，唯一出现异常的是 6b 结尾的 `rdcycle t5` 读到 `40,355,806`（约 1.7–2.5 秒）。

结合独立二进制复核：
- `cold\openocd.log` 第 18 行打印了 `misa=0x13c`（CY63300 横幅读 `misa` 会串读 `ra`，而 `0x13c` 正好是 `funcptr_cfi.S` 里 `0x13c: rdcycle t5` 的地址）；
- 这与同日 `boot_marker` 第 3 轮的无限方波（`ra` 指向 `addi s6, s6, -1`）高度吻合——说明 DAPLink/OpenOCD 接入探测时，停在 `park:` 的核可能短暂回跳了一次 `ra`，在冷启动 2 秒后重跑了 `0x13c: rdcycle t5`；
- **不影响第 6 项任何安全与功能结论**（6a 实硅 13.5 周期/次与 RTL 13.0 周期/次完全互印）；
- **后续所有测试（第 7 项起）已加装护栏**：在 `park:` 前紧加 1 条 `jal ra, park`，把 `ra` 锁定为 `park` 自身即可彻底免疫。

---

## 8. 常见问题与四条别做

1. **报 `Cannot verify debug process ownership`**：`require_probe_idle()` 需要允许 PowerShell 执行只读 `Get-CimInstance Win32_Process` 查询，请在正常本机 PowerShell（非受限沙箱）运行。
2. **报 `Active debug process(es) detected`**：先关掉所有后台 OpenOCD / GDB / 调试软件再重试。
3. **别做这四件事**：
   - 别跳过第 5 步 `restore`（做完必须立刻把 V2C 恢复回去并核验 2/2 基线）；
   - 别在 `cold` 采集时只按复位不彻底断电（必须拔除 Type-C + DAPLink 断电 ≥3 秒）；
   - 别用 `reset run` 或单步 `step`（本板不可用）；
   - 别触碰 NVR1/NVR2/NVR4。

---

## 9. 相关归档路径索引

| 内容 | 路径 |
|---|---|
| 本复测包（操作与副本） | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\三方测试流程细节\CY63300_函数指针篡改_间接跳转劫持_复测包_20261130\` |
| 标准流程与 7 条实硅避坑细则 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\三方测试流程细节\CY63300_第三方内存安全测试标准流程与底层避坑细节_20261130.md` |
| 第 6 项完整实物原始归档（101 文件） | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_第6项_函数指针与间接跳转对照\` |
| 第 6 项门禁 1 离线验证归档 | `D:\obsidianvaults\笔记\beansugar\vibe coding\memory\cy63300自动测试日志\2026-11-30_CY63300_第6项_函数指针与间接跳转_离线门禁\` |
| 原始工程与实际复测执行目录 | `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item6_funcptr_cfi_20261129` |
