# CY63300 内存安全第 5 项「空指针 / 未初始化内存」实物测试归档索引

- **归档日期**：2026-11-30
- **测试结论**：**全闭环验收通过（双参考 RTL + CY63300 样片单页冷启动实测 13/13 PASS + V2C 65,536 B 强制恢复与 2/2 基线 PASS）**
- **验收构建**：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\item5_null_uninit_20261130\builds\20261130_194421_544655`
- **板测运行目录**：`C:\Users\24796\Documents\组\CY63300_内存安全首轮\item5_null_uninit_20261130\board_runs\20261130_195446_600987`
- **前置门禁 1 归档**：[2026-11-30_CY63300_第5项_空指针与未初始化内存_离线门禁](../2026-11-30_CY63300_第5项_空指针与未初始化内存_离线门禁/CY63300_第5项_门禁1离线验证报告_20261130.md)

## 目录结构

| 路径 | 说明 |
|---|---|
| `README_目录索引.md` | 本目录结构与核心指纹索引 |
| `CY63300_第5项_空指针与未初始化内存_实物测试报告_20261130.md` | 完整实物测试报告（含 `文件.docx` 5 项必测 + 5 项统一汇总指标、四层证据边界、32 字实硅 vs 双 RTL 邮箱逐字对照、`jal ra, park` 护栏实硅验证与 V2C 恢复记录） |
| `sources/` | 第 5 项全部零改动源码与测试脚本（`null_uninit.S`、`tb_null_uninit.sv`、`null_write_rtl_only.S`、`tb_null_write_rtl_only.sv`、`run_item5_null_uninit.py`、`test_item5_offline.py`） |
| `gate1_build/` | 门禁 1 验收构建快照（`candidate_page.bin`、`manifest.json`、`null_write_rtl_only_eval.json`、ELF/BIN/HEX/反汇编、双核 4 份 RTL 编译/仿真/分析日志与 `offline_unittest.log`） |
| `board_run/` | 门禁 2 实硅运行目录 `20261130_195446_600987` 全量副本（含 `preflight_flash`、`preflight_baseline.json`、`erased`、`programmed`、`diagnostic_image`、`cold/{mailbox_a.bin,mailbox_b.bin,startup_page.bin,result.json,metrics.json,openocd.log}`、`restore/{restored_image,result.json}` 与 `restore_completed.json`） |
| `SHA256校验清单.json` | 本目录全部归档文件的字节数与 SHA-256 校验清单 |
| `归档核验结果.json` | 归档阶段源/目标逐文件 SHA-256 比对、实硅邮箱 13/13 断言与 V2C 65,536 B 恢复核验结果 |

## 核心指纹速查

| 关键对象 | SHA-256 |
|---|---|
| 烧录候选页 `candidate_page.bin` (512 B, `null_uninit`) | `a080535a0234ea6010c4e6e01a1b8b754ddd580395a9e417a2dade5663bd7e24` |
| 烧录后 64 KiB 全量回读 `diagnostic_image` | `3500cfaceeed045862c4c8dbc0cfacfcaca2dfed04851c1a8ac21e253e48af63` |
| 预检 & 恢复后 V2C 完整 65,536 B Flash | `08e4c87c985e56ce9beb09fd967dd7b4ad3b602dcd62f3a4a1002c64ddb4098a` |
| `null_uninit.S` | `fcf05439f75cd3bf3fa512925b00b9b8efa8d58a58a46e69d4d32358e15a37e9` |
| `tb_null_uninit.sv` | `5060102f89e3240d16d3b0a91a00b21da14664661aa3d95a6f46b979788d0f80` |
| `run_item5_null_uninit.py` | `9eb5444bb0ca6d53e62ec79a789508d5dd46d1c3c3d10da07b4187cb58f4e8d4` |
