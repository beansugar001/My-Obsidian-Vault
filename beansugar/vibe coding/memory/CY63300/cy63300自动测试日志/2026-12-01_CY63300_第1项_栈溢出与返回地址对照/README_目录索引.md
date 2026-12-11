# CY63300 内存安全第 1 项「栈缓冲区溢出 / 返回地址覆盖」实物测试归档索引

- **归档日期**：2026-12-01
- **测试结论**：**无防护 vs 软件基础防护对照全闭环验收通过（双参考 RTL 4/4 PASS + CY63300 样片两轮独立单页冷启动实测 15/15 + 15/15 PASS + 两轮 V2C 65,536 B 强制恢复与 2/2 基线 PASS）**；硬件 SEHTAG/PLM 全防护层明确单列待设计方提供流片版 PLM 接口资料。
- **验收构建（Rev2）**：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\item1_stack_overflow_20261130\builds\20261201_100306_790437`
- **板测运行目录**：
  - 轮次 1（镜像 1 `shadow`）：`board_runs\20261130_203340_951446`（2026-11-30，15/15 PASS，`entry=0x00000000`，`misa=0x190==park`）
  - 轮次 2（镜像 2 `canary` Rev2）：`board_runs\20261201_105448_500625`（2026-12-01，15/15 PASS，`entry=0x00080000`，`misa=0x1f4==park`）
- **关联门禁与过程留档**：
  - [Rev1 门禁 1 离线验证报告](../2026-11-30_CY63300_第1项_栈溢出与返回地址对照_离线门禁/CY63300_第1项_门禁1离线验证报告_20261130.md)
  - [轮次 2 Rev1 异常阶段留档报告（2026-11-30 / 12-01）](../2026-12-01_CY63300_第1项_门禁2实测阶段日志与轮次2异常留档/CY63300_第1项_门禁2实测与轮次2异常留档报告_20261201.md)
  - [Rev2 门禁 1 离线验证报告（含 Diff）](../2026-12-01_CY63300_第1项_canary修订版_离线门禁/CY63300_第1项_canary修订版_门禁1离线验证报告_20261201.md)

## 目录结构

| 路径 | 说明 |
|---|---|
| `README_目录索引.md` | 本目录结构与核心指纹索引 |
| `CY63300_第1项_栈溢出与返回地址覆盖_实物测试报告_20261201.md` | 完整实物测试报告（含 `文件.docx` 8 项必测 + 5 项统一汇总指标、四层证据边界、Rev1→Rev2 异常复盘、双轮 30 字实硅 vs 双 RTL 对照与 V2C 恢复证明） |
| `combined_silicon_metrics.json` | 轮次 1 + 轮次 2 Rev2 合并后的实硅 `文件.docx` 全指标 JSON |
| `sources/` | 第 1 项最终源码与测试脚本（`stack_shadow_bounds.S`、`stack_real_ra_canary.S` Rev2、`tb_stack_overflow.sv`、`run_item1_stack_overflow.py`、`test_item1_offline.py`） |
| `gate1_build_rev2/` | 门禁 1 Rev2 验收构建 `20261201_100306_790437` 全量快照（候选页、ELF/BIN/HEX/反汇编、双核 4 份 RTL 日志、`manifest.json`、`rtl_combined_metrics.json`、`offline_unittest.log`） |
| `board_runs/round1_shadow_20261130_203340_951446/` | 轮次 1（`shadow`）实硅预检、烧录、冷启动双读与 V2C 恢复全量副本 |
| `board_runs/round2_canary_rev2_20261201_105448_500625/` | 轮次 2（`canary` Rev2）实硅预检、烧录、冷启动双读与 V2C 恢复全量副本 |
| `SHA256校验清单.json` | 本目录全部归档文件的字节数与 SHA-256 校验清单 |
| `归档核验结果.json` | 归档阶段源/目标逐文件 SHA-256 比对、双轮 15/15 实硅断言与两轮 V2C 恢复核验汇总 |

## 核心指纹速查

| 关键对象 | SHA-256 |
|---|---|
| 轮次 1 候选页 `candidate_stack_shadow_bounds.bin` (512 B) | `5a1f8de4aebad47997a47210e5f8f98927b6ac9137faadd7aaa378ba757e0f3d` |
| 轮次 2 Rev2 候选页 `candidate_stack_real_ra_canary.bin` (512 B) | `83416863b1224794bc73cbdd9d2666513d0c6a247f27df12dbba74e62411eb76` |
| 轮次 1 烧录后 64 KiB 全量回读 `diagnostic_image` | `7db9ce5360d7ecf1b2d72e02c79d57fb6f071d134fdcc810a48bf90196b488fa` |
| 轮次 2 Rev2 烧录后 64 KiB 全量回读 `diagnostic_image` | `acdbd82ea7022168d46f2183b05d7bda53938bb33f6ff8bd53ce01bb678b5453` |
| 两轮预检 & 恢复后 V2C 完整 65,536 B Flash | `08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a` |
