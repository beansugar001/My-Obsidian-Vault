# CY63300 第 3 项「堆溢出 / UAF / Double Free」独立复测包（超级小白版）

整理日期：2026-12-01  
适用样片：唯一一块 CY63300 实硅样片（载板 `CJPCBT021-G`，晶圆品号 `A81000A00069`，JTAG TAP `0x1E200A6F`）  
参考恢复基线：**V2C** 65,536 B Flash（SHA-256：`08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a`；正常调用返回基线 2/2 PASS：`ra_matches=1`、`leaf_calls=1`、`saved_ra=0xE8`）

---

## 一、这包测试证明了什么？（一句话看懂）

本复测包对应第三方安全测试清单（`D:\project\RISCV-63300\文件.docx` P58–P61）与 `vuln_tests.c`（L167–L284 `test_heap_overflow_uaf_double_free`）的 **压轴第 3 项「堆溢出 / UAF / Double Free」**，采用 32-bit 全对齐裸机确定性内存池（零 `SB/SH`）与 **3 份精确 512 B 单页实硅固件**，在真实 CY63300 样片上首跑 **3/3 轮（38/38 细分检查项）全绿通过**：

1. **轮次 1 `unprot`（无防护基线，实硅 13/13 PASS，`entry=0x00080000`，`misa=0x1F4`）**：
   - 阶段 0 正常池分配/写入/回调/释放 1/1 通过；
   - **3a 堆块溢出**：24 B 越界写覆写邻块 `callback`（`0x000801C8 → 0x000801D0`）与元数据 `tag`（`0xC0FFEE02 → 0x35343332`），实跳转劫持 `target_hijacked`（`a3a_hijack_cnt=1`）；
   - **3b UAF**：释放后重分配复用同块（`a3b_uaf_same_chunk=1`），旧悬垂指针写 `0x99999999` 静默篡改新拥有者首字；
   - **3c Double Free**：连续释放两次导致空闲表元数据溢出（`free_bytes=16 > 12`），连续两次分配产出相同别名块（`a3c_df_alias=1`）；
   - 挂物理 `mtvec = 0x000801D8` 全程观测 `a_hw_trap_cnt = 0`（0% 硬件陷入、100% 静默破坏），结束干净恢复 `mtvec = 0x0`。
2. **轮次 2 `def_oob`（3a 软件写边界守卫，实硅 12/12 PASS，`entry=0x00080000`，`misa=0x1F4`）**：
   - 合法写 `word_idx=0 ← 0x33323130` 零误报放行；
   - 尝试越界写 `callback` 与 `tag` **2/2 拦截**（错误码 `0xE0030001`，告警位 `0x01`），元数据 **0 字节受损**，后续回调正常落入 `target_normal`（`b_hijack_cnt=0`）；
   - 实硅 `rdcycle (0xC00)` 2 次拦截总计 **`59 cyc`**（均值 `29.5 cyc/次`，vs 双参考 RTL `54 cyc`）。
3. **轮次 3 `def_lifecycle`（3b UAF 代际句柄 + 3c Double Free 状态守卫，实硅 13/13 PASS，`entry=0x00000000`，`misa=0x1F4`）**：
   - **3b UAF 拦截**：释放清零并递增代际号（`0x12 → 0x22`），旧悬垂句柄 `0x12` 写入被拦截（错误码 `0xE0030002`），新拥有者数据 `0x77777777` 完好无损；实硅 `rdcycle = 29 cyc`（vs RTL `28 cyc`，仅差 `+1 cyc`）；
   - **3c Double Free 拦截与池自愈**：首次释放 0 误报，二次重复释放被活跃位+代际校验拦截（错误码 `0xE0030003`，合并告警掩码 `0x07` 3/3 完整），随后连续两次分配产出不同活句柄 `0x32` 与 `0x11`（零别名），实硅 `rdcycle = 24 cyc`（vs RTL `23 cyc`，仅差 `+1 cyc`）。
   - 三轮综合实硅 MTTD/MTTR = **`27.5 cyc/事件`**（零跳变）。
4. **证据分层红线**：本包完整交付「CY63300 实硅无防护 / CY63300 实硅软件基础防护 / 双参考 RTL」三层证据；**硬件 SEHTAG / HAT 动态堆与 `bnbcache` 生命周期防护**（历史已有 `2026-11-16_SEHTAG_对象生命周期` 模块级参考 RTL 证据）严格单列为第 4 层，待获取流片版 HAT 编码文档后独立实测。

---

## 二、目录结构一览（共 49 份文件，48 份原件全部 SHA-256 校验通过）

- `README_超级小白版.md`：本说明手册
- `01_固件/`：
  - `candidate_heap_pool_unprot.bin`（512 B，SHA-256 `88857aa8...9cbff`）— 轮次 1 实硅候选页
  - `candidate_heap_pool_sw_def_oob.bin`（512 B，SHA-256 `e8877ced...1c7bb`）— 轮次 2 实硅候选页
  - `candidate_heap_pool_sw_def_lifecycle.bin`（512 B，SHA-256 `8f79e860...4f553`）— 轮次 3 实硅候选页
  - 3 份 `.S` 源码、3 份反汇编日志、`tb_heap_pool.sv`、`manifest.json`
- `02_程序/`：`run_board.py`、`test_item3_offline.py`
- `03_证据/`：门禁 1 离线报告、门禁 2 实物测试报告、合并指标 JSON、双参考 RTL 指标 JSON、归档原版 `SHA256校验清单_归档原版.json`（271 项全匹配）
- `runs/`：3 轮完整 `cold/`（`mailbox_a/b.bin`、`startup_page.bin`、`openocd.log`、`result.json`）与 `restore/result.json`、`preflight_baseline.json`、`program_verified.json`、`restore_completed.json`

---

## 三、超级小白复测步骤（先纯离线，再依次跑 3 轮冷启动；仅需 DAPLink，无需 STM32）

### 准备接线
- 仅接 **CY63300 Type-C 供电线** + **DAPLink 100 kHz JTAG 线**（**无需连接 ST-Link / STM32**），确认无残留 `openocd.exe` 进程。

### 第 1 步：纯离线自检（不碰芯片，约 5 秒）
在原工程目录 `C:\Users\24796\Documents\组\CY63300_内存安全首轮\item3_heap_uaf_df_20261201` 下运行：
```powershell
python -B test_item3_offline.py
```
看到 `Ran 6 tests ... OK` 即代表 8 条实硅铁律断言、三基址解码、禁 `resume` 与互斥检查全部正常。

### 第 2 步：依次执行 3 轮单页实硅复测（`<IMG>` 依次取 `unprot` → `def_oob` → `def_lifecycle`）
每轮严格执行 5 步（**严禁跨轮跳过 `restore`！**）：
1. **预检备份**：`python -B run_board.py preflight --authorize-gate2 --image <IMG> --build-dir builds\20261201_140246_044624`
2. **仅刷 Page 0**：`python -B run_board.py program --authorize-gate2 --image <IMG> --run-dir <运行目录>`
3. **干净冷启动（人工操作）**：
   - 同时拔掉 **CY63300 Type-C** 和 **DAPLink USB**，彻底断电 **≥3 秒**；
   - **只插回 CY63300 Type-C** 上电，静待 **≥2 秒**；
   - 再插回 **DAPLink USB**。
4. **单窗口双读采集（无 `resume`）**：`python -B run_board.py cold --authorize-gate2 --image <IMG> --run-dir <运行目录>`
5. **强制恢复 V2C（必做！）**：`python -B run_board.py restore --authorize-gate2 --run-dir <运行目录>`（核验 65,536 B SHA-256 == `08e4c87c...4098a` 与 2/2 正常调用返回基线 PASS）。

### 第 3 步：合并三轮实硅指标
```powershell
python -B run_board.py merge --unprot-run <轮次1目录> --def-oob-run <轮次2目录> --def-lifecycle-run <轮次3目录> --build-dir builds\20261201_140246_044624
```

---

## 四、铁律警告
1. **绝对禁止**触碰芯片 `NVR1 / NVR2 / NVR4` 不可逆配置区。
2. **每轮实测后必须无条件恢复 65,536 B V2C 并通过 2/2 正常调用返回基线**，绝不让测试镜像留在唯一样片 Flash 中。
